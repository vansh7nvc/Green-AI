"""
model_pool.py — Model Pool for EcoRoute
Manages a pool of PyTorch models representing different efficiency tiers.
Each tier simulates a different "size" of AI model (small → large).
"""

import os
import time
import torch
import torch.nn as nn
import torchvision.models as models

# ─── Tier Configuration ───────────────────────────────────────────────
TIER_CONFIG = {
    1: {
        "name": "MobileNetV2",
        "label": "Tier 1 (Lightweight)",
        "description": "Fast, low-power model for simple queries",
        "params": "3.4M",
        "color": "#10b981",
    },
    2: {
        "name": "ResNet18",
        "label": "Tier 2 (Standard)",
        "description": "Balanced model for moderate complexity queries",
        "params": "11.7M",
        "color": "#f59e0b",
    },
    3: {
        "name": "ResNet50",
        "label": "Tier 3 (Heavy)",
        "description": "High-capacity model for complex reasoning queries",
        "params": "25.6M",
        "color": "#ef4444",
    },
}

# Estimated power draw per tier (watts) — based on typical CPU inference
TIER_POWER_WATTS = {
    1: 8.0,    # Lightweight model, low CPU utilization
    2: 15.0,   # Medium model, moderate CPU utilization
    3: 25.0,   # Heavy model, high CPU utilization
}


class ModelPool:
    """
    Manages lazy-loaded PyTorch models for each tier.
    Models are loaded on first use and cached for subsequent calls.
    """

    def __init__(self):
        self._models = {}

    def _load_model(self, tier: int) -> nn.Module:
        """
        Load a PyTorch model for the given tier.
        Falls back to random weights if pretrained download fails.
        """
        weight_map = {
            1: (models.mobilenet_v2, models.MobileNet_V2_Weights.DEFAULT),
            2: (models.resnet18, models.ResNet18_Weights.DEFAULT),
            3: (models.resnet50, models.ResNet50_Weights.DEFAULT),
        }

        if tier not in weight_map:
            raise ValueError(f"Unknown tier: {tier}")

        model_fn, default_weights = weight_map[tier]

        # Try pretrained first, fall back to random weights on network error
        try:
            model = model_fn(weights=default_weights)
        except Exception:
            # Network error downloading weights — use random init instead
            # Latency and carbon math still work identically
            model = model_fn(weights=None)

        model.eval()
        return model

    def get_model(self, tier: int) -> nn.Module:
        """Get a model for the given tier, loading it if needed."""
        if tier not in self._models:
            self._models[tier] = self._load_model(tier)
        return self._models[tier]

    def run_inference(self, tier: int, num_passes: int = 5) -> dict:
        """
        Run inference on a dummy input and measure latency.

        Returns:
            dict with keys: tier, model_name, latency_ms, param_count, power_watts
        """
        model = self.get_model(tier)
        config = TIER_CONFIG[tier]
        dummy_input = torch.randn(1, 3, 224, 224)

        # Warmup pass
        with torch.no_grad():
            _ = model(dummy_input)

        # Timed passes
        start = time.perf_counter()
        with torch.no_grad():
            for _ in range(num_passes):
                _ = model(dummy_input)
        elapsed = time.perf_counter() - start
        avg_latency_ms = (elapsed / num_passes) * 1000

        # Count parameters
        param_count = sum(p.numel() for p in model.parameters())

        return {
            "tier": tier,
            "model_name": config["name"],
            "label": config["label"],
            "latency_ms": round(avg_latency_ms, 2),
            "param_count": param_count,
            "param_count_str": config["params"],
            "power_watts": TIER_POWER_WATTS[tier],
            "color": config["color"],
        }

    def get_all_tier_info(self) -> list:
        """Return configuration info for all tiers (without loading models)."""
        return [
            {**TIER_CONFIG[tier], "tier": tier, "power_watts": TIER_POWER_WATTS[tier]}
            for tier in sorted(TIER_CONFIG.keys())
        ]


def get_model_size_mb(model: nn.Module) -> float:
    """Calculate model size in MB by saving to a temp file."""
    tmp_path = "__tmp_model_size.pt"
    torch.save(model.state_dict(), tmp_path)
    size_mb = os.path.getsize(tmp_path) / (1024 * 1024)
    os.remove(tmp_path)
    return round(size_mb, 2)
