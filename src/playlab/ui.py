"""Read-only prepared analytics. No ingestion, dbt execution or simulations on page load."""

import hashlib
import json
import os
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(os.environ.get("PLAYLAB_ROOT", Path(__file__).resolve().parents[2]))
DATA = ROOT / "data/prepared"


@st.cache_data
def load(snapshot):
    hashes = json.loads((DATA / "manifest.json").read_text())
    for key in hashes:
        if not (key.startswith(snapshot + "/") or key == "diagnostic.json"):
            continue
        if hashlib.sha256((DATA / key).read_bytes()).hexdigest() != hashes[key]:
            raise ValueError("Prepared data integrity check failed")
    players = pd.read_parquet(DATA / snapshot / "experiment_player.parquet")
    players["cohort"] = pd.to_datetime(players["cohort"])
    return players, json.loads((DATA / snapshot / "reports.json").read_text())


def pct(v):
    return "Not yet observed" if v is None or pd.isna(v) else f"{v:.1%}"


def effect(v):
    return "Not observed" if v is None else f"{v * 100:+.2f} percentage points"


def query_days(snapshot, countries, platforms, versions, begin, end):
    with duckdb.connect() as c:
        return c.execute(
            """with activity as (
              select day,count(*) filter(where active) dau,sum(sessions) sessions
              from read_parquet(?) where country in (select unnest(?))
              and platform in (select unnest(?)) and game_version in (select unnest(?))
              group by day)
            select cast(d.day as date) as day,coalesce(a.dau,0) dau,v.complete,
              coalesce(a.sessions,0) sessions
            from generate_series(cast(? as date),cast(? as date),interval '1 day') d(day)
            left join activity a on a.day=d.day
            left join read_parquet(?) v on v.day=d.day order by d.day""",
            [
                str(DATA / snapshot / "player_day.parquet"),
                countries,
                platforms,
                versions,
                str(begin),
                str(end),
                str(DATA / snapshot / "coverage.parquet"),
            ],
        ).df()


def overview(ep, snapshot, countries, platforms, versions, cutoff):
    st.header("Game Overview")
    st.caption(
        "Descriptive game health. Date and game-version comparisons do not establish causal effects."
    )
    a, b = st.columns(2)
    activity = a.date_input(
        "Activity dates",
        value=(
            max(date(2026, 1, 1), pd.Timestamp(cutoff).date() - pd.Timedelta(days=13)),
            pd.Timestamp(cutoff).date(),
        ),
        min_value=date(2026, 1, 1),
        max_value=pd.Timestamp(cutoff).date(),
    )
    cohort = b.date_input(
        "Installation cohorts",
        value=(ep.cohort.min().date(), ep.cohort.max().date()),
        min_value=ep.cohort.min().date(),
        max_value=ep.cohort.max().date(),
    )
    if len(activity) != 2 or len(cohort) != 2:
        st.info("Choose both dates for each range.")
        return
    selected = ep[
        ep.country.isin(countries)
        & ep.platform.isin(platforms)
        & ep.game_version.isin(versions)
        & ep.cohort.between(pd.Timestamp(cohort[0]), pd.Timestamp(cohort[1]))
    ]
    if selected.empty:
        st.info(
            "No players match these filters. Choose another country, platform, version or cohort."
        )
        return
    daily = query_days(snapshot, countries, platforms, versions, *activity)
    if len(daily):
        c1, c2, c3 = st.columns(3)
        c1.metric("Average daily active players", f"{daily.dau.mean():,.0f}")
        c2.metric("Players in selected cohorts", f"{len(selected):,}")
        c3.metric("Complete activity dates", f"{int(daily.complete.sum())} / {len(daily)}")
        st.caption(
            f"DAU is averaged across {activity[0]}–{activity[1]}, including inactive dates. Activity dates and installation cohorts are separate populations."
        )
        fig = go.Figure(
            go.Scatter(
                x=daily.day,
                y=daily.dau.where(daily.complete),
                mode="lines",
                line_color="#256F70",
                name="Complete dates",
            )
        )
        pending = daily[~daily.complete]
        if len(pending):
            fig.add_trace(
                go.Scatter(
                    x=pending.day,
                    y=pending.dau,
                    mode="markers",
                    name="Provisional",
                    marker_color="#B57A36",
                )
            )
        fig.update_layout(
            height=280, margin=dict(l=10, r=10, t=15, b=20), yaxis_title="Active players"
        )
        st.plotly_chart(fig, width="stretch")
    rows = []
    for key, label, mask in [
        ("d1", "Day-one retention", selected.ready_d1),
        ("d7", "Day-seven retention", selected.mature & selected.complete),
        ("tutorial", "Tutorial within 24 hours", selected.ready_tutorial),
        ("crash", "Players with a crash, days 0–7", selected.mature & selected.complete),
    ]:
        f = selected[mask]
        n = len(f)
        success = int(f[key].sum())
        rows.append(
            dict(
                Metric=label,
                Rate=pct(success / n if n else None),
                Players=success,
                Denominator=n,
                Waiting=len(selected) - n,
            )
        )
    st.subheader("Cohort outcomes")
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption(
        "Rates use all assigned players in fully observed, complete cohorts. Waiting players are unavailable, never counted as zero returns."
    )
    funnel = selected[selected.ready_tutorial]
    steps = [
        ("Entered game", len(funnel)),
        ("Started tutorial", int(funnel.tutorial_started.sum())),
        ("Completed tutorial", int(funnel.tutorial.sum())),
        ("Completed first level", int(funnel.first_level.sum())),
    ]
    st.subheader("Onboarding funnel · first 24 hours")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Step": label,
                    "Players": n,
                    "Share of eligible entrants": pct(n / len(funnel) if len(funnel) else None),
                }
                for label, n in steps
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Each step follows the preceding step in time. Denominator: assigned entrants with a complete first-24-hour window plus arrival allowance."
    )
    cohort_rows = []
    for d, g in selected.groupby("cohort"):
        mature = g[g.mature & g.complete]
        n = len(mature)
        cohort_rows.append(
            {
                "Installed": str(d.date()),
                "Assigned": len(g),
                "Observed D7 denominator": n,
                "Returned": int(mature.d7.sum()),
                "D7 retention": pct(mature.d7.mean() if n else None),
            }
        )
    st.subheader("Retention by installation date")
    st.dataframe(pd.DataFrame(cohort_rows), hide_index=True, width="stretch", height=280)
    st.caption(
        "Combined retention uses summed returns / summed observed players, not an average of cohort percentages."
    )
    with st.expander("Metric glossary"):
        st.markdown("""**Qualifying activity:** session start, tutorial or level activity, or reward claim. Heartbeats and crash telemetry alone do not count as activity.

**Day-one / day-seven retention:** activity on the UTC calendar day one / seven after installation. Day seven ends at the beginning of day eight, then the 48-hour arrival allowance applies.

**Tutorial completion:** completion within 24 hours of assignment, after tutorial start. A near-midnight entry still has a full 24 hours.

**Crash guardrail:** assigned players with one or more crashes on installation days zero through seven. Each player counts once.

**Playtime:** measured session duration on installation days zero through six. Crashes can provide measured duration. A missing session end/duration is unmeasured, not zero. Inactivity contributes zero only when coverage is complete.

**Populations:** all 60,000 demonstration players belong to exactly one experiment; overview filters are descriptive and never change official experiment recommendations.""")


def interval_chart(result):
    if result["low"] is None:
        st.info("No complete comparison yet.")
        return
    fig = go.Figure(
        go.Scatter(
            x=[result["difference"] * 100],
            y=["Retention change"],
            mode="markers",
            marker=dict(color="#256F70", size=11),
            error_x=dict(
                type="data",
                symmetric=False,
                array=[(result["high"] - result["difference"]) * 100],
                arrayminus=[(result["difference"] - result["low"]) * 100],
            ),
        )
    )
    fig.add_vline(x=0, line_dash="dot", line_color="#748493")
    fig.update_layout(
        height=180,
        margin=dict(l=10, r=10, t=20, b=15),
        xaxis_title="Treatment − control (percentage points)",
        showlegend=False,
    )
    st.plotly_chart(fig, width="stretch")
    st.caption(
        f"95% retention-difference interval: {effect(result['low'])} to {effect(result['high'])}."
    )


def detail(report, ep):
    if st.button("← All experiments"):
        st.query_params.pop("experiment", None)
        st.rerun()
    st.header(report["name"])
    st.caption(
        f"{report['id']} · {report['cutoff']} UTC · {report['analysis_version']} · Synthetic experiment"
    )
    st.subheader("Experiment brief")
    st.write(report["hypothesis"])
    st.write(f"**Control:** {report['control']}  \n**Treatment:** {report['treatment']}")
    st.caption(
        "Eligible population: first-time entrants in this experiment’s distinct cohort, all four countries and both platforms. Randomization unit: player; 50/50 assignment at first server entry, before variant behaviour."
    )
    st.write(
        f"Enrollment: **{report['start']}–{report['end']}** · Planned final analysis: **{report['final']} UTC**"
    )
    st.caption(
        f"Planned enrollment: {report['planned_n']:,}; power calculation requires at least {report['minimum_per_arm']:,} per arm. Observed: {report['assigned']:,} assigned, {report['mature']:,} mature and complete. Control / treatment: {report['control_assigned']:,} / {report['treatment_assigned']:,}."
    )
    st.caption(
        "Primary: day-seven retention. Rollout requires a positive 95% interval, an observed gain of at least 1 percentage point and a one-sided crash upper bound below +0.5 percentage points."
    )
    st.subheader("Decision summary")
    tone = (
        st.error
        if report["recommendation"] in ["Results blocked", "Keep current version"]
        else st.success
        if report["recommendation"] == "Recommend rollout"
        else st.info
    )
    tone("**" + report["recommendation"] + "** — " + report["reason"])
    retention, crash = report["metrics"][0], report["metrics"][3]
    cols = st.columns(3)
    cols[0].metric("Control · D7 retention", pct(retention["control"]))
    cols[1].metric("Treatment · D7 retention", pct(retention["treatment"]))
    cols[2].metric("Absolute change", effect(retention["difference"]))
    relative = retention["relative"]
    st.caption(
        "Relative change: "
        + (
            f"{relative:+.1%}"
            if relative is not None
            else "unavailable when control is zero or unobserved"
        )
        + ". Positive observed gain must reach 1 percentage point; this does not prove the true gain exceeds that threshold."
    )
    st.subheader("Evidence")
    interval_chart(retention)
    st.write("**Crash safety guardrail**")
    st.write(
        f"Control {pct(crash['control'])} · Treatment {pct(crash['treatment'])} · Change {effect(crash['difference'])}"
    )
    st.caption(
        f"One-sided 95% upper bound: {effect(crash['one_high'])}. Required for rollout: strictly below +0.50 percentage points. An uncertain guardrail is not evidence of safety."
    )
    table = []
    for r in report["metrics"]:
        table.append(
            {
                "Metric": r["label"],
                "Control": pct(r["control"])
                if r["unit"] == "proportion"
                else f"{r['control']:.1f} min"
                if r["control"] is not None
                else "Unavailable",
                "Treatment": pct(r["treatment"])
                if r["unit"] == "proportion"
                else f"{r['treatment']:.1f} min"
                if r["treatment"] is not None
                else "Unavailable",
                "Control n": r["control_n"],
                "Treatment n": r["treatment_n"],
            }
        )
    st.dataframe(pd.DataFrame(table), hide_index=True, width="stretch")
    play = report["metrics"][-1]
    st.caption(
        f"Playtime is descriptive among players with fully measured sessions: {play['control_n']:,}/{play['control_assigned']:,} control and {play['treatment_n']:,}/{play['treatment_assigned']:,} treatment. Missing durations are excluded explicitly; primary retention includes all assigned players in complete cohorts."
    )
    with st.expander("Explore country, platform or device · descriptive only"):
        dimension = st.selectbox("Breakdown", ["country", "platform", "device"])
        options = [s["value"] for s in report["segments"] if s["dimension"] == dimension]
        if options:
            value = st.selectbox("Segment", options)
            segment = next(
                s for s in report["segments"] if s["dimension"] == dimension and s["value"] == value
            )
            st.write(
                f"{segment['n']:,} observed players · Official recommendation remains **{report['recommendation']}**."
            )
            if segment["sparse"]:
                st.warning("Fewer than 100 players in at least one group; this segment is sparse.")
            interval_chart(segment["retention"])
            st.caption(
                "Exploratory intervals are unadjusted. A significant estimate in one segment and a non-significant estimate in another does not establish a difference between them."
            )
        else:
            st.info("No mature segments at this snapshot.")
    st.subheader("Data validity and definitions")
    q = report["validity"]
    checks = {
        "Assignment balance": f"SRM p = {report['srm_p']:.4g}"
        if report["srm_p"] is not None
        else "No assignments",
        "Conflicting event IDs": q["conflicting_event_ids"],
        "Duplicate assignments": q["duplicate_assignments"],
        "Events without assignments": q["events_without_assignment"],
        "Players without assignments": q["players_without_assignment"],
        "Invalid assignments": q["invalid_assignments"],
        "Invalid events": q["invalid_events"],
        "Incomplete source dates": ", ".join(q["incomplete_dates"]) or "None due",
        "Maturity": f"{report['mature']:,}/{report['assigned']:,} complete players",
    }
    st.dataframe(
        pd.DataFrame([{"Check": k, "Result": str(v)} for k, v in checks.items()]),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Outcome completeness is checked separately from balanced assignments. Expected-count manifests cannot prove that the game emitted every event."
    )
    with st.expander("Calculations, source lineage and release policy"):
        st.write(
            "Sources → event-ID deduplication / cutoff filtering → dbt player-day → experiment-player → validated statistical results. No generator truth is used in analysis."
        )
        st.write(
            "Newcombe difference intervals combine Wilson score limits. A two-sided 95% interval evaluates retention; a 90% two-sided interval supplies the one-sided 95% crash bound. Fisher’s exact p-value is shown as a secondary detail, not a second decision rule."
        )
        st.json({"primary": retention, "crash": crash, "snapshot": report["snapshot"]})
        st.write(
            "Precedence: blocked → collecting → evidence of harm → rollout if every criterion passes → inconclusive. Closed under-target experiments are inconclusive; supporting outcomes cannot independently establish success."
        )
    st.download_button(
        "Download experiment report",
        json.dumps(report, indent=2, allow_nan=False),
        file_name=report["id"] + "-report.json",
        mime="application/json",
    )


def experiments(ep, reports, diagnostic):
    selected = st.query_params.get("experiment", "")
    records = json.loads((DATA / "diagnostic.json").read_text()) if diagnostic else reports
    if selected in [r["id"] for r in records]:
        detail(next(r for r in records if r["id"] == selected), ep)
        return
    st.header("Experiments")
    st.caption(
        "Official results use the full assigned experiment population. Overview filters do not alter recommendations."
    )
    c1, c2 = st.columns(2)
    names = c1.multiselect("Experiment name", [r["name"] for r in records])
    statuses = c2.multiselect("Recommendation", sorted({r["recommendation"] for r in records}))
    shown = [
        r
        for r in records
        if (not names or r["name"] in names) and (not statuses or r["recommendation"] in statuses)
    ]
    if not shown:
        st.info("No experiments match these filters.")
        return
    rows = [
        {
            "ID": r["id"],
            "Experiment": r["name"],
            "Enrollment": r["start"] + " → " + r["end"],
            "Assigned": r["assigned"],
            "Mature": r["mature"],
            "Primary metric": "Day-seven retention",
            "Analysis status": "Blocked"
            if r["blocked"]
            else "Final"
            if r["finalized"]
            else "Provisional",
            "Recommendation": r["recommendation"],
        }
        for r in shown
    ]
    event = st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch",
        on_select="rerun",
        selection_mode="single-row",
        key="experiment-grid",
    )
    if event.selection.rows:
        st.query_params["experiment"] = shown[event.selection.rows[0]]["id"]
        st.rerun()
    choice = st.selectbox(
        "Open experiment", options=["Choose an experiment…"] + [r["name"] for r in shown]
    )
    if choice != "Choose an experiment…":
        st.query_params["experiment"] = next(r["id"] for r in shown if r["name"] == choice)
        st.rerun()


def main():
    st.set_page_config(
        page_title="PlayLab · Game Analytics & Experimentation", page_icon="◈", layout="wide"
    )
    st.markdown(
        """<style>.block-container{max-width:1280px;padding-top:3rem}h1{letter-spacing:-.04em} [data-testid="stMetricValue"]{font-size:1.55rem} @media(max-width:640px){.block-container{padding:3rem .8rem 2rem}h1{font-size:1.8rem!important}}</style>""",
        unsafe_allow_html=True,
    )
    st.markdown("**PLAYLAB / GAME ANALYTICS & EXPERIMENTATION**")
    st.title("Better play. Clearer evidence.")
    st.write(
        "Aster Trail is a fictional casual puzzle game: learn the route, clear short levels and return for daily rewards. PlayLab helps a game team decide whether a change is ready for release."
    )
    with st.sidebar:
        st.header("PlayLab")
        snapshot = st.selectbox(
            "Data snapshot",
            ["final", "provisional"],
            format_func=lambda x: (
                "31 March 2026 · final snapshot"
                if x == "final"
                else "18 March 2026 · historical replay"
            ),
        )
        ep, reports = load(snapshot)
        st.caption("Synthetic simulation · 1 January–31 March 2026 · UTC")
        st.caption(
            "Data cutoff: " + reports[0]["cutoff"] + " UTC · Late-arrival allowance: 48 hours"
        )
        countries = st.multiselect(
            "Country", sorted(ep.country.unique()), default=sorted(ep.country.unique())
        )
        platforms = st.multiselect(
            "Platform", sorted(ep.platform.unique()), default=sorted(ep.platform.unique())
        )
        versions = st.multiselect(
            "Game version",
            sorted(ep.game_version.unique()),
            default=sorted(ep.game_version.unique()),
        )
        diagnostic = st.checkbox(
            "Show incomplete-batch diagnostic",
            help="A separate final-snapshot failure scenario. It does not change the default clean dataset.",
        )
        st.caption(
            "Recommendations support a human release decision. No game feature is deployed by this app."
        )
    overview_tab, experiment_tab = st.tabs(["Game Overview", "Experiments"])
    with overview_tab:
        overview(ep, snapshot, countries, platforms, versions, reports[0]["cutoff"])
    with experiment_tab:
        if diagnostic:
            st.warning(
                "Diagnostic snapshot · final cutoff · one missing batch. Affected decisions must be blocked."
            )
        experiments(ep, reports, diagnostic)
