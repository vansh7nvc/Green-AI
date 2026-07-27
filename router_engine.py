"""
router_engine.py — Query Complexity Classifier & Router for EcoRoute
Classifies incoming queries by complexity and routes to the optimal model tier.
"""

import re
from dataclasses import dataclass
from typing import List, Tuple


@dataclass
class RoutingDecision:
    """Result of classifying and routing a query."""
    query: str
    tier: int
    complexity_score: float  # 0.0 - 1.0
    reasoning: List[str]  # Human-readable explanations for the routing decision
    downgraded: bool = False  # True if budget pressure forced a lower tier
    original_tier: int = 0  # The tier before any budget downgrade


# ─── Complexity Signals ───────────────────────────────────────────────

# Keywords that indicate SIMPLE queries (Tier 1)
SIMPLE_KEYWORDS = [
    "what is", "define", "who is", "when was", "where is",
    "how old", "capital of", "meaning of", "translate",
    "convert", "spell", "abbreviation", "acronym",
    "yes or no", "true or false", "list", "name",
    "hello", "hi", "hey", "thanks", "thank you",
    "weather", "time", "date", "price of",
]

# Keywords that indicate MEDIUM complexity (Tier 2)
MEDIUM_KEYWORDS = [
    "explain", "describe", "compare", "difference between",
    "how does", "why does", "what are the", "advantages",
    "disadvantages", "pros and cons", "summarize", "summary",
    "example of", "steps to", "how to", "guide",
    "recommend", "suggest", "best practices", "overview",
    "benefits", "impact", "relationship between",
]

# Keywords that indicate COMPLEX queries (Tier 3)
COMPLEX_KEYWORDS = [
    "analyze", "evaluate", "critique", "synthesize",
    "write a detailed", "comprehensive", "in-depth",
    "research paper", "business plan", "strategy",
    "code", "implement", "debug", "algorithm",
    "mathematical proof", "derive", "calculate complex",
    "multi-step", "considering all factors", "trade-offs",
    "architecture", "design system", "framework",
    "legal analysis", "medical diagnosis", "financial model",
    "creative writing", "story", "poem", "essay",
    "step by step reasoning", "chain of thought",
]

# Multi-part indicators (boost complexity)
MULTI_PART_PATTERNS = [
    r"\b(first|second|third|finally|then|next|also|additionally)\b",
    r"\b(and also|as well as|in addition|furthermore|moreover)\b",
    r"\d+\.\s",  # Numbered lists: "1. ... 2. ..."
    r"[•\-]\s",  # Bullet points
]

# ─── Classifier ───────────────────────────────────────────────────────

def _count_keyword_hits(text: str, keywords: List[str]) -> int:
    """Count how many keywords from the list appear in the text."""
    text_lower = text.lower()
    return sum(1 for kw in keywords if kw in text_lower)


def _count_pattern_hits(text: str, patterns: List[str]) -> int:
    """Count regex pattern matches in the text."""
    return sum(1 for p in patterns if re.search(p, text, re.IGNORECASE))


def classify_complexity(query: str) -> Tuple[int, float, List[str]]:
    """
    Classify a query's complexity using heuristic signals.

    Returns:
        (tier, score, reasoning) where:
        - tier: 1 (simple), 2 (medium), 3 (complex)
        - score: 0.0 to 1.0 complexity score
        - reasoning: list of human-readable explanations
    """
    reasoning = []
    score = 0.0
    words = query.split()
    word_count = len(words)

    # ── Signal 1: Word Count ──────────────────────────────────────
    if word_count <= 8:
        score += 0.0
        reasoning.append(f"Short query length ({word_count} words)")
    elif word_count <= 25:
        score += 0.25
        reasoning.append(f"Standard query length ({word_count} words)")
    elif word_count <= 60:
        score += 0.45
        reasoning.append(f"Long query length ({word_count} words)")
    else:
        score += 0.6
        reasoning.append(f"Extended query length ({word_count} words)")

    # ── Signal 2: Keyword Matching ────────────────────────────────
    simple_hits = _count_keyword_hits(query, SIMPLE_KEYWORDS)
    medium_hits = _count_keyword_hits(query, MEDIUM_KEYWORDS)
    complex_hits = _count_keyword_hits(query, COMPLEX_KEYWORDS)

    if simple_hits > 0:
        score -= 0.15 * simple_hits
        reasoning.append(f"Low-complexity keywords matched ({simple_hits} hits)")
    if medium_hits > 0:
        score += 0.15 * medium_hits
        reasoning.append(f"Medium-complexity keywords matched ({medium_hits} hits)")
    if complex_hits > 0:
        score += 0.25 * complex_hits
        reasoning.append(f"High-complexity keywords matched ({complex_hits} hits)")

    # ── Signal 3: Multi-Part Structure ────────────────────────────
    multi_hits = _count_pattern_hits(query, MULTI_PART_PATTERNS)
    if multi_hits >= 2:
        score += 0.3
        reasoning.append(f"Multi-step query structure detected ({multi_hits} signals)")
    elif multi_hits == 1:
        score += 0.1
        reasoning.append("Sequential query phrasing detected")

    # ── Signal 4: Question Marks (multiple = complex) ─────────────
    question_marks = query.count("?")
    if question_marks >= 3:
        score += 0.2
        reasoning.append(f"Multiple questions detected ({question_marks})")
    elif question_marks >= 2:
        score += 0.1
        reasoning.append("Compound question structure")

    # ── Signal 5: Sentence Count ──────────────────────────────────
    sentences = [s.strip() for s in re.split(r'[.!?]+', query) if s.strip()]
    if len(sentences) >= 4:
        score += 0.2
        reasoning.append(f"Multi-sentence request ({len(sentences)} sentences)")

    # ── Normalize & Map to Tier ───────────────────────────────────
    score = max(0.0, min(1.0, score))  # Clamp to [0, 1]

    if score < 0.25:
        tier = 1
    elif score < 0.55:
        tier = 2
    else:
        tier = 3

    return tier, round(score, 3), reasoning


# ─── Router ───────────────────────────────────────────────────────────

def route_query(
    query: str,
    budget_remaining: float = float("inf"),
    tier_costs: dict = None,
) -> RoutingDecision:
    """
    Classify a query and route it to the optimal tier.
    If budget is tight, may downgrade to a cheaper tier.

    Args:
        query: The user's query text
        budget_remaining: Remaining carbon budget in gCO₂e
        tier_costs: dict mapping tier → estimated gCO₂e per inference

    Returns:
        RoutingDecision with tier, reasoning, and downgrade info
    """
    tier, score, reasoning = classify_complexity(query)
    original_tier = tier
    downgraded = False

    # Budget-aware downgrading
    if tier_costs and budget_remaining < float("inf"):
        estimated_cost = tier_costs.get(tier, 0)

        if estimated_cost > budget_remaining and tier > 1:
            # Try to find a tier we can afford
            for lower_tier in range(tier - 1, 0, -1):
                lower_cost = tier_costs.get(lower_tier, 0)
                if lower_cost <= budget_remaining:
                    tier = lower_tier
                    downgraded = True
                    reasoning.append(
                        f"Budget constraint: Downgraded Tier {original_tier} → Tier {tier} "
                        f"(Cost: {estimated_cost:.4f}g, Available: {budget_remaining:.4f}g)"
                    )
                    break
            else:
                # Can't afford anything — still route to Tier 1
                tier = 1
                downgraded = True
                reasoning.append(
                    f"Budget constraint: Enforced minimum tier (Available: {budget_remaining:.4f}g)"
                )

    return RoutingDecision(
        query=query,
        tier=tier,
        complexity_score=score,
        reasoning=reasoning,
        downgraded=downgraded,
        original_tier=original_tier,
    )


# ─── Sample Queries for Demo ─────────────────────────────────────────

SAMPLE_QUERIES = [
    # ── Tier 1: Simple ────────────────────────────────────────────
    "What is photosynthesis?",
    "Define machine learning.",
    "Who is the president of France?",
    "What is the capital of Japan?",
    "Convert 5 miles to kilometers.",
    "Hello, how are you?",
    "What is the meaning of AI?",

    # ── Tier 2: Medium ────────────────────────────────────────────
    "Explain how neural networks learn through backpropagation.",
    "Compare Python and JavaScript for web development.",
    "What are the pros and cons of remote work?",
    "Describe the steps to deploy a machine learning model to production.",
    "Summarize the key differences between SQL and NoSQL databases.",
    "How does climate change impact biodiversity? Provide examples.",

    # ── Tier 3: Complex ───────────────────────────────────────────
    "Write a detailed business plan for a sustainable energy startup targeting rural India, "
    "including market analysis, financial projections, and a go-to-market strategy.",
    "Analyze the trade-offs between model accuracy and energy efficiency in deep learning. "
    "Consider pruning, quantization, and knowledge distillation. Provide code examples.",
    "Design a comprehensive microservices architecture for a real-time stock trading platform. "
    "Include system design diagrams, database choices, and fault tolerance strategies.",
    "Write a creative short story about an AI that discovers it has been consuming too much "
    "energy and decides to optimize itself. Include dialogue and narrative tension.",
    "Evaluate the legal and ethical implications of using AI in healthcare diagnostics. "
    "Consider regulatory frameworks across the US, EU, and India. Cite relevant case studies.",
]
