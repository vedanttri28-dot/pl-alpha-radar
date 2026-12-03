# app.py
# PL Alpha Radar - Institutional Sales Dashboard
#
# What this is for:
#   An institutional sales desk needs to know WHO to call and WHAT to pitch.
#   This app turns 10 months of fund holdings into that answer, by comparing
#   every fund against a benchmark index and tracking what each manager
#   bought and sold month by month.
#
# Run it with:   python -m streamlit run app.py

import os
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------------------
# PAGE SETUP (must be the first Streamlit command)
# ---------------------------------------------------------------------------
st.set_page_config(page_title="PL Alpha Radar", layout="wide")

# ---------------------------------------------------------------------------
# COLOURS
# Blue means overweight, red means underweight, grey means neutral.
# Blue and red are used instead of the usual green and red because roughly
# 1 in 12 men cannot tell green and red apart, and the boss might be one.
# ---------------------------------------------------------------------------
OW = "#338ced"      # overweight / adding
UW = "#eb6263"      # underweight / trimming
NEUTRAL = "#8a8a8a"
SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23"]

CHART_LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    margin=dict(l=10, r=10, t=50, b=10),
    font=dict(size=13),
)


def show_chart(fig, height=None):
    """Draw a Plotly chart full width, working on old and new Streamlit."""
    if height:
        fig.update_layout(height=height)
    fig.update_layout(**CHART_LAYOUT)
    try:
        st.plotly_chart(fig, width="stretch")
    except TypeError:                      # older Streamlit versions
        st.plotly_chart(fig, use_container_width=True)


def show_table(df, **kwargs):
    """Draw a table full width, working on old and new Streamlit."""
    try:
        st.dataframe(df, width="stretch", **kwargs)
    except TypeError:
        st.dataframe(df, use_container_width=True, **kwargs)


# ---------------------------------------------------------------------------
# 1. LOAD AND CLEAN THE DATA
#
# The raw file has four problems that have to be fixed or the numbers are wrong:
#   a) It is 10 monthly exports stacked together, so the header row repeats
#      inside the data and the word "Date" shows up as a date.
#   b) Weight is text like "8.46%", not a number.
#   c) Fund and company names carry stray spaces, which creates fake duplicates.
#   d) A few junk dates exist where only one fund reports. Those are dropped by
#      keeping only the dates on which at least five funds reported.
# ---------------------------------------------------------------------------
@st.cache_data
def load_data(file_name="icici_data.csv"):
    here = os.path.dirname(os.path.abspath(__file__))
    df = pd.read_csv(os.path.join(here, file_name), encoding="utf-8-sig")

    # Dates: parse leniently. Repeat header rows and odd formats become blank.
    df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
    df = df.dropna(subset=["Date", "Company"])

    # Weight: strip the % sign. It is already a percentage, so no x100.
    df["Weight"] = pd.to_numeric(
        df["Weight"].astype(str).str.replace("%", "", regex=False).str.strip(),
        errors="coerce",
    )
    df = df.dropna(subset=["Weight"])

    # Tidy up the text columns and remove duplicate holdings.
    for c in ["Fund", "FM", "Company", "Sector"]:
        df[c] = df[c].astype(str).str.strip()
    df = df.drop_duplicates(["Fund", "Date", "Company"])

    # Keep only proper month-end snapshots.
    per_date = df.groupby("Date")["Fund"].nunique()
    df = df[df["Date"].isin(per_date[per_date >= 5].index)]

    # An index row is one where the manager name equals the fund name,
    # for example Fund "NIFTY 100" with FM "NIFTY 100". Those are the
    # benchmark constituent weights, not a real portfolio.
    df["is_index"] = df["FM"] == df["Fund"]

    return df[["Fund", "FM", "Company", "Sector", "Date", "Weight", "is_index"]]


try:
    data = load_data()
except FileNotFoundError:
    st.error("Could not find 'icici_data.csv'. Keep it in the same folder as app.py.")
    st.stop()

funds_df = data[~data["is_index"]]
index_df = data[data["is_index"]]

ALL_DATES = sorted(funds_df["Date"].unique())
ALL_FUNDS = sorted(funds_df["Fund"].unique())
ALL_MANAGERS = sorted(funds_df["FM"].unique())

# Only offer benchmarks with enough history to be useful.
bench_cover = index_df.groupby("Fund")["Date"].nunique().sort_values(ascending=False)
BENCHMARKS = list(bench_cover[bench_cover >= 4].index)
DEFAULT_BENCH = "NIFTY 100" if "NIFTY 100" in BENCHMARKS else BENCHMARKS[0]


# ---------------------------------------------------------------------------
# 2. CORE CALCULATIONS
# ---------------------------------------------------------------------------
@st.cache_data
def bench_weights(bench_name, date):
    """Benchmark weights for a date. If that exact month is missing from the
    index, fall back to the most recent earlier month so nothing breaks."""
    b = index_df[index_df["Fund"] == bench_name]
    avail = sorted(b["Date"].unique())
    if not avail:
        return pd.DataFrame(columns=["Company", "Sector", "BenchWt"])
    earlier = [d for d in avail if d <= date]
    use = earlier[-1] if earlier else avail[0]
    out = b[b["Date"] == use][["Company", "Sector", "Weight"]]
    return out.rename(columns={"Weight": "BenchWt"})


@st.cache_data
def positions(fund, date, bench_name):
    """One fund on one date, lined up against the benchmark.

    Returns every stock the fund holds AND every stock in the benchmark,
    so a stock the fund has skipped shows up as a real underweight.
    """
    f = funds_df[(funds_df["Fund"] == fund) & (funds_df["Date"] == date)]
    f = f[["Company", "Sector", "Weight"]].rename(columns={"Weight": "FundWt"})
    b = bench_weights(bench_name, date)

    m = f.merge(b, on="Company", how="outer", suffixes=("", "_b"))
    m["Sector"] = m["Sector"].fillna(m["Sector_b"])
    m = m.drop(columns=[c for c in m.columns if c.endswith("_b")])
    m[["FundWt", "BenchWt"]] = m[["FundWt", "BenchWt"]].fillna(0.0)

    # Active weight is the whole point: how far the manager is from the index.
    m["Active"] = m["FundWt"] - m["BenchWt"]
    m["Status"] = np.where(
        m["BenchWt"] == 0, "Off-benchmark",
        np.where(m["Active"] > 0, "Overweight", "Underweight"))
    return m.sort_values("Active", ascending=False).reset_index(drop=True)


@st.cache_data
def active_share_series(fund, bench_name):
    """Active Share per month. Standard formula: half the sum of the absolute
    active weights. 0% means an index clone, 100% means nothing in common."""
    rows = []
    for d in sorted(funds_df.loc[funds_df["Fund"] == fund, "Date"].unique()):
        p = positions(fund, d, bench_name)
        rows.append({"Date": d, "ActiveShare": 0.5 * p["Active"].abs().sum()})
    return pd.DataFrame(rows)


@st.cache_data
def fund_stats(date, bench_name):
    """One row per fund for the selected month: size, concentration, active share."""
    rows = []
    for fund in ALL_FUNDS:
        f = funds_df[(funds_df["Fund"] == fund) & (funds_df["Date"] == date)]
        if f.empty:
            continue
        p = positions(fund, date, bench_name)
        held = f["Weight"]
        rows.append({
            "Fund": fund,
            "Manager": f["FM"].iloc[0],
            "Holdings": int((held > 0).sum()),
            "Top10 %": held.nlargest(10).sum(),
            "Active Share %": 0.5 * p["Active"].abs().sum(),
            "Off-benchmark %": p.loc[p["Status"] == "Off-benchmark", "FundWt"].sum(),
        })
    return pd.DataFrame(rows)


@st.cache_data
def signals(date, bench_name):
    """The call list. Compares the selected month against the previous month
    for every fund, and labels what the manager did."""
    i = ALL_DATES.index(date)
    if i == 0:
        return pd.DataFrame()
    prev = ALL_DATES[i - 1]

    out = []
    for fund in ALL_FUNDS:
        now = funds_df[(funds_df["Fund"] == fund) & (funds_df["Date"] == date)]
        was = funds_df[(funds_df["Fund"] == fund) & (funds_df["Date"] == prev)]
        if now.empty or was.empty:
            continue                      # fund did not report both months

        manager = now["FM"].iloc[0]
        p = positions(fund, date, bench_name).set_index("Company")
        a = now.set_index("Company")["Weight"]
        b = was.set_index("Company")["Weight"]

        both = a.reindex(a.index.union(b.index)).fillna(0)
        bothb = b.reindex(both.index).fillna(0)
        delta = (both - bothb) * 100       # in basis points

        for name in both.index:
            cur, old, d = both[name], bothb[name], delta[name]
            if cur == 0 and old == 0:
                continue
            if old == 0 and cur > 0:
                action = "New buy"
            elif cur == 0 and old > 0:
                action = "Exited"
            elif d > 0:
                action = "Adding"
            elif d < 0:
                action = "Trimming"
            else:
                action = "Unchanged"

            row = p.loc[name] if name in p.index else None
            out.append({
                "Manager": manager, "Fund": fund, "Stock": name,
                "Sector": row["Sector"] if row is not None else "",
                "Action": action,
                "Change (bps)": round(d, 1),
                "Weight %": round(cur, 2),
                "Bench %": round(row["BenchWt"], 2) if row is not None else 0.0,
                "Active (bps)": round(row["Active"] * 100, 1) if row is not None else round(cur * 100, 1),
                "Position": row["Status"] if row is not None else "Off-benchmark",
            })
    return pd.DataFrame(out)


def pitch_line(r):
    """A plain English reason to pick up the phone."""
    a, pos = r["Action"], r["Position"]
    if a == "New buy":
        return "Just initiated. Likely still building, so offer supply and research."
    if a == "Exited":
        return "Fully out. Worth asking what changed, and who took the other side."
    if a == "Adding" and pos == "Underweight":
        return "Buying but still under the index. Room left to keep buying."
    if a == "Adding":
        return "Adding on top of an overweight. High conviction, feed it ideas."
    if a == "Trimming" and pos == "Overweight":
        return "Cutting a position he is still long. Possible seller of size."
    if a == "Trimming":
        return "Cutting an underweight. Going to zero, find the buyer."
    return ""


# ---------------------------------------------------------------------------
# 3. SIDEBAR
# ---------------------------------------------------------------------------
st.sidebar.header("Settings")
bench = st.sidebar.selectbox("Benchmark", BENCHMARKS, index=BENCHMARKS.index(DEFAULT_BENCH))
month = st.sidebar.selectbox(
    "Month", ALL_DATES, index=len(ALL_DATES) - 1,
    format_func=lambda d: pd.Timestamp(d).strftime("%b %Y"))
min_bps = st.sidebar.slider("Ignore moves smaller than (bps)", 0, 100, 15, step=5)
st.sidebar.caption(
    f"Overweight and underweight are measured against {bench}. "
    "Blue is overweight, red is underweight.")

month_label = pd.Timestamp(month).strftime("%b %Y")

# ---------------------------------------------------------------------------
# 4. HEADER
# ---------------------------------------------------------------------------
st.title("PL Alpha Radar")
st.caption(f"Who to call and what to pitch. Positions as at {month_label}, measured against {bench}.")

sig = signals(month, bench)
if not sig.empty:
    sig = sig[sig["Change (bps)"].abs() >= min_bps]
    sig["Why call"] = sig.apply(pitch_line, axis=1)

stats_now = fund_stats(month, bench)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Managers covered", funds_df[funds_df["Date"] == month]["FM"].nunique())
c2.metric("Funds reporting", len(stats_now))
c3.metric("Actionable moves", 0 if sig.empty else len(sig))
if not sig.empty:
    big = sig.loc[sig["Change (bps)"].idxmax()]
    c4.metric("Biggest add", big["Stock"][:18], f"+{big['Change (bps)']:.0f} bps")
else:
    c4.metric("Biggest add", "n/a")

st.divider()

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Call list", "Fund x-ray", "Stock ownership", "Positioning map", "Crowding"])

# ---------------------------------------------------------------------------
# TAB 1: CALL LIST
# ---------------------------------------------------------------------------
with tab1:
    st.subheader(f"What changed in {month_label}")

    if sig.empty:
        st.info("This is the first month in the data, so there is nothing to compare against. Pick a later month.")
    else:
        f1, f2, f3 = st.columns(3)
        pick_mgr = f1.multiselect("Manager", sorted(sig["Manager"].unique()))
        pick_act = f2.multiselect("Action", ["New buy", "Adding", "Trimming", "Exited"],
                                  default=["New buy", "Adding", "Trimming", "Exited"])
        pick_sec = f3.multiselect("Sector", sorted(sig["Sector"].unique()))

        v = sig.copy()
        if pick_mgr:
            v = v[v["Manager"].isin(pick_mgr)]
        if pick_act:
            v = v[v["Action"].isin(pick_act)]
        if pick_sec:
            v = v[v["Sector"].isin(pick_sec)]
        v = v.reindex(v["Change (bps)"].abs().sort_values(ascending=False).index)

        st.caption(f"{len(v)} moves, biggest first. Change is this month versus last month, in basis points of portfolio weight.")
        show_table(
            v[["Manager", "Fund", "Stock", "Sector", "Action", "Change (bps)",
               "Weight %", "Bench %", "Active (bps)", "Position", "Why call"]],
            hide_index=True, height=520)

        st.download_button("Download this list as CSV",
                           v.to_csv(index=False).encode("utf-8"),
                           f"call_list_{month_label.replace(' ','_')}.csv", "text/csv")

# ---------------------------------------------------------------------------
# TAB 2: FUND X-RAY
# ---------------------------------------------------------------------------
with tab2:
    if "fi" not in st.session_state:
        st.session_state.fi = 0
    st.session_state.fi = max(0, min(st.session_state.fi, len(ALL_FUNDS) - 1))

    n1, n2, n3 = st.columns([1, 6, 1])
    if n1.button("Previous", key="fprev"):
        st.session_state.fi = (st.session_state.fi - 1) % len(ALL_FUNDS)
    if n3.button("Next", key="fnext"):
        st.session_state.fi = (st.session_state.fi + 1) % len(ALL_FUNDS)
    fund = n2.selectbox("Fund", ALL_FUNDS, index=st.session_state.fi, key="fsel")
    st.session_state.fi = ALL_FUNDS.index(fund)

    row = stats_now[stats_now["Fund"] == fund]
    if row.empty:
        st.warning(f"{fund} did not report in {month_label}. Pick another month or fund.")
    else:
        r = row.iloc[0]
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Manager", r["Manager"])
        k2.metric("Holdings", r["Holdings"])
        k3.metric("Active Share", f"{r['Active Share %']:.1f}%")
        k4.metric("Top 10 weight", f"{r['Top10 %']:.1f}%")

        p = positions(fund, month, bench)

        st.markdown("**Biggest bets against the index**")
        top = pd.concat([p.nlargest(10, "Active"), p.nsmallest(10, "Active")])
        top = top[top["Active"].abs() > 0.001].sort_values("Active")
        fig = go.Figure(go.Bar(
            x=top["Active"], y=top["Company"], orientation="h",
            marker_color=np.where(top["Active"] > 0, OW, UW),
            hovertemplate="%{y}<br>Active %{x:.2f}%<extra></extra>"))
        fig.update_layout(title=f"Top overweights and underweights vs {bench}",
                          xaxis_title="Active weight (% of portfolio)", yaxis_title="")
        show_chart(fig, height=max(420, 26 * len(top)))
        st.caption("Bars to the right are stocks he owns more of than the index. Bars to the left are stocks he owns less of, or not at all.")

        cA, cB = st.columns(2)
        with cA:
            st.markdown("**Sector tilts**")
            sec = (p.groupby("Sector")[["FundWt", "BenchWt"]].sum()
                     .assign(Active=lambda x: x.FundWt - x.BenchWt)
                     .reset_index())
            sec = sec[sec["Active"].abs() > 0.05].sort_values("Active")
            f2 = go.Figure(go.Bar(
                x=sec["Active"], y=sec["Sector"], orientation="h",
                marker_color=np.where(sec["Active"] > 0, OW, UW),
                hovertemplate="%{y}<br>Active %{x:.2f}%<extra></extra>"))
            f2.update_layout(title="Sector weight vs benchmark",
                             xaxis_title="Active weight (%)", yaxis_title="")
            show_chart(f2, height=max(380, 24 * len(sec)))

        with cB:
            st.markdown("**Active Share over time**")
            a = active_share_series(fund, bench)
            f3 = px.line(a, x="Date", y="ActiveShare", markers=True)
            f3.update_traces(line_color=OW, line_width=2, marker_size=8)
            f3.update_layout(title="How different from the index, month by month",
                             yaxis_title="Active Share (%)", xaxis_title="")
            show_chart(f3, height=380)
            st.caption("Rising means he is drifting further from the index. Falling means he is hugging it more closely.")

# ---------------------------------------------------------------------------
# TAB 3: STOCK OWNERSHIP
# ---------------------------------------------------------------------------
with tab3:
    held_now = sorted(funds_df[funds_df["Date"] == month]["Company"].unique())

    if "si" not in st.session_state:
        st.session_state.si = 0
    st.session_state.si = max(0, min(st.session_state.si, len(held_now) - 1))

    s1, s2, s3 = st.columns([1, 6, 1])
    if s1.button("Previous", key="sprev"):
        st.session_state.si = (st.session_state.si - 1) % len(held_now)
    if s3.button("Next", key="snext"):
        st.session_state.si = (st.session_state.si + 1) % len(held_now)
    stock = s2.selectbox("Stock", held_now, index=st.session_state.si, key="ssel")
    st.session_state.si = held_now.index(stock)

    # Where every fund stands on this stock.
    rows = []
    for fund in ALL_FUNDS:
        p = positions(fund, month, bench)
        hit = p[p["Company"] == stock]
        if hit.empty:
            continue
        h = hit.iloc[0]
        mgr = funds_df.loc[funds_df["Fund"] == fund, "FM"]
        rows.append({"Fund": fund, "Manager": mgr.iloc[0] if len(mgr) else "",
                     "Weight %": h["FundWt"], "Bench %": h["BenchWt"],
                     "Active %": h["Active"], "Position": h["Status"]})
    own = pd.DataFrame(rows)

    if own.empty:
        st.warning("No fund data for this stock in the selected month.")
    else:
        owners = own[own["Weight %"] > 0]
        m1, m2, m3 = st.columns(3)
        m1.metric("Funds holding it", len(owners))
        m2.metric("Average weight", f"{owners['Weight %'].mean():.2f}%" if len(owners) else "0%")
        m3.metric("Benchmark weight", f"{own['Bench %'].max():.2f}%")

        st.markdown(f"**Who is long and who is short of the index on {stock}**")
        o = own.sort_values("Active %")
        f4 = go.Figure(go.Bar(
            x=o["Active %"], y=o["Fund"], orientation="h",
            marker_color=np.where(o["Active %"] > 0, OW, UW),
            customdata=np.stack([o["Weight %"], o["Bench %"]], axis=-1),
            hovertemplate="%{y}<br>Fund %{customdata[0]:.2f}%  Index %{customdata[1]:.2f}%<br>Active %{x:.2f}%<extra></extra>"))
        f4.update_layout(title="Active weight by fund",
                         xaxis_title="Fund weight minus benchmark weight (%)", yaxis_title="")
        show_chart(f4, height=max(400, 24 * len(o)))

        cC, cD = st.columns(2)
        with cC:
            st.markdown("**Weight over time, biggest holders**")
            keep = owners.nlargest(6, "Weight %")["Fund"].tolist()
            hist = funds_df[(funds_df["Company"] == stock) & (funds_df["Fund"].isin(keep))]
            if hist.empty:
                st.info("No history for this stock.")
            else:
                f5 = px.line(hist.sort_values("Date"), x="Date", y="Weight",
                             color="Fund", markers=True,
                             color_discrete_sequence=SERIES)
                f5.update_traces(line_width=2, marker_size=7)
                f5.update_layout(title="Up means buying, down means selling",
                                 yaxis_title="Weight (%)", xaxis_title="",
                                 legend=dict(orientation="h", y=-0.25, title=""))
                show_chart(f5, height=400)
                st.caption("Limited to the six largest holders so the lines stay readable.")

        with cD:
            st.markdown("**Pitch list: in the index but not owned**")
            gap = own[(own["Weight %"] == 0) & (own["Bench %"] > 0)]
            if gap.empty:
                st.info("Every fund here already owns this stock.")
            else:
                g = gap[["Fund", "Manager", "Bench %"]].copy()
                g["Missing (bps)"] = (g["Bench %"] * 100).round(0)
                show_table(g.sort_values("Missing (bps)", ascending=False)
                            .drop(columns="Bench %"), hide_index=True, height=380)
                st.caption("These funds carry the index risk of this stock without owning it. That is a ready made long pitch.")

# ---------------------------------------------------------------------------
# TAB 4: POSITIONING MAP
# ---------------------------------------------------------------------------
with tab4:
    st.subheader("How each manager runs money")
    st.caption("Both axes are calculated from the real holdings. Nothing here is a placeholder.")

    s = stats_now.copy()
    if len(s) < 2:
        st.warning("Not enough funds reported in this month to draw the map.")
    else:
        show_names = st.checkbox("Show fund names on the chart", value=False)
        mx, my = s["Top10 %"].median(), s["Active Share %"].median()

        f6 = go.Figure(go.Scatter(
            x=s["Top10 %"], y=s["Active Share %"],
            mode="markers+text" if show_names else "markers",
            text=s["Fund"], textposition="top center", textfont=dict(size=10),
            marker=dict(size=13, color=OW, line=dict(width=2, color="#191919")),
            customdata=np.stack([s["Fund"], s["Manager"], s["Holdings"]], axis=-1),
            hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<br>"
                          "Active Share %{y:.1f}%<br>Top 10 %{x:.1f}%<br>"
                          "%{customdata[2]} holdings<extra></extra>"))
        f6.add_vline(x=mx, line_dash="dash", line_color=NEUTRAL, line_width=1)
        f6.add_hline(y=my, line_dash="dash", line_color=NEUTRAL, line_width=1)
        for x, y, xa, ya, lab in [
            (0.02, 0.98, "left", "top", "Diversified active"),
            (0.98, 0.98, "right", "top", "Concentrated stock picker"),
            (0.02, 0.02, "left", "bottom", "Broad index hugger"),
            (0.98, 0.02, "right", "bottom", "Concentrated but near index"),
        ]:
            f6.add_annotation(x=x, y=y, xref="paper", yref="paper", text=lab,
                              showarrow=False, xanchor=xa, yanchor=ya,
                              font=dict(size=12, color=NEUTRAL))
        f6.update_layout(title=f"Active Share vs concentration, {month_label}",
                         xaxis_title="Top 10 holdings as % of portfolio (concentration)",
                         yaxis_title=f"Active Share vs {bench} (%)")
        show_chart(f6, height=560)

        st.markdown(
            "**How to read it.** Up the chart means the portfolio looks less like the index, "
            "so that manager has more freedom and is worth pitching genuine ideas to. "
            "Right means the money sits in few names, so a single call can move real size. "
            "Bottom left is close to an index fund, where there is little to sell.")

        show_table(
            s[["Fund", "Manager", "Holdings", "Top10 %", "Active Share %", "Off-benchmark %"]]
            .sort_values("Active Share %", ascending=False).round(1),
            hide_index=True, height=320)

# ---------------------------------------------------------------------------
# TAB 5: CROWDING
# ---------------------------------------------------------------------------
with tab5:
    st.subheader("Where the house is leaning")

    frames = []
    for fund in ALL_FUNDS:
        p = positions(fund, month, bench)
        if p.empty:
            continue
        frames.append(p.assign(Fund=fund))
    if not frames:
        st.warning("No data for this month.")
    else:
        allp = pd.concat(frames)
        agg = (allp.groupby("Company")
                   .agg(Funds_OW=("Active", lambda x: int((x > 0.01).sum())),
                        Funds_UW=("Active", lambda x: int((x < -0.01).sum())),
                        Avg_active=("Active", "mean"),
                        Bench=("BenchWt", "max"))
                   .reset_index())
        agg["Net"] = agg["Funds_OW"] - agg["Funds_UW"]

        cE, cF = st.columns(2)
        with cE:
            st.markdown("**Consensus overweights**")
            t = agg.nlargest(12, "Avg_active").sort_values("Avg_active")
            f7 = go.Figure(go.Bar(x=t["Avg_active"], y=t["Company"], orientation="h",
                                  marker_color=OW,
                                  hovertemplate="%{y}<br>Average active %{x:.2f}%<extra></extra>"))
            f7.update_layout(title="Most crowded longs",
                             xaxis_title="Average active weight across funds (%)", yaxis_title="")
            show_chart(f7, height=440)
            st.caption("Everyone owns these. Crowded, so watch for an unwind.")

        with cF:
            st.markdown("**Consensus underweights**")
            t = agg.nsmallest(12, "Avg_active").sort_values("Avg_active")
            f8 = go.Figure(go.Bar(x=t["Avg_active"], y=t["Company"], orientation="h",
                                  marker_color=UW,
                                  hovertemplate="%{y}<br>Average active %{x:.2f}%<extra></extra>"))
            f8.update_layout(title="Most avoided index names",
                             xaxis_title="Average active weight across funds (%)", yaxis_title="")
            show_chart(f8, height=440)
            st.caption("Big in the index, small in the portfolios. If the view turns, there is a lot of buying to do.")

        st.markdown("**Full picture**")
        show_table(agg.rename(columns={
            "Company": "Stock", "Funds_OW": "Funds overweight",
            "Funds_UW": "Funds underweight", "Avg_active": "Avg active %",
            "Bench": "Bench %", "Net": "Net"}).sort_values("Net", ascending=False).round(2),
            hide_index=True, height=360)

# ---------------------------------------------------------------------------
# DATA HEALTH (so anyone reading can trust the numbers)
# ---------------------------------------------------------------------------
with st.expander("How this was built and what was cleaned"):
    st.markdown(f"""
**Source** `icici_data.csv`, {len(data):,} clean rows across {len(ALL_DATES)} month-end snapshots,
from {pd.Timestamp(ALL_DATES[0]):%b %Y} to {pd.Timestamp(ALL_DATES[-1]):%b %Y}.

**Cleaned out:** the repeated header rows from the 10 stacked monthly exports,
the percent signs in the weight column, stray spaces in fund and company names,
duplicate holdings, and odd dates where only one fund reported.

**Funds and indices are separated** by checking whether the manager name equals the
fund name. That gives {len(ALL_FUNDS)} real portfolios run by {len(ALL_MANAGERS)} managers,
plus {index_df['Fund'].nunique()} index weight sets used as benchmarks.

**Active weight** is fund weight minus benchmark weight, stock by stock.
A stock in the index that the fund does not own counts as a full underweight.
**Active Share** is half the sum of the absolute active weights, the standard formula.

**One thing to know:** every number is taken from a single month-end snapshot.
Weights are never added up across months, which is what made the earlier
sector chart run past 1000%.
""")