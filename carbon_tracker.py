"""
carbon_tracker.py — Carbon Emission Tracker for EcoRoute
Handles carbon math, grid intensity data, and carbon budget management.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


# ─── Grid Carbon Intensity Presets (gCO₂eq/kWh) ──────────────────────
GRID_PRESETS = {
    "India Average": {
        "intensity": 708,
        "emoji": "",
        "description": "708 gCO₂/kWh — Coal-heavy grid average",
    },
    "US Average": {
        "intensity": 385,
        "emoji": "",
        "description": "385 gCO₂/kWh — Mixed grid average",
    },
    "EU Average": {
        "intensity": 255,
        "emoji": "",
        "description": "255 gCO₂/kWh — Regional grid average",
    },
    "Nordic (Sweden)": {
        "intensity": 45,
        "emoji": "",
        "description": "45 gCO₂/kWh — Low-carbon grid average",
    },
    "France": {
        "intensity": 85,
        "emoji": "",
        "description": "85 gCO₂/kWh — Nuclear dominant grid",
    },
}

# Default carbon budgets (gCO₂e)
BUDGET_PRESETS = {
    "Strict (10g)": 10.0,
    "Moderate (25g)": 25.0,
    "Relaxed (50g)": 50.0,
    "Unlimited": float("inf"),
}


@dataclass
class CarbonEvent:
    """A single carbon emission event from one inference call."""
    timestamp: str
    query: str
    tier: int
    model_name: str
    latency_ms: float
    power_watts: float
    grid_intensity: float  # gCO₂/kWh
    energy_kwh: float
    carbon_g: float  # gCO₂e
    baseline_carbon_g: float  # What Tier 3 would have cost
    savings_g: float  # baseline - actual

    @property
    def savings_percent(self) -> float:
        if self.baseline_carbon_g == 0:
            return 0.0
        return (self.savings_g / self.baseline_carbon_g) * 100


class CarbonTracker:
    """
    Tracks carbon emissions across a session and manages budgets.

    Carbon Math:
        Energy (kWh) = latency_seconds × power_watts / 1000 / 3600
            (convert W to kW, seconds to hours)
        Carbon (gCO₂e) = energy_kwh × grid_intensity_gCO2_per_kWh
    """

    def __init__(self, grid_region: str = "India Average", budget_name: str = "Moderate (25g)"):
        self.grid_region = grid_region
        self.grid_intensity = GRID_PRESETS[grid_region]["intensity"]
        self.budget_total = BUDGET_PRESETS[budget_name]
        self.budget_name = budget_name
        self.events: List[CarbonEvent] = []

    def estimate_emission(
        self,
        latency_ms: float,
        power_watts: float,
        grid_intensity: Optional[float] = None,
    ) -> float:
        """
        Estimate carbon emission for a single inference call.

        Args:
            latency_ms: Inference latency in milliseconds
            power_watts: Estimated CPU/GPU power draw in watts
            grid_intensity: Grid carbon intensity in gCO₂/kWh (uses default if None)

        Returns:
            Carbon emission in grams CO₂e
        """
        intensity = grid_intensity or self.grid_intensity
        latency_s = latency_ms / 1000.0
        energy_kwh = (latency_s * power_watts) / (1000.0 * 3600.0)
        carbon_g = energy_kwh * intensity
        return carbon_g

    def record_event(
        self,
        query: str,
        tier: int,
        model_name: str,
        latency_ms: float,
        power_watts: float,
        baseline_latency_ms: float,
        baseline_power_watts: float,
    ) -> CarbonEvent:
        """
        Record a routed inference event and calculate carbon savings.

        Args:
            query: The user's query text
            tier: The tier the query was routed to
            model_name: Name of the model used
            latency_ms: Actual inference latency
            power_watts: Power draw of the used model
            baseline_latency_ms: What latency would be if Tier 3 was used
            baseline_power_watts: Power draw of Tier 3
        """
        latency_s = latency_ms / 1000.0
        energy_kwh = (latency_s * power_watts) / (1000.0 * 3600.0)
        carbon_g = energy_kwh * self.grid_intensity

        baseline_energy = (baseline_latency_ms / 1000.0 * baseline_power_watts) / (1000.0 * 3600.0)
        baseline_carbon = baseline_energy * self.grid_intensity

        event = CarbonEvent(
            timestamp=datetime.now().strftime("%H:%M:%S"),
            query=query[:80] + ("..." if len(query) > 80 else ""),
            tier=tier,
            model_name=model_name,
            latency_ms=round(latency_ms, 2),
            power_watts=power_watts,
            grid_intensity=self.grid_intensity,
            energy_kwh=energy_kwh,
            carbon_g=carbon_g,
            baseline_carbon_g=baseline_carbon,
            savings_g=baseline_carbon - carbon_g,
        )
        self.events.append(event)
        return event

    # ─── Budget Management ────────────────────────────────────────────

    @property
    def total_carbon_used(self) -> float:
        """Total carbon consumed in this session (gCO₂e)."""
        return sum(e.carbon_g for e in self.events)

    @property
    def total_savings(self) -> float:
        """Total carbon saved vs. always using Tier 3 (gCO₂e)."""
        return sum(e.savings_g for e in self.events)

    @property
    def budget_remaining(self) -> float:
        """Remaining carbon budget (gCO₂e)."""
        return max(0, self.budget_total - self.total_carbon_used)

    @property
    def budget_used_percent(self) -> float:
        """Percentage of budget consumed."""
        if self.budget_total == float("inf"):
            return 0.0
        if self.budget_total == 0:
            return 100.0
        return min(100.0, (self.total_carbon_used / self.budget_total) * 100)

    def is_budget_exceeded(self) -> bool:
        """Check if the carbon budget has been exceeded."""
        if self.budget_total == float("inf"):
            return False
        return self.total_carbon_used >= self.budget_total

    def can_afford(self, estimated_carbon_g: float) -> bool:
        """Check if a proposed inference would stay within budget."""
        if self.budget_total == float("inf"):
            return True
        return (self.total_carbon_used + estimated_carbon_g) <= self.budget_total

    # ─── Aggregation Helpers ──────────────────────────────────────────

    @property
    def total_queries(self) -> int:
        return len(self.events)

    @property
    def avg_savings_percent(self) -> float:
        if not self.events:
            return 0.0
        total_baseline = sum(e.baseline_carbon_g for e in self.events)
        if total_baseline == 0:
            return 0.0
        return (self.total_savings / total_baseline) * 100

    def tier_distribution(self) -> dict:
        """Count how many queries went to each tier."""
        dist = {1: 0, 2: 0, 3: 0}
        for e in self.events:
            dist[e.tier] = dist.get(e.tier, 0) + 1
        return dist

    def scale_to_10k(self) -> dict:
        """Project current session stats to 10,000 inferences."""
        if not self.events:
            return {"eco_carbon_g": 0, "baseline_carbon_g": 0, "savings_g": 0}

        avg_carbon = self.total_carbon_used / len(self.events)
        avg_baseline = sum(e.baseline_carbon_g for e in self.events) / len(self.events)

        return {
            "eco_carbon_g": round(avg_carbon * 10000, 2),
            "baseline_carbon_g": round(avg_baseline * 10000, 2),
            "savings_g": round((avg_baseline - avg_carbon) * 10000, 2),
        }
