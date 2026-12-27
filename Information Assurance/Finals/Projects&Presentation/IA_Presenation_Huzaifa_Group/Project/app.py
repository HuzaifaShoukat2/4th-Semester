"""Interactive Zero Trust Access Controller & Microsegmentation Simulator Dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.zta_engine import ZeroTrustEngine

st.set_page_config(
    page_title="Zero Trust Access Controller & Microsegmentation Simulator",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom styling for badges and cards
st.markdown(
    """
    <style>
    .status-badge-allow {
        background-color: #0f5132;
        color: #d1e7dd;
        border: 2px solid #198754;
        border-radius: 10px;
        padding: 18px 24px;
        font-size: 1.5rem;
        font-weight: 700;
        text-align: center;
        letter-spacing: 0.04em;
        margin-bottom: 12px;
    }
    .status-badge-deny {
        background-color: #842029;
        color: #f8d7da;
        border: 2px solid #dc3545;
        border-radius: 10px;
        padding: 18px 24px;
        font-size: 1.5rem;
        font-weight: 700;
        text-align: center;
        letter-spacing: 0.04em;
        margin-bottom: 12px;
    }
    .policy-box {
        background-color: rgba(128, 128, 128, 0.08);
        border-left: 4px solid #0d6efd;
        padding: 14px 18px;
        border-radius: 6px;
        margin-bottom: 12px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_engine() -> ZeroTrustEngine:
    """Initialize a shared ZeroTrustEngine instance for policy metadata."""
    return ZeroTrustEngine()


def init_session_state(engine: ZeroTrustEngine) -> None:
    """Initialize SIEM audit log in Streamlit session state."""
    if "siem_logs" not in st.session_state:
        st.session_state.siem_logs = []
        # Seed one initial baseline evaluation so the SIEM view is immediately informative
        initial_decision = engine.evaluate_request(
            user_role="Finance Manager",
            source_zone="Finance Subnet",
            target_zone="Database Cluster",
            device_health_score=88,
            protocol="PostgreSQL/TLS (5432)",
        )
        st.session_state.siem_logs.insert(0, initial_decision["Log_Entry"])


def render_health_gauge(score: int, min_required: int | None) -> go.Figure:
    """Render a Plotly gauge chart showing device posture against policy threshold."""
    bar_color = "#198754" if (min_required is None or score >= min_required) else "#dc3545"
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            title={"text": "Device Health Score", "font": {"size": 16}},
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": bar_color},
                "steps": [
                    {"range": [0, 50], "color": "rgba(220, 53, 69, 0.2)"},
                    {"range": [50, 80], "color": "rgba(255, 193, 7, 0.2)"},
                    {"range": [80, 100], "color": "rgba(25, 135, 84, 0.2)"},
                ],
                "threshold": {
                    "line": {"color": "#0d6efd", "width": 4},
                    "thickness": 0.75,
                    "value": min_required if min_required is not None else 0,
                },
            },
        )
    )
    fig.update_layout(height=240, margin=dict(l=20, r=20, t=40, b=10))
    return fig


def main() -> None:
    engine = get_engine()
    init_session_state(engine)

    st.title("🛡️ Zero Trust Access Controller & Microsegmentation Simulator")
    st.caption(
        "Policy Decision Point (PDP) & Policy Enforcement Point (PEP) Simulator — "
        "Aligned with NIST SP 800-207"
    )

    # --- Sidebar Controls ---
    st.sidebar.header("Access Request Parameters")

    roles = engine.user_roles
    zones = list(engine.network_zones.keys())
    protocols = list(engine.protocols.keys())

    user_role = st.sidebar.selectbox("User Role", options=roles, index=0)
    source_zone = st.sidebar.selectbox("Source Network Zone", options=zones, index=0)
    target_zone = st.sidebar.selectbox(
        "Target Resource Zone",
        options=zones,
        index=zones.index("Database Cluster") if "Database Cluster" in zones else 0,
    )
    protocol = st.sidebar.selectbox("Requested Protocol / Port", options=protocols, index=0)
    device_health_score = st.sidebar.slider(
        "Device Health Score (Posture)",
        min_value=0,
        max_value=100,
        value=85,
        step=1,
        help="Endpoint compliance score (0 = Compromised, 100 = Fully Patched & Compliant)",
    )

    st.sidebar.markdown("---")
    log_clicked = st.sidebar.button(
        "Simulate & Log Request to SIEM", type="primary", use_container_width=True
    )
    if st.sidebar.button("Clear SIEM Audit Log", use_container_width=True):
        st.session_state.siem_logs = []
        st.rerun()

    # Evaluate current sidebar state in real time without mutating shared engine log on slider drag
    live_engine = ZeroTrustEngine()
    decision = live_engine.evaluate_request(
        user_role=user_role,
        source_zone=source_zone,
        target_zone=target_zone,
        device_health_score=device_health_score,
        protocol=protocol,
    )

    if log_clicked:
        st.session_state.siem_logs.insert(0, decision["Log_Entry"])
        st.toast(f"Logged {decision['Status']} event to SIEM Audit Log.", icon="📋")

    # --- Main View: Real-Time PDP Decision ---
    col_decision, col_gauge = st.columns([2, 1])

    with col_decision:
        st.subheader("Real-Time Policy Decision (PDP / PEP)")
        if decision["Status"] == "ALLOW":
            st.markdown(
                '<div class="status-badge-allow">✅ ACCESS GRANTED (ALLOW)</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="status-badge-deny">⛔ ACCESS BLOCKED (DENY)</div>',
                unsafe_allow_html=True,
            )

        st.markdown(
            f"""
            <div class="policy-box">
                <strong>Policy Explanation:</strong> {decision["Reason"]}<br/>
                <strong>Enforcement Action (PEP):</strong> <code>{decision["Enforcement_Action"]}</code><br/>
                <strong>Rule Triggered:</strong> {decision["Rule_Triggered"]}<br/>
                <strong>Framework Reference:</strong> {decision["NIST_Reference"]}
            </div>
            """,
            unsafe_allow_html=True,
        )

        m1, m2, m3 = st.columns(3)
        m1.metric("Identity", user_role)
        m2.metric("Path", f"{source_zone} → {target_zone}")
        m3.metric("Protocol", protocol)

    with col_gauge:
        target_policy = engine.target_policies.get(target_zone, {})
        min_req = target_policy.get("min_health_score")
        st.plotly_chart(
            render_health_gauge(device_health_score, min_req),
            use_container_width=True,
        )
        if min_req is not None:
            st.caption(f"Blue threshold line = Minimum required score ({min_req}) for `{target_zone}`.")

    # --- Telemetry Section: SIEM Central Audit Log ---
    st.markdown("---")
    st.subheader("📡 SIEM Central Audit Log & Telemetry")

    if st.session_state.siem_logs:
        df_logs = pd.DataFrame(st.session_state.siem_logs)

        total_reqs = len(df_logs)
        allowed_reqs = int((df_logs["Status"] == "ALLOW").sum())
        denied_reqs = int((df_logs["Status"] == "DENY").sum())
        block_rate = (denied_reqs / total_reqs * 100) if total_reqs else 0.0

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Total Evaluated Sessions", total_reqs)
        k2.metric("Allowed Sessions", allowed_reqs)
        k3.metric("Blocked Sessions", denied_reqs)
        k4.metric("Block Rate", f"{block_rate:.1f}%")

        table_col, chart_col = st.columns([2.2, 1])
        with table_col:
            st.dataframe(
                df_logs,
                use_container_width=True,
                hide_index=True,
            )
        with chart_col:
            status_counts = df_logs["Status"].value_counts().reset_index()
            status_counts.columns = ["Status", "Count"]
            fig_pie = px.pie(
                status_counts,
                names="Status",
                values="Count",
                title="PDP Decision Distribution",
                color="Status",
                color_discrete_map={"ALLOW": "#198754", "DENY": "#dc3545"},
                hole=0.45,
            )
            fig_pie.update_layout(height=300, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig_pie, use_container_width=True)
    else:
        st.info(
            "No SIEM events logged yet. Adjust parameters in the sidebar and click "
            "**Simulate & Log Request to SIEM**."
        )


if __name__ == "__main__":
    main()
