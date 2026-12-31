"""Reusable Streamlit presentation helpers."""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from math import isfinite
from textwrap import wrap
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from src.dashboard.labels import CATEGORIES, category_label, course_label

OUTCOME_COLORS = {"Dropout": "#f2b3a5", "Enrolled": "#f4d68e", "Graduate": "#a5d8c7"}



def apply_theme() -> None:
    st.markdown(
        """<style>

        :root {
            --nav-surface: #172c4a;
            --on-navy: #ffffff;
            --action: #183b63;
            --action-hover: #285c8d;
            --highlight: #dcecf9;
            --highlight-hover: #c7e0f4;
            --on-highlight: #10233d;
            --inactive: #edf1f5;
            --on-inactive: #405267;
            --focus: #4386c6;
            --content-border: #d7e0e9;
            --card-shadow: 0 5px 18px rgba(23, 44, 74, .06);
        }

        .stApp { font-family: Inter, "Segoe UI", Arial, sans-serif; }
        [data-testid="stAppViewContainer"] .main .block-container {
            max-width: 1480px;
            padding: 1.7rem clamp(1rem, 2.8vw, 2.6rem) 3rem;
        }
        .stMain h1, .stMain h2, .stMain h3, .stMain h4 {
            letter-spacing: -.02em;
            line-height: 1.25;
            margin-top: 1.35rem;
            margin-bottom: .65rem;
        }
        .stMain h2 { font-size: 1.45rem; }
        .stMain h3 { font-size: 1.18rem; }
        .stMain h4 { font-size: 1rem; }
        .stMain p, .stMain li { line-height: 1.55; }

        /* Native fields and popovers keep their own Streamlit theme. */
        [data-testid="stSidebar"] {
            background: var(--nav-surface);
            border-right: 1px solid #233c5e;
        }
        [data-testid="stSidebar"] > div:first-child { padding-top: 1.2rem; }
        [data-testid="stSidebar"] [data-testid="stButton"] button {
            justify-content: flex-start;
            text-align: left;
            padding-left: .9rem;
            font-weight: 600;
            background: rgba(255,255,255,.055);
            border-color: rgba(255,255,255,.12);
        }
        [data-testid="stSidebar"] [data-testid="stButton"] button:hover {
            background: rgba(255,255,255,.14);
            border-color: rgba(255,255,255,.2);
        }
        [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] {
            background: var(--highlight);
            color: var(--on-highlight);
            border-color: var(--highlight);
        }
        [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"]:hover {
            background: var(--highlight-hover);
            color: var(--on-highlight);
        }
        [data-testid="stSidebar"] h3 {
            color: rgba(255,255,255,.72);
            font-size: .72rem;
            font-weight: 750;
            letter-spacing: .12em;
            margin: 1rem 0 .35rem;
            text-transform: uppercase;
        }
        [data-testid="stSidebar"] :is(h2, [data-testid="stCaptionContainer"],
            [data-testid="stWidgetLabel"], [data-testid="stMarkdownContainer"] strong,
            [data-testid="stTooltipIcon"], [data-testid="stSidebarCollapseButton"] button,
            [data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"]) {
            color: var(--on-navy);
        }
        .stApp [data-testid="stCaptionContainer"] { opacity: 1; }
        [data-testid="InputInstructions"] { display: none; }
        :is(.stButton, .stFormSubmitButton) button {
            background: var(--action);
            color: var(--on-navy);
            border: 1px solid var(--action);
            border-radius: 9px;
            min-height: 2.55rem;
            font-weight: 650;
            transition: background-color .15s ease, border-color .15s ease, transform .15s ease;
        }
        :is(.stButton, .stFormSubmitButton) button:enabled:hover {
            background: var(--action-hover);
            color: var(--on-navy);
            border-color: var(--action-hover);
        }
        .stButton button[kind="primary"] {
            background: var(--highlight);
            color: var(--on-highlight);
            border-color: #a9c9e6;
        }
        .stButton button[kind="primary"]:enabled:hover {
            background: var(--highlight-hover);
            color: var(--on-highlight);
            border-color: #80add3;
        }
        :is(.stButton, .stFormSubmitButton) button:disabled {
            background: var(--inactive);
            color: var(--on-inactive);
            border-color: #cbd5df;
            opacity: 1;
            cursor: not-allowed;
        }
        :is(.stButton, .stFormSubmitButton) button:focus-visible {
            outline: 3px solid var(--focus);
            outline-offset: 2px;
        }
        :is(input, textarea, [role="combobox"], [data-baseweb="select"]):focus-visible,
        [data-testid="stDownloadButton"] button:focus-visible {
            outline: 3px solid var(--focus);
            outline-offset: 2px;
        }
        :is(input, textarea)::placeholder { color: currentColor; opacity: .8; }
        .stMain :is([data-testid="stCaptionContainer"], [data-testid="stMetricLabel"],
            [data-testid="stAlert"] [data-testid="stMarkdownContainer"]) {
            color: inherit;
        }

        .prediction-saved {
            background: #dcfce7;
            color: #14532d;
            border-left: 4px solid #166534;
            border-radius: .5rem;
            padding: .9rem 1rem;
        }
        .dashboard-kicker { font-size: .78rem; font-weight: 700; letter-spacing: .11em; text-transform: uppercase; }
        .dashboard-title { font-size: 2rem; font-weight: 750; margin: .15rem 0 .35rem; }
        .dashboard-subtitle { color: inherit; line-height: 1.55; margin-bottom: 1.5rem; max-width: 72rem; }

        .metric-card { border: 1px solid rgba(82,102,125,.22); border: 1px solid color-mix(in srgb, currentColor 24%, transparent); border-radius: 14px; padding: 1.05rem 1.15rem; min-height: 118px; box-shadow: var(--card-shadow); }
        .metric-label { font-size: .84rem; font-weight: 600; line-height: 1.35; }
        .metric-value { font-size: 1.7rem; font-weight: 750; line-height: 1.2; margin-top: .45rem; }
        .metric-detail { font-size: .8rem; font-weight: 600; line-height: 1.35; margin-top: .25rem; }

        [data-testid="stForm"] {
            background: rgba(127, 148, 170, .045);
            border: 1px solid var(--content-border);
            border-radius: 14px;
            padding: 1rem 1.1rem .75rem;
        }
        [data-testid="stExpander"] {
            border: 1px solid var(--content-border);
            border-radius: 12px;
            overflow: hidden;
        }
        [data-testid="stAlert"] { border-radius: 11px; }
        [data-testid="stDataFrame"] {
            border: 1px solid var(--content-border);
            border-radius: 11px;
            overflow: hidden;
        }
        [data-testid="stPlotlyChart"] { max-width: 100%; min-width: 0; }
        [data-testid="stHorizontalBlock"] { gap: clamp(.65rem, 1.5vw, 1.35rem); }
        [data-testid="stMetric"] { min-width: 0; }
        [data-testid="stMetricLabel"] { line-height: 1.35; }
        [data-testid="stMetricValue"] { overflow-wrap: anywhere; }

        .login-brand { text-align: center; font-size: 1.65rem; font-weight: 750; letter-spacing: -.02em; margin-bottom: .25rem; }
        .login-caption { text-align: center; margin-bottom: 1.4rem; }

        @media (max-width: 850px) {
            [data-testid="stAppViewContainer"] .main .block-container {
                padding: 1.15rem 1rem 2rem;
            }
            .dashboard-title { font-size: 1.7rem; }
            .dashboard-subtitle { margin-bottom: 1.1rem; }
            .metric-card { min-height: 104px; padding: .85rem .9rem; }
            .metric-value { font-size: 1.45rem; }
        }
        @media (max-width: 520px) {
            .dashboard-title { font-size: 1.5rem; }
            .login-brand { font-size: 1.35rem; }
            [data-testid="stForm"] { padding: .8rem .75rem .6rem; }
        }

        [data-testid="stMetricValue"] > div, [data-testid="stMetricLabel"] p {
            white-space: normal;
            overflow-wrap: anywhere;
        }
        [data-testid="stMetricValue"] > div { font-size: clamp(1.1rem, 2vw, 2rem); }
        @media (max-width: 520px) {
            .stMainBlockContainer { padding-inline: 1rem; }
            .stMain :is(h1,h2,h3,p,button) { overflow-wrap: anywhere; }
        }
        [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {
            white-space: normal !important;
            overflow-wrap: anywhere;
        }
        </style>""",
        unsafe_allow_html=True,
    )


def page_heading(title: str, subtitle: str, section: str = "STUDENT SUCCESS") -> None:
    st.markdown(
        f'<div class="dashboard-kicker">{section}</div><div class="dashboard-title">{title}</div><div class="dashboard-subtitle">{subtitle}</div>',
        unsafe_allow_html=True,
    )


def kpi_cards(total: int, counts: Mapping[str, int]) -> None:
    cards = (
        ("Total Students", total, None),
        ("Dropout Students", int(counts.get("Dropout", 0)), "Dropout"),
        ("Enrolled Students", int(counts.get("Enrolled", 0)), "Enrolled"),
        ("Graduated Students", int(counts.get("Graduate", 0)), "Graduate"),
    )
    columns = st.columns(4)
    for column, (label, count, outcome) in zip(columns, cards):
        if outcome is None:
            detail = "Cohort total"
        else:
            percentage = count / total * 100 if total > 0 else 0.0
            detail = f"{percentage:.1f}% of students"
        column.markdown(
            f'<div class="metric-card"><div class="metric-label">{label}</div>'
            f'<div class="metric-value">{count:,}</div><div class="metric-detail">{detail}</div></div>',
            unsafe_allow_html=True,
        )


def cohort_summary_cards(total: int, risk_counts: Mapping[str, int]) -> None:
    """Show the filtered report total and the API's risk-level counts."""
    cards = (
        ("Students in report", total, "Matching assessed students"),
        ("High risk", int(risk_counts.get("High", 0)), "Based on original prediction"),
        ("Medium risk", int(risk_counts.get("Medium", 0)), "Based on original prediction"),
        ("Low risk", int(risk_counts.get("Low", 0)), "Based on original prediction"),
    )
    columns = st.columns(4)
    for column, (label, count, detail) in zip(columns, cards):
        column.markdown(
            f'<div class="metric-card"><div class="metric-label">{label}</div>'
            f'<div class="metric-value">{count:,}</div><div class="metric-detail">{detail}</div></div>',
            unsafe_allow_html=True,
        )


def risk_level_chart(counts: Mapping[str, int]) -> None:
    """Chart risk groups returned by the cohort report endpoint."""
    data = pd.DataFrame(
        [{"Risk level": level, "Students": int(counts.get(level, 0))}
         for level in ("High", "Medium", "Low")]
    )
    if int(data["Students"].sum()) == 0:
        st.info("There are no assessed students in this filtered cohort.")
        return
    fig = px.bar(
        data,
        x="Risk level",
        y="Students",
        color="Risk level",
        color_discrete_map={"High": "#c95b55", "Medium": "#d9a441", "Low": "#4b9b7e"},
        category_orders={"Risk level": ["High", "Medium", "Low"]},
        text="Students",
    )
    fig.update_traces(texttemplate="%{y:,}", textposition="outside", cliponaxis=False)
    fig.update_layout(
        title="Students by Risk Level",
        showlegend=False,
        xaxis_title="Risk level",
        yaxis_title="Students",
        margin=dict(t=55, b=10, l=10, r=10),
        height=360,
        autosize=True,
    )
    fig.update_yaxes(rangemode="tozero", automargin=True)
    _apply_chart_contrast(fig)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "responsive": True})


def model_performance_summary(summary: object) -> None:
    """Render the saved held-out performance without implying calibration or causality."""
    if not isinstance(summary, dict):
        st.info("Saved model performance is unavailable.")
        return
    held_out = summary.get("held_out_test")
    metrics = held_out.get("metrics") if isinstance(held_out, dict) else None
    if not isinstance(metrics, dict):
        st.info("Saved model performance is unavailable.")
        return

    numeric_fields = ("samples", "accuracy", "macro_f1", "weighted_f1")
    if any(
        field not in metrics
        or (
            field != "samples"
            and (
                not isinstance(metrics[field], (int, float))
                or isinstance(metrics[field], bool)
                or not isfinite(metrics[field])
            )
        )
        or (field == "samples" and (isinstance(metrics[field], bool) or not isinstance(metrics[field], int)))
        for field in numeric_fields
    ):
        st.info("Saved model performance is incomplete.")
        return

    st.markdown("### Saved model performance")
    st.caption(
        "Held-out test metrics from the published evaluation. These values describe "
        "the documented dataset split, not prospective performance on a new cohort."
    )
    columns = st.columns(4)
    columns[0].metric("Test records", f"{metrics['samples']:,}")
    columns[1].metric("Accuracy", f"{metrics['accuracy']:.1%}")
    columns[2].metric("Macro-F1", f"{metrics['macro_f1']:.1%}")
    columns[3].metric("Weighted-F1", f"{metrics['weighted_f1']:.1%}")

    per_class = metrics.get("per_class")
    if isinstance(per_class, dict):
        rows = []
        for label in ("Dropout", "Enrolled", "Graduate"):
            values = per_class.get(label)
            if isinstance(values, dict):
                rows.append({
                    "Outcome": label,
                    "Precision": values.get("precision"),
                    "Recall": values.get("recall"),
                    "F1": values.get("f1_score"),
                    "Support": values.get("support"),
                })
        if rows:
            st.markdown("#### Held-out per-class metrics")
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    weaknesses = summary.get("performance_weaknesses")
    if isinstance(weaknesses, list) and weaknesses:
        st.markdown("#### Known performance weaknesses")
        for weakness in weaknesses:
            if isinstance(weakness, str) and weakness.strip():
                st.markdown(f"- {weakness}")


def _outcome_data(counts: Mapping[str, int]) -> pd.DataFrame:
    data = pd.DataFrame(
        [{"Outcome": name, "Students": int(counts.get(name, 0))} for name in OUTCOME_COLORS]
    )
    total = int(data["Students"].sum())
    data["Share"] = data["Students"].map(lambda count: count / total * 100 if total else 0.0)
    return data




def _apply_chart_contrast(fig: Any) -> None:
    """Let Streamlit repaint Plotly text, grids and surfaces on theme changes."""
    fig.update_layout(
        font=dict(family="Arial, sans-serif", size=13),
        title_font=dict(family="Arial, sans-serif", size=18),
        legend=dict(font=dict(size=12), title_font=dict(size=12)),
        hoverlabel=dict(bgcolor="#ffffff", font=dict(color="#10233d")),
    )
    fig.update_traces(textfont=dict(size=13))
    # Pie labels sit on the same light outcome fills in either theme.
    fig.update_traces(selector=dict(type="pie"), insidetextfont=dict(color="#10233d"))


def outcome_chart(counts: Mapping[str, int]) -> None:
    """Show actual outcome counts and each outcome's share of the API total."""
    data = _outcome_data(counts)
    if int(data["Students"].sum()) == 0:
        st.info("There are no outcome records to chart yet.")
        return
    fig = px.pie(
        data,
        names="Outcome",
        values="Students",
        hole=.62,
        color="Outcome",
        color_discrete_map=OUTCOME_COLORS,
        custom_data=["Share"],
    )
    fig.update_traces(
        texttemplate="%{value:,}<br>%{percent}",
        textposition="inside",
        hovertemplate="%{label}<br>Students: %{value:,}<br>Share: %{customdata[0]:.1f}%<extra></extra>",
        marker_line_color="white",
        marker_line_width=3,
    )
    fig.update_layout(
        title="Student Outcome Distribution",
        showlegend=True,
        legend_title_text="Outcome",
        legend=dict(orientation="h", x=.5, xanchor="center", y=-.08, yanchor="top"),
        margin=dict(t=55, b=10, l=10, r=10),
        height=360,
        autosize=True,
    )
    _apply_chart_contrast(fig)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "responsive": True})


def outcome_bar_chart(counts: Mapping[str, int]) -> None:
    """Compare actual outcome counts and expose the corresponding percentage."""
    data = _outcome_data(counts)
    fig = px.bar(
        data,
        x="Outcome",
        y="Students",
        color="Outcome",
        color_discrete_map=OUTCOME_COLORS,
        category_orders={"Outcome": ["Dropout", "Enrolled", "Graduate"]},
        custom_data=["Share"],
    )
    fig.update_traces(
        texttemplate="%{y:,}",
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{x}<br>Students: %{y:,}<br>Share: %{customdata[0]:.1f}%<extra></extra>",
    )
    fig.update_layout(
        title="Student Counts by Outcome",
        showlegend=True,
        legend_title_text="Outcome",
        xaxis_title="Outcome",
        yaxis_title="Students",
        margin=dict(t=55, b=10, l=10, r=10),
        height=360,
        autosize=True,
    )
    fig.update_yaxes(rangemode="tozero", automargin=True)
    _apply_chart_contrast(fig)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "responsive": True})


def global_feature_importance_chart(result: Mapping[str, Any]) -> None:
    """Render the API's global SHAP ranking as an interactive horizontal chart."""
    raw_features = result.get("features")
    if not isinstance(raw_features, list):
        st.info("Global feature importance is not available for this model yet.")
        return

    features = [
        item for item in raw_features
        if isinstance(item, Mapping)
        and isinstance(item.get("feature_name"), str)
        and isinstance(item.get("mean_absolute_contribution"), (int, float))
        and not isinstance(item.get("mean_absolute_contribution"), bool)
        and isfinite(float(item.get("mean_absolute_contribution")))
    ]
    features.sort(key=lambda item: -float(item["mean_absolute_contribution"]))
    if not features:
        st.info("Global feature importance is not available for this model yet.")
        return

    data = pd.DataFrame(
        {
            "Feature": [item["feature_name"] for item in features],
            "Mean absolute SHAP contribution": [
                float(item["mean_absolute_contribution"]) for item in features
            ],
        }
    )
    fig = px.bar(
        data,
        x="Mean absolute SHAP contribution",
        y="Feature",
        orientation="h",
        custom_data=["Mean absolute SHAP contribution"],
    )
    fig.update_traces(
        marker_color="#3977b8",
        text=data["Mean absolute SHAP contribution"].map(lambda value: f"{value:.4f}"),
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}<br>Importance score: %{x:.6f}<extra></extra>",
    )
    fig.update_layout(
        title="Global Feature Importance",
        title_x=0.01,
        showlegend=False,
        xaxis_title="Mean absolute SHAP",
        yaxis_title=None,
        margin=dict(t=55, b=55, l=24, r=42),
        height=max(420, 66 * len(features) + 100),
    )
    fig.update_yaxes(
        categoryorder="array",
        categoryarray=list(reversed(data["Feature"].tolist())),
        tickmode="array",
        tickvals=data["Feature"].tolist(),
        ticktext=["<br>".join(wrap(name, 16)) for name in data["Feature"]],
        tickfont=dict(size=11),
        automargin=True,
    )
    fig.update_xaxes(range=[0, max(data["Mean absolute SHAP contribution"].max() * 1.55, 1e-9)], automargin=True, nticks=4)
    _apply_chart_contrast(fig)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "responsive": True})


def students_table(items: list[dict[str, Any]]) -> None:
    if not items:
        st.info("No student records match these filters.")
        return
    frame = pd.DataFrame(items).rename(columns={
        "student_id": "Student ID", "synthetic_name": "Student", "course": "Course", "outcome": "Outcome"
    })
    st.dataframe(frame, width="stretch", hide_index=True)


def decision_support_notice() -> None:
    st.info("Outcome information is for human review and decision support. It is not an automatic decision about any student.")


def prediction_result(prediction: Mapping[str, Any], chart_instance: str = "main") -> None:
    """Render backend prediction values using the dashboard chart styling."""
    outcome = prediction.get("predicted_outcome")
    outcome = outcome.strip() if isinstance(outcome, str) and outcome.strip() else "Outcome unavailable"
    probabilities = prediction.get("probabilities")
    probabilities = probabilities if isinstance(probabilities, Mapping) else {}
    outcomes = ("Dropout", "Enrolled", "Graduate")

    with st.container(border=True):
        decision_support_notice()
        st.caption("ORIGINAL MODEL PREDICTION")
        st.subheader(outcome)
        probability_cols = st.columns(3)
        valid_probabilities: list[tuple[str, float]] = []
        for column, label in zip(probability_cols, outcomes):
            value = probabilities.get(label)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and pd.notna(value) and 0 <= value <= 1:
                probability = float(value)
                valid_probabilities.append((label, probability))
                column.metric(label, f"{probability:.1%}")
            else:
                column.metric(label, "Not available")

        if valid_probabilities:
            chart_data = pd.DataFrame(valid_probabilities, columns=["Outcome", "Probability"])
            fig = px.bar(
                chart_data,
                x="Outcome",
                y="Probability",
                color="Outcome",
                color_discrete_map=OUTCOME_COLORS,
                category_orders={"Outcome": list(outcomes)},
                text=chart_data["Probability"].map(lambda value: f"{value: .1%}"),
            )
            fig.update_traces(
                textposition="outside",
                cliponaxis=False,
                hovertemplate="%{x}<br>Probability: %{y:.1%}<extra></extra>",
            )
            fig.update_layout(
                title="Outcome probabilities",
                showlegend=False,
                xaxis_title=None,
                yaxis_title="Probability",
                yaxis=dict(range=[0, 1.14], tickformat=".0%", automargin=True),
                margin=dict(t=50, b=10, l=10, r=10),
                height=280,
            )
            _apply_chart_contrast(fig)
            prediction_id = prediction.get("prediction_id")
            if not isinstance(prediction_id, str) or not prediction_id.strip():
                prediction_id = f"{prediction.get('student_id', 'unknown')}_{prediction.get('generated_at', 'unknown')}"
            safe_identity = "".join(
                character if character.isalnum() or character in "-_" else "_"
                for character in prediction_id
            )
            safe_instance = "".join(
                character if character.isalnum() or character in "-_" else "_"
                for character in chart_instance
            )
            st.plotly_chart(
                fig,
                width="stretch",
                config={"displayModeBar": False, "responsive": True},
                key=f"prediction_probabilities_{safe_instance}_{safe_identity}",
            )
        else:
            st.info("The API response did not include valid outcome probabilities to chart.")

        model_version = prediction.get("model_version_id")
        model_version = model_version.strip() if isinstance(model_version, str) and model_version.strip() else "Not available"
        generated_at = prediction.get("generated_at")
        try:
            prediction_date = datetime.fromisoformat(generated_at.replace("Z", "+00:00")).strftime("%d/%m/%Y %H:%M")
        except (AttributeError, ValueError):
            prediction_date = "Not available"
        details = st.columns(2)
        details[0].caption(f"Model version: {model_version}")
        details[1].caption(f"Prediction timestamp: {prediction_date}")


def prediction_review_summary(prediction: Mapping[str, Any]) -> None:
    """Show Advisor review fields separately from the unchanged model prediction."""
    review = prediction.get("review")
    st.markdown("#### HUMAN REVIEW")
    if not isinstance(review, Mapping):
        st.info("Review status: Pending. No Advisor review has been recorded.")
        return

    action = review.get("action")
    action = action.strip() if isinstance(action, str) and action.strip() else "Unavailable"
    reviewed_outcome = review.get("human_reviewed_outcome")
    if isinstance(reviewed_outcome, str) and reviewed_outcome.strip():
        outcome_label = reviewed_outcome.strip()
    elif action == "Dismissed":
        outcome_label = "None - no reviewed outcome was assigned"
    elif action == "Accepted":
        outcome_label = "Original model prediction accepted; no replacement outcome assigned"
    else:
        outcome_label = "Not available"

    reason = review.get("reason")
    reviewed_at = review.get("reviewed_at")
    if isinstance(reviewed_at, str) and reviewed_at.strip():
        try:
            reviewed_at = datetime.fromisoformat(reviewed_at.replace("Z", "+00:00")).strftime("%d/%m/%Y %H:%M")
        except ValueError:
            pass
    else:
        reviewed_at = "Not available"

    st.markdown(f"**Review status:** {action}")
    st.markdown(f"**Reviewed outcome:** {outcome_label}")
    st.markdown("**Advisor reason:**")
    st.write(reason.strip() if isinstance(reason, str) and reason.strip() else "No reason recorded.")
    st.markdown(f"**Review timestamp:** {reviewed_at}")


def prediction_review_option_label(prediction: Mapping[str, Any]) -> str:
    """Build a human-readable selector label with a compact prediction identifier."""
    student_id = prediction.get("student_id")
    student_label = (
        student_id.strip()
        if isinstance(student_id, str) and student_id.strip()
        else "Student ID unavailable"
    )
    outcome = prediction.get("predicted_outcome")
    outcome_label = (
        outcome.strip()
        if isinstance(outcome, str) and outcome.strip()
        else "Outcome unavailable"
    )

    generated_at = prediction.get("generated_at")
    generated_label = "Not available"
    if isinstance(generated_at, str) and generated_at.strip():
        try:
            parsed = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone()
            generated_label = parsed.strftime("%d %b %Y, %H:%M:%S %Z").strip()
        except ValueError:
            generated_label = generated_at

    review = prediction.get("review")
    if not isinstance(review, Mapping):
        review_status = "Pending"
    else:
        action = review.get("action")
        review_status = (
            action
            if isinstance(action, str) and action in {"Accepted", "Overridden", "Dismissed"}
            else "Review unavailable"
        )
    prediction_id = prediction.get("prediction_id")
    short_id = (
        str(prediction_id).strip()[:8]
        if isinstance(prediction_id, str) and str(prediction_id).strip()
        else "unknown"
    )
    return f"{student_label} · {outcome_label} · {generated_label} · {review_status} · #{short_id}"

def prediction_explanation(prediction: Mapping[str, Any]) -> None:
    """Render the saved SHAP factors returned with a prediction."""
    predicted_outcome = prediction.get("predicted_outcome")
    predicted_outcome = (
        predicted_outcome.strip()
        if isinstance(predicted_outcome, str) and predicted_outcome.strip()
        else "predicted outcome"
    )
    st.markdown("### Why This Prediction?")
    st.markdown("#### Model Explanation")
    st.caption(
        "Read these factors as changes to the model estimate. For example, +5 percentage points "
        "would raise a 40% estimate to 45% if all other contributions stayed the same. "
        "The SHAP tree-path explanation starts from the model's average estimate for this outcome."
    )
    st.caption("Neither explanation proves that a feature causes a student to drop out or graduate.")

    factors = prediction.get("explanation_factors")
    if not isinstance(factors, list) or not factors:
        st.info("An explanation is not available for this prediction yet.")
        return

    valid_factors = [
        factor for factor in factors
        if isinstance(factor, Mapping)
        and isinstance(factor.get("feature_name"), str)
        and isinstance(factor.get("contribution"), (int, float))
        and not isinstance(factor.get("contribution"), bool)
        and isfinite(float(factor.get("contribution")))
    ]
    valid_factors.sort(key=lambda factor: -abs(float(factor["contribution"])))
    if not valid_factors:
        st.info("An explanation is not available for this prediction yet.")
        return

    groups = (
        ("Factors Increasing the Predicted Probability", [f for f in valid_factors if f["contribution"] > 0]),
        ("Factors Decreasing the Predicted Probability", [f for f in valid_factors if f["contribution"] < 0]),
        ("No Change in Predicted Probability", [f for f in valid_factors if f["contribution"] == 0]),
    )
    for title, group in groups:
        if not group and title == "No Change in Predicted Probability":
            continue
        group.sort(key=lambda factor: (-abs(float(factor["contribution"])), factor["feature_name"]))
        st.markdown(f"#### {title}")
        if not group:
            st.caption("No features in this group for this prediction.")
            continue

        for factor in group:
            contribution = float(factor["contribution"])
            percentage_points = contribution * 100
            raw_value = factor.get("feature_value")
            if raw_value is None or (isinstance(raw_value, float) and pd.isna(raw_value)):
                feature_value = "Not available"
            elif factor["feature_name"] == "Course":
                feature_value = course_label(raw_value)
            elif factor["feature_name"] in CATEGORIES:
                feature_value = category_label(factor["feature_name"], raw_value)
            elif isinstance(raw_value, float) and raw_value.is_integer():
                feature_value = f"{raw_value:.0f}"
            else:
                feature_value = str(raw_value)

            with st.container(border=True):
                feature_col, contribution_col, direction_col = st.columns([2, 1, 2])
                feature_col.markdown(f"**{factor['feature_name']}**")
                feature_col.caption(f"Feature Value: {feature_value}")
                contribution_col.metric("SHAP Contribution", f"{contribution:+.4f}")
                if contribution > 0:
                    direction_col.success(
                        f"\u2191 Raises the chance of {predicted_outcome} ({percentage_points:+.2f} percentage points)"
                    )
                elif contribution < 0:
                    direction_col.error(
                        f"\u2193 Lowers the chance of {predicted_outcome} ({percentage_points:+.2f} percentage points)"
                    )
                else:
                    direction_col.info("\u2192 No change")

