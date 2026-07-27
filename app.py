"""
app.py — EcoRoute: Smart Model Router with Carbon Budgets
Main Streamlit application.

Run with: streamlit run app.py
"""

import time
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px

from model_pool import ModelPool, TIER_CONFIG, TIER_POWER_WATTS
from carbon_tracker import CarbonTracker, GRID_PRESETS, BUDGET_PRESETS
from router_engine import route_query, SAMPLE_QUERIES


# ─── Page Config ──────────────────────────────────────────────────────
st.set_page_config(
    page_title="EcoRoute — Smart Model Router",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS (Enterprise Developer Tool Theme) ─────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

    .stApp {
        background-color: #0d1117 !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        color: #c9d1d9;
    }

    /* Tabular numbers for clean aligned metrics */
    .metric-value, .mono-data {
        font-variant-numeric: tabular-nums;
        font-family: 'JetBrains Mono', monospace;
    }

    /* Top Navigation Bar */
    .app-nav {
        display: flex;
        justify-content: space-between;
        align-items: center;
        width: 100%;
        padding: 0.75rem 1.25rem;
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 8px;
        margin-bottom: 1.25rem;
    }
    .app-logo {
        font-size: 1.1rem;
        font-weight: 700;
        color: #f0f6fc;
        letter-spacing: -0.3px;
        display: flex;
        align-items: center;
        gap: 0.6rem;
    }
    .brand-tag {
        font-size: 0.7rem;
        font-weight: 600;
        background-color: #21262d;
        color: #58a6ff;
        padding: 2px 6px;
        border-radius: 4px;
        border: 1px solid #30363d;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .app-nav-links {
        display: flex;
        gap: 1.5rem;
    }
    .app-nav-link {
        font-size: 0.82rem;
        font-weight: 500;
        color: #8b949e;
        text-decoration: none;
        transition: color 0.15s ease;
    }
    .app-nav-link:hover {
        color: #58a6ff;
    }
    .app-status-badge {
        background-color: rgba(46, 160, 67, 0.12);
        border: 1px solid rgba(46, 160, 67, 0.35);
        color: #3fb950;
        font-size: 0.75rem;
        font-weight: 500;
        padding: 3px 10px;
        border-radius: 12px;
        display: flex;
        align-items: center;
        gap: 6px;
    }
    .status-dot {
        width: 6px;
        height: 6px;
        background-color: #3fb950;
        border-radius: 50%;
    }

    /* Header Container */
    .header-container {
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 8px;
        padding: 1.4rem 1.6rem;
        margin-bottom: 1.25rem;
    }
    .header-title {
        font-size: 1.4rem;
        font-weight: 700;
        color: #f0f6fc;
        margin: 0 0 0.3rem 0;
        letter-spacing: -0.3px;
    }
    .header-subtitle {
        font-size: 0.88rem;
        color: #8b949e;
        margin: 0;
        line-height: 1.5;
    }

    /* Metric Cards with Top Accent */
    .metric-card {
        background-color: #161b22;
        border-radius: 8px;
        padding: 1.1rem;
        text-align: left;
        border: 1px solid #30363d;
        border-top: 2px solid #30363d;
        transition: border-color 0.15s ease, transform 0.15s ease;
    }
    .metric-card:hover {
        border-color: #484f58;
        transform: translateY(-2px);
    }
    .metric-card-accent-blue { border-top-color: #58a6ff; }
    .metric-card-accent-green { border-top-color: #2ea043; }
    .metric-card-accent-purple { border-top-color: #a371f7; }
    .metric-card-accent-amber { border-top-color: #d29922; }

    .metric-value {
        font-size: 1.6rem;
        font-weight: 700;
        margin: 0.2rem 0;
        color: #f0f6fc;
    }
    .metric-label {
        font-size: 0.72rem;
        color: #8b949e;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        font-weight: 600;
    }
    .metric-delta {
        font-size: 0.75rem;
        font-weight: 400;
        margin-top: 0.2rem;
        color: #8b949e;
    }

    /* Routing Log Telemetry Cards */
    .log-card {
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 6px;
        padding: 0.75rem 1rem;
        margin-bottom: 0.5rem;
        border-left: 3px solid;
    }
    .log-card-t1 { border-left-color: #2ea043; }
    .log-card-t2 { border-left-color: #d29922; }
    .log-card-t3 { border-left-color: #f85149; }

    .badge-tier {
        font-size: 0.7rem;
        font-weight: 600;
        padding: 2px 7px;
        border-radius: 4px;
        text-transform: uppercase;
        font-family: 'JetBrains Mono', monospace;
    }
    .badge-tier-1 { background-color: rgba(46, 160, 67, 0.15); color: #3fb950; border: 1px solid rgba(46, 160, 67, 0.3); }
    .badge-tier-2 { background-color: rgba(210, 153, 34, 0.15); color: #d29922; border: 1px solid rgba(210, 153, 34, 0.3); }
    .badge-tier-3 { background-color: rgba(248, 81, 73, 0.15); color: #f85149; border: 1px solid rgba(248, 81, 73, 0.3); }

    /* Budget Progress Bar */
    .budget-bar-bg {
        background-color: #21262d;
        border-radius: 4px;
        height: 6px;
        overflow: hidden;
        margin: 0.4rem 0;
    }
    .budget-bar-fill {
        height: 100%;
        border-radius: 4px;
    }

    /* Sidebar Section Titles */
    .sidebar-section-title {
        font-size: 0.7rem;
        text-transform: uppercase;
        letter-spacing: 1px;
        color: #8b949e;
        font-weight: 600;
        margin: 1.1rem 0 0.4rem 0;
    }

    /* How It Works Container */
    .how-it-works {
        background-color: #161b22;
        border-radius: 8px;
        padding: 1.25rem 1.5rem;
        border: 1px solid #30363d;
        margin: 1rem 0;
    }

    /* Dividers */
    .section-divider {
        border: none;
        height: 1px;
        background-color: #30363d;
        margin: 1.5rem 0;
    }

    /* Hide Streamlit Chrome */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
</style>
""", unsafe_allow_html=True)


# ─── Session State Initialization ─────────────────────────────────────
def init_session_state():
    if "model_pool" not in st.session_state:
        st.session_state.model_pool = ModelPool()
    if "tracker" not in st.session_state:
        st.session_state.tracker = CarbonTracker()
    if "baseline_latencies" not in st.session_state:
        st.session_state.baseline_latencies = {}
    if "models_loaded" not in st.session_state:
        st.session_state.models_loaded = False
    if "routing_log" not in st.session_state:
        st.session_state.routing_log = []

init_session_state()


# ─── Helper: Load models and benchmark ────────────────────────────────
def ensure_models_loaded():
    """Load all models and cache baseline latencies."""
    if not st.session_state.models_loaded:
        pool = st.session_state.model_pool
        for tier in [1, 2, 3]:
            result = pool.run_inference(tier, num_passes=3)
            st.session_state.baseline_latencies[tier] = result["latency_ms"]
        st.session_state.models_loaded = True


# ─── Helper: Process a single query ──────────────────────────────────
def process_query(query: str):
    """Route a query, run inference, and record carbon."""
    pool = st.session_state.model_pool
    tracker = st.session_state.tracker

    # Estimate tier costs for budget-aware routing
    tier_costs = {}
    for t in [1, 2, 3]:
        lat = st.session_state.baseline_latencies.get(t, 10.0)
        tier_costs[t] = tracker.estimate_emission(lat, TIER_POWER_WATTS[t])

    # Route
    decision = route_query(query, tracker.budget_remaining, tier_costs)

    # Run actual inference
    result = pool.run_inference(decision.tier, num_passes=3)

    # Get baseline (Tier 3) latency
    baseline_lat = st.session_state.baseline_latencies.get(3, result["latency_ms"])

    # Record carbon event
    event = tracker.record_event(
        query=query,
        tier=decision.tier,
        model_name=result["model_name"],
        latency_ms=result["latency_ms"],
        power_watts=result["power_watts"],
        baseline_latency_ms=baseline_lat,
        baseline_power_watts=TIER_POWER_WATTS[3],
    )

    # Add to routing log
    st.session_state.routing_log.append({
        "decision": decision,
        "result": result,
        "event": event,
    })

    return decision, result, event


# ─── TOP NAVIGATION & HEADER ───────────────────────────────────────────
st.markdown("""
<div class="app-nav">
    <div class="app-logo">EcoRoute</div>
    <div class="app-nav-links">
        <a class="app-nav-link" href="#dashboard">Dashboard</a>
        <a class="app-nav-link" href="#routing-logs">Routing Logs</a>
        <a class="app-nav-link" href="#analytics">Metrics</a>
    </div>
    <div class="app-status-badge">
        <div class="status-dot"></div> Connected
    </div>
</div>

<div class="header-container">
    <div class="header-title">EcoRoute</div>
    <div class="header-subtitle">
        Dynamic Model Routing Engine — Automatically route queries to optimal model tiers based on task complexity and carbon constraints.
    </div>
    <span class="header-tag">Production Engine</span>
</div>
""", unsafe_allow_html=True)


# ─── SIDEBAR ──────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### Configuration")

    # Grid Region
    st.markdown('<p class="sidebar-section-title">Grid Region</p>', unsafe_allow_html=True)
    grid_options = list(GRID_PRESETS.keys())
    grid_choice = st.selectbox(
        "Select electricity grid",
        grid_options,
        index=0,
        help="Carbon intensity varies by grid provider and region",
        label_visibility="collapsed",
    )
    grid_info = GRID_PRESETS[grid_choice]
    st.caption(grid_info['description'])

    # Carbon Budget
    st.markdown('<p class="sidebar-section-title">Carbon Budget</p>', unsafe_allow_html=True)
    budget_options = list(BUDGET_PRESETS.keys())
    budget_choice = st.selectbox(
        "Set carbon budget",
        budget_options,
        index=1,
        help="Automated tier downgrading activates under tight budget constraints",
        label_visibility="collapsed",
    )

    # Update tracker if settings changed
    tracker = st.session_state.tracker
    if tracker.grid_region != grid_choice or tracker.budget_name != budget_choice:
        old_events = tracker.events.copy()
        st.session_state.tracker = CarbonTracker(grid_choice, budget_choice)
        st.session_state.tracker.events = old_events

    tracker = st.session_state.tracker

    # Budget progress bar
    if budget_choice != "Unlimited":
        used_pct = tracker.budget_used_percent
        bar_color = "#2ea043" if used_pct < 60 else "#d29922" if used_pct < 85 else "#f85149"
        st.markdown(f"""
        <div style="margin: 0.5rem 0;">
            <div style="display: flex; justify-content: space-between; font-size: 0.78rem; color: #8b949e;">
                <span>Used: {tracker.total_carbon_used:.4f}g</span>
                <span>Budget: {tracker.budget_total:.1f}g</span>
            </div>
            <div class="budget-bar-bg">
                <div class="budget-bar-fill" style="width: {min(used_pct, 100):.1f}%; background: {bar_color};"></div>
            </div>
            <div style="text-align: center; font-size: 0.75rem; color: {bar_color}; font-weight: 500; margin-top: 2px;">
                {used_pct:.1f}% utilized
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.divider()

    # Model Tier Reference
    st.markdown('<p class="sidebar-section-title">Model Tiers</p>', unsafe_allow_html=True)
    for tier_num, config in TIER_CONFIG.items():
        st.markdown(
            f"**{config['label']}**  \n"
            f"_{config['name']}_ · {config['params']} parameters  \n"
            f"{config['description']}"
        )
        st.caption("")

    st.divider()

    # Reset Button
    if st.button("Reset Session State", use_container_width=True):
        st.session_state.tracker = CarbonTracker(grid_choice, budget_choice)
        st.session_state.routing_log = []
        st.rerun()


# ─── LOAD MODELS ──────────────────────────────────────────────────────
with st.spinner("Initializing model pool..."):
    ensure_models_loaded()


# ─── MAIN CONTENT AREA ───────────────────────────────────────────────

# ── Top Metrics Row ───────────────────────────────────────────────────
tracker = st.session_state.tracker

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown(f"""
    <div class="metric-card metric-card-accent-blue">
        <p class="metric-label">Total Telemetry Requests</p>
        <p class="metric-value" style="color: #58a6ff;">{tracker.total_queries}</p>
        <p class="metric-delta">Session Execution Count</p>
    </div>
    """, unsafe_allow_html=True)

with col2:
    savings = tracker.total_savings
    st.markdown(f"""
    <div class="metric-card metric-card-accent-green">
        <p class="metric-label">Carbon Offset</p>
        <p class="metric-value" style="color: #3fb950;">{savings:.4f}<span style="font-size: 1rem; color: #8b949e;">g</span></p>
        <p class="metric-delta">vs Static Baseline Allocation</p>
    </div>
    """, unsafe_allow_html=True)

with col3:
    avg_pct = tracker.avg_savings_percent
    st.markdown(f"""
    <div class="metric-card metric-card-accent-purple">
        <p class="metric-label">Efficiency Delta</p>
        <p class="metric-value" style="color: #a371f7;">{avg_pct:.1f}<span style="font-size: 1rem; color: #8b949e;">%</span></p>
        <p class="metric-delta">Net Carbon Overhead Reduction</p>
    </div>
    """, unsafe_allow_html=True)

with col4:
    dist = tracker.tier_distribution()
    dominant = max(dist, key=dist.get) if tracker.total_queries > 0 else 1
    dominant_label = TIER_CONFIG[dominant]["label"]
    st.markdown(f"""
    <div class="metric-card metric-card-accent-amber">
        <p class="metric-label">Dominant Tier</p>
        <p class="metric-value" style="color: {TIER_CONFIG[dominant]['color']}; font-size: 1.35rem;">{dominant_label}</p>
        <p class="metric-delta">T1: {dist[1]} · T2: {dist[2]} · T3: {dist[3]}</p>
    </div>
    """, unsafe_allow_html=True)


st.markdown('<hr class="section-divider">', unsafe_allow_html=True)


# ── Query Input & Preset Section ───────────────────────────────────────
st.markdown("### Request Evaluation & Routing")

# Preset Query Buttons for Quick Testing
st.caption("Quick Test Presets:")
preset_col1, preset_col2, preset_col3, preset_col4 = st.columns(4)

if "query_input_val" not in st.session_state:
    st.session_state.query_input_val = ""

with preset_col1:
    if st.button("Simple Lookup (T1)", use_container_width=True):
        st.session_state.query_input_val = "What is the capital of Japan?"

with preset_col2:
    if st.button("Technical Explanation (T2)", use_container_width=True):
        st.session_state.query_input_val = "Explain how neural networks learn through backpropagation."

with preset_col3:
    if st.button("System Architecture (T3)", use_container_width=True):
        st.session_state.query_input_val = "Design a microservices architecture for real-time stock trading with fault tolerance and caching."

with preset_col4:
    if st.button("Multi-Step Analysis (T3)", use_container_width=True):
        st.session_state.query_input_val = "Analyze trade-offs between model accuracy and energy efficiency. Consider pruning, quantization, and distillation."


input_col, demo_col = st.columns([3, 1])

with input_col:
    user_query = st.text_area(
        "Query Payload",
        value=st.session_state.query_input_val,
        placeholder="Enter input prompt or task payload specification...",
        height=85,
        label_visibility="collapsed",
    )
    route_btn = st.button("Route Query Payload", type="primary", use_container_width=True)

with demo_col:
    st.markdown("**Automated Benchmarks**")
    run_batch = st.button("Execute Full Test Suite", use_container_width=True, help="Execute automated test suite across 18 query patterns")
    st.caption(f"{len(SAMPLE_QUERIES)} patterns across complexity tiers")


# ── Process Single Query ─────────────────────────────────────────────
if route_btn and user_query.strip():
    with st.spinner("Evaluating query complexity and routing..."):
        decision, result, event = process_query(user_query.strip())

    tier_config = TIER_CONFIG[decision.tier]

    st.success(f"Execution Target: **{tier_config['label']}** ({tier_config['name']}) | "
               f"Latency: {result['latency_ms']:.1f}ms | Carbon: {event.carbon_g:.6f}g CO₂e")

    with st.expander("Routing Diagnostics & Signals", expanded=True):
        st.markdown(f"**Complexity Score Index:** `{decision.complexity_score:.3f}`")
        for reason in decision.reasoning:
            st.markdown(f"- {reason}")
        if decision.downgraded:
            st.warning(f"Constraint Applied: Downgraded Tier {decision.original_tier} → Tier {decision.tier} due to carbon budget threshold.")

    st.rerun()

elif route_btn:
    st.warning("Please input a query payload.")


# ── Process Batch Demo ────────────────────────────────────────────────
if run_batch:
    progress_bar = st.progress(0, text="Executing test suite...")

    for i, query in enumerate(SAMPLE_QUERIES):
        process_query(query)
        progress_bar.progress((i + 1) / len(SAMPLE_QUERIES), text=f"Evaluating query pattern {i+1}/{len(SAMPLE_QUERIES)}...")
        time.sleep(0.04)

    progress_bar.empty()
    st.success(f"Completed execution of {len(SAMPLE_QUERIES)} query patterns.")
    st.rerun()


# ── Budget Warning ────────────────────────────────────────────────────
if tracker.is_budget_exceeded():
    st.error("Carbon budget limit reached. Enforcing Tier 1 allocation for subsequent requests.")
elif tracker.budget_used_percent > 75 and tracker.budget_total != float("inf"):
    st.warning(f"Carbon budget at {tracker.budget_used_percent:.0f}% capacity. Dynamic constraint active.")


st.markdown('<hr class="section-divider">', unsafe_allow_html=True)


# ── Routing Log (Telemetry Data Table View) ───────────────────────────
if st.session_state.routing_log:
    st.markdown("### Telemetry & Routing Stream")

    for entry in reversed(st.session_state.routing_log[-20:]):
        d = entry["decision"]
        e = entry["event"]
        config = TIER_CONFIG[d.tier]
        log_class = f"log-card-t{d.tier}"
        badge_class = f"badge-tier-{d.tier}"

        downgrade_badge = ""
        if d.downgraded:
            downgrade_badge = '<span style="background-color: rgba(248, 81, 73, 0.15); color: #f85149; border: 1px solid rgba(248, 81, 73, 0.3); font-size: 0.68rem; padding: 1px 5px; border-radius: 4px; font-weight: 600; margin-left: 6px;">CONSTRAINED</span>'

        card_html = f'<div class="log-card {log_class}"><div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;"><div style="display: flex; align-items: center; gap: 8px;"><span class="badge-tier {badge_class}">Tier {d.tier}</span><span style="font-weight: 600; color: #f0f6fc; font-size: 0.85rem;">{config["name"]}</span>{downgrade_badge}</div><div class="mono-data" style="font-size: 0.78rem; color: #8b949e;">Index: <span style="color: #58a6ff;">{d.complexity_score:.3f}</span> | Latency: <span style="color: #c9d1d9;">{e.latency_ms:.1f}ms</span> | CO₂e: <span style="color: #3fb950;">{e.carbon_g:.6f}g</span></div></div><div style="color: #8b949e; font-size: 0.82rem; font-family: monospace; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">{e.query}</div></div>'
        st.markdown(card_html, unsafe_allow_html=True)


    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)


    # ── Charts ────────────────────────────────────────────────────────
    st.markdown("### Performance Metrics")

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        scaled = tracker.scale_to_10k()
        fig1 = go.Figure()

        fig1.add_trace(go.Bar(
            x=["Static Baseline (Tier 3)"],
            y=[scaled["baseline_carbon_g"]],
            name="Baseline",
            marker_color="#f85149",
            text=[f"{scaled['baseline_carbon_g']:.2f}g"],
            textposition="outside",
        ))
        fig1.add_trace(go.Bar(
            x=["EcoRoute Router"],
            y=[scaled["eco_carbon_g"]],
            name="EcoRoute",
            marker_color="#2ea043",
            text=[f"{scaled['eco_carbon_g']:.2f}g"],
            textposition="outside",
        ))

        fig1.update_layout(
            title=dict(text="Emissions per 10,000 Inferences (gCO₂e)", font=dict(size=13, color="#c9d1d9")),
            yaxis_title="gCO₂e",
            template="plotly_dark",
            paper_bgcolor="#161b22",
            plot_bgcolor="#161b22",
            showlegend=False,
            height=360,
            margin=dict(t=40, b=40, l=40, r=40),
            font=dict(color="#8b949e"),
        )
        st.plotly_chart(fig1, use_container_width=True)

    with chart_col2:
        dist = tracker.tier_distribution()
        labels = [TIER_CONFIG[t]["label"] for t in [1, 2, 3]]
        values = [dist[t] for t in [1, 2, 3]]
        colors = [TIER_CONFIG[t]["color"] for t in [1, 2, 3]]

        fig2 = go.Figure(data=[go.Pie(
            labels=labels,
            values=values,
            hole=0.55,
            marker=dict(colors=colors),
            textinfo="percent+value",
            textfont=dict(size=12, color="#ffffff"),
        )])
        fig2.update_layout(
            title=dict(text="Workload Allocation by Model Tier", font=dict(size=13, color="#c9d1d9")),
            template="plotly_dark",
            paper_bgcolor="#161b22",
            plot_bgcolor="#161b22",
            height=360,
            margin=dict(t=40, b=40, l=20, r=20),
            font=dict(color="#8b949e"),
            legend=dict(orientation="h", yanchor="bottom", y=-0.15),
        )
        st.plotly_chart(fig2, use_container_width=True)


    if len(tracker.events) >= 3:
        st.markdown("#### Emissions per Request Timeline")

        events = tracker.events
        fig3 = go.Figure()

        fig3.add_trace(go.Scatter(
            x=list(range(1, len(events) + 1)),
            y=[e.baseline_carbon_g for e in events],
            name="Static Baseline",
            line=dict(color="#f85149", width=1.5, dash="dash"),
            mode="lines",
        ))
        fig3.add_trace(go.Scatter(
            x=list(range(1, len(events) + 1)),
            y=[e.carbon_g for e in events],
            name="EcoRoute Managed",
            line=dict(color="#3fb950", width=2),
            mode="lines+markers",
            marker=dict(
                size=6,
                color=[TIER_CONFIG[e.tier]["color"] for e in events],
            ),
        ))

        fig3.update_layout(
            xaxis_title="Request Index",
            yaxis_title="gCO₂e",
            template="plotly_dark",
            paper_bgcolor="#161b22",
            plot_bgcolor="#161b22",
            height=320,
            margin=dict(t=20, b=40, l=40, r=40),
            font=dict(color="#8b949e"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
        )
        st.plotly_chart(fig3, use_container_width=True)


# ── How It Works (shown when no queries yet) ──────────────────────────
if not st.session_state.routing_log:
    st.markdown("### System Overview")

    st.markdown("""
    <div class="how-it-works">
        <p style="color: #c9d1d9; font-size: 0.9rem; line-height: 1.6; margin: 0 0 0.75rem 0;">
            <strong>Problem Statement:</strong> Enterprise AI deployments often route all inference requests to high-parameter frontier models regardless of query complexity, resulting in excess compute energy and carbon overhead.
        </p>
        <p style="color: #c9d1d9; font-size: 0.9rem; line-height: 1.6; margin: 0;">
            <strong>Routing Solution:</strong> EcoRoute evaluates incoming request complexity against a multi-signal index (length, syntactic structure, keyword semantics) and assigns the execution to the minimal viable model tier.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Clean Pipeline Architecture
    st.markdown("#### Execution Architecture")
    pipeline_cols = st.columns(4)

    steps = [
        ("Ingest", "Request Payload", "Receives input string & budget state", "#58a6ff"),
        ("Evaluate", "Complexity Scorer", "Calculates complexity index (0.0 – 1.0)", "#a371f7"),
        ("Allocate", "Tier Selection", "Assigns execution to target model tier", "#d29922"),
        ("Benchmark", "Telemetry & Audit", "Logs latency, power & CO₂e savings", "#2ea043"),
    ]

    for col, (title, subtitle, desc, color) in zip(pipeline_cols, steps):
        with col:
            st.markdown(f"""
            <div style="padding: 1rem; background-color: #161b22; border-radius: 6px;
                        border: 1px solid #30363d; border-top: 3px solid {color}; text-align: left;">
                <div style="font-size: 0.85rem; font-weight: 700; color: {color};">{title}</div>
                <div style="font-size: 0.8rem; font-weight: 600; color: #f0f6fc; margin: 2px 0 4px 0;">{subtitle}</div>
                <div style="font-size: 0.75rem; color: #8b949e;">{desc}</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("")
    st.info("Input a query above or click 'Run Sample Suite' to execute automated benchmarks.")


# ─── Footer ───────────────────────────────────────────────────────────
st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
st.markdown("""
<div style="text-align: center; color: #8b949e; font-size: 0.78rem; padding: 0.5rem 0;">
    EcoRoute System · Dynamic Model Allocation Engine
</div>
""", unsafe_allow_html=True)
