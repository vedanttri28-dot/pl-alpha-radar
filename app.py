# =============================================================================
#  PL ALPHA RADAR
#  Institutional Sales Dashboard  |  Prabhudas Lilladher
#
#  Answers three questions for a sales desk, in this order:
#     1. WHO do I call today?
#     2. WHY this manager?
#     3. WHAT do I pitch him?
#
#  Everything on screen is derived from icici_data.csv plus the market data
#  listed on the Method & Sources tab. Units are printed on every number.
#
#  Run:  python -m streamlit run app.py
# =============================================================================

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import engine as E

st.set_page_config(page_title="PL Alpha Radar",
                   page_icon="◼",
                   layout="wide",
                   initial_sidebar_state="expanded")

# ── PALETTE ──────────────────────────────────────────────────────────────────
BG        = "#000000"
SURFACE   = "#0e0e0e"
SURFACE_2 = "#161616"
LINE      = "#262626"
GOLD      = "#c9a227"
GOLD_DIM  = "#8a6f1b"
TEXT      = "#ededed"
MUTED     = "#8a8a8a"
OW        = "#4a9eff"   # overweight / added / hit
UW        = "#ff5c5c"   # underweight / trimmed / miss
POS       = "#35c46b"
SERIES    = ["#4a9eff", "#c9a227", "#35c46b", "#ff8a3d", "#b47cff", "#2ad4c4"]

st.markdown(f"""
<style>
  .stApp, .main {{ background:{BG}; color:{TEXT}; }}
  section[data-testid="stSidebar"] {{ background:{SURFACE}; border-right:1px solid {LINE}; }}
  #MainMenu, footer, header {{ visibility:hidden; }}
  .block-container {{ padding-top:.6rem; padding-bottom:3rem; max-width:1500px; }}

  .masthead {{ display:flex; justify-content:space-between; align-items:flex-end;
      border-bottom:2px solid {GOLD}; padding:4px 2px 10px 2px; margin-bottom:4px; }}
  .masthead .t1 {{ font-size:1.45rem; font-weight:800; letter-spacing:.5px; color:{TEXT}; line-height:1.1; }}
  .masthead .t2 {{ font-size:.68rem; letter-spacing:2.5px; color:{MUTED}; text-transform:uppercase; }}
  .masthead .logo {{ font-size:1.05rem; font-weight:800; letter-spacing:3px; color:{GOLD}; }}
  .masthead .logo small {{ display:block; font-size:.6rem; letter-spacing:1.6px;
      color:{MUTED}; font-weight:500; text-align:right; margin-top:2px; }}

  .tape {{ display:flex; gap:0; flex-wrap:wrap; border:1px solid {LINE};
      border-radius:6px; overflow:hidden; margin:10px 0 18px 0; background:{SURFACE}; }}
  .tape .cell {{ flex:1 1 150px; padding:10px 14px; border-right:1px solid {LINE}; }}
  .tape .cell:last-child {{ border-right:none; }}
  .tape .k {{ font-size:.62rem; letter-spacing:1.4px; color:{MUTED}; text-transform:uppercase; }}
  .tape .v {{ font-size:1.18rem; font-weight:700; margin-top:3px; }}
  .tape .u {{ font-size:.66rem; color:{MUTED}; margin-top:1px; }}

  .callcard {{ background:{SURFACE}; border:1px solid {LINE}; border-top:3px solid {GOLD};
      border-radius:6px; padding:14px 16px; height:100%; }}
  .callcard .rank {{ font-size:.6rem; letter-spacing:2px; color:{GOLD}; text-transform:uppercase; }}
  .callcard .nm {{ font-size:1rem; font-weight:700; margin:3px 0 2px 0; line-height:1.25; }}
  .callcard .fm {{ font-size:.72rem; color:{MUTED}; margin-bottom:9px; }}
  .callcard .row {{ display:flex; justify-content:space-between; font-size:.74rem;
      padding:3px 0; border-bottom:1px dotted {LINE}; }}
  .callcard .row span:last-child {{ font-weight:700; }}
  .callcard .why {{ font-size:.75rem; color:{TEXT}; margin-top:9px; line-height:1.45; }}
  .callcard .why b {{ color:{GOLD}; }}

  .sect {{ font-size:.66rem; letter-spacing:2.2px; color:{GOLD}; text-transform:uppercase;
      font-weight:700; border-bottom:1px solid {LINE}; padding-bottom:5px; margin:22px 0 4px 0; }}
  .lede {{ font-size:.78rem; color:{MUTED}; margin:6px 0 12px 0; line-height:1.5; }}

  .pill {{ display:inline-block; padding:2px 9px; border-radius:3px; font-size:.68rem;
      font-weight:600; margin:2px 3px 2px 0; }}
  .p-ow {{ background:#10263d; color:{OW}; border:1px solid #1d3f61; }}
  .p-uw {{ background:#3a1515; color:{UW}; border:1px solid #5e2121; }}
  .p-n  {{ background:{SURFACE_2}; color:{MUTED}; border:1px solid {LINE}; }}
  .p-g  {{ background:#2b2208; color:{GOLD}; border:1px solid #4a3a0c; }}

  .note {{ background:{SURFACE}; border-left:3px solid {GOLD}; padding:10px 14px;
      font-size:.76rem; color:{TEXT}; line-height:1.55; border-radius:0 4px 4px 0; margin:10px 0; }}
  .quad {{ text-align:center; font-size:.68rem; color:{MUTED}; padding:7px 4px;
      background:{SURFACE}; border:1px solid {LINE}; border-radius:4px; line-height:1.4; }}

  .stTabs [data-baseweb="tab-list"] {{ gap:2px; border-bottom:1px solid {LINE}; }}
  .stTabs [data-baseweb="tab"] {{ color:{MUTED}; font-size:.8rem; padding:8px 13px; }}
  .stTabs [aria-selected="true"] {{ color:{GOLD} !important; }}
  div[data-testid="stDataFrame"] {{ border:1px solid {LINE}; border-radius:4px; }}
  .stSelectbox label, .stMultiSelect label, .stRadio label, .stCheckbox label,
  .stTextInput label, .stSlider label {{ color:{MUTED} !important; font-size:.74rem !important; }}
  div[data-testid="stExpander"] {{ border:1px solid {LINE}; border-radius:4px; background:{SURFACE}; }}
</style>
""", unsafe_allow_html=True)


# ── CACHED PIPELINE ──────────────────────────────────────────────────────────
@st.cache_data(show_spinner="Reading holdings…")
def _load():
    return E.load_holdings()


@st.cache_data(show_spinner="Looking through ETF holdings…")
def _lookthrough(_df, _mapping):
    return E.look_through(_df, _mapping)


@st.cache_data(show_spinner=False)
def _etf_summary(_df, _mapping):
    """How much of each fund sits in ETFs, and what that really buys.

    Returns (per-fund ETF weight %, implied exposure to each underlying name).
    """
    funds = _df[~_df["is_index"]]
    latest = funds["Date"].max()
    cur = funds[funds["Date"] == latest]
    etf = cur[cur["Company"].isin(_mapping)]
    per_fund = etf.groupby("Fund")["Weight"].sum()
    return per_fund, etf


@st.cache_data(show_spinner="Recovering returns from index weights…")
def _market(_df):
    ir = E.index_returns(_df)
    sr = E.stock_returns(_df, ir)
    caps = E.cap_classification(_df)
    return ir, sr, caps


@st.cache_data(show_spinner="Scoring every active bet…")
def _analytics(_df, _sr, bench):
    caps = E.cap_classification(_df)
    fund_rets = E.fund_period_returns(_df, _sr, bench)
    risk = E.risk_metrics(fund_rets)
    score = E.call_scorecard(_df, _sr, bench, caps)
    trades = E.trade_outcomes(_df, _sr, caps)
    sec = E.sector_returns(_df, _sr, bench)
    brinson = E.brinson_attribution(sec)
    hits = E.hit_rates(score)
    sigs = E.signals(_df, bench, caps)
    return fund_rets, risk, score, trades, sec, brinson, hits, sigs


df_raw = _load()
ETF_MAP, ETF_UNMAPPED = E.etf_mapping(df_raw)
ETF_WT, ETF_ROWS = _etf_summary(df_raw, ETF_MAP)

# Stock returns are derived from the untouched file. That is price
# information and must not change with how we choose to view the holdings.
idx_rets, stk_rets, CAPS = _market(df_raw)

df = df_raw
FUND_DATES = sorted(df[~df["is_index"]]["Date"].unique())
LATEST = FUND_DATES[-1]
FIRST = FUND_DATES[0]
ALL_FUNDS = sorted(df[~df["is_index"] & (df["Date"] == LATEST)]["Fund"].unique())
BENCH_ALL = sorted(df[df["is_index"]]["Fund"].unique())


# ── NAV / AUM REFERENCE ──────────────────────────────────────────────────────
# PolicyBazaar and Morningstar India, as at Nov 2026. Trailing returns there
# are measured to late Nov 2026 and therefore include the +13.4% November
# rally that sits outside this holdings window. Replace with a proper NAV
# history when the Excel is extended.
NAV_TABLE = {
    "Maximiser Fund":               {"nav": 293.56, "aum": 4094,  "r1y": 10.16, "r3y": 13.75},
    "Maximiser Fund II":            {"nav": 198.09, "aum": 916,   "r1y": 10.97, "r3y": 11.00},
    "Maximiser Fund V":             {"nav": 55.56,  "aum": 50571, "r1y": 11.04, "r3y": 16.00},
    "Bluechip Fund":                {"nav": 46.58,  "aum": 3885,  "r1y": 8.83,  "r3y": 7.23},
    "Mid Cap Fund":                 {"nav": None,   "aum": None,  "r1y": 22.30, "r3y": 17.37},
    "Flexi Growth Fund":            {"nav": None,   "aum": None,  "r1y": None,  "r3y": None},
    "Flexi Growth Fund II":         {"nav": 65.71,  "aum": None,  "r1y": 11.79, "r3y": None},
    "Flexi Growth Fund IV":         {"nav": 54.97,  "aum": None,  "r1y": None,  "r3y": None},
    "Focus 50 Fund":                {"nav": None,   "aum": None,  "r1y": None,  "r3y": None},
    "India Growth Fund":            {"nav": 22.08,  "aum": None,  "r1y": None,  "r3y": None},
    "Life Growth Fund":             {"nav": None,   "aum": None,  "r1y": None,  "r3y": None},
    "Maximise India Fund":          {"nav": None,   "aum": None,  "r1y": None,  "r3y": None},
    "Multi Cap Growth Fund":        {"nav": None,   "aum": None,  "r1y": 9.18,  "r3y": None},
    "Opportunities Fund":           {"nav": 61.00,  "aum": None,  "r1y": None,  "r3y": None},
    "Pension Flexi Growth Fund":    {"nav": 59.56,  "aum": None,  "r1y": 10.71, "r3y": None},
    "Pension Flexi Growth Fund II": {"nav": 76.48,  "aum": 446,   "r1y": 11.79, "r3y": 11.10},
    "Pension Maximiser Fund":       {"nav": 312.24, "aum": 444,   "r1y": None,  "r3y": None},
    "Pension Maximiser Fund II":    {"nav": 207.92, "aum": 692,   "r1y": 11.29, "r3y": 12.04},
    "Pension Multi Cap Growth Fund":{"nav": None,   "aum": None,  "r1y": None,  "r3y": None},
    "Pension RICH Fund":            {"nav": None,   "aum": None,  "r1y": None,  "r3y": None},
    "RICH Fund II":                 {"nav": None,   "aum": None,  "r1y": None,  "r3y": None},
    "Sustainable Equity Fund":      {"nav": None,   "aum": None,  "r1y": None,  "r3y": None},
    "Value Enhancer Fund":          {"nav": None,   "aum": None,  "r1y": None,  "r3y": None},
    "Dynamic P/E Fund":             {"nav": None,   "aum": None,  "r1y": None,  "r3y": None},
}
E.NAV_TABLE = {k: {"aum_cr": v["aum"]} for k, v in NAV_TABLE.items()}


def nav_of(f):   return NAV_TABLE.get(f, {}).get("nav")
def aum_of(f):   return NAV_TABLE.get(f, {}).get("aum")
def r1y_of(f):   return NAV_TABLE.get(f, {}).get("r1y")
def r3y_of(f):   return NAV_TABLE.get(f, {}).get("r3y")

def fmt(v, unit="", dp=2, sign=False):
    """Format a number with its unit, or an em dash when missing."""
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "—"
    s = f"{v:+,.{dp}f}" if sign else f"{v:,.{dp}f}"
    return f"{s}{unit}"


# ── SIDEBAR ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(f'<div style="font-size:1rem;font-weight:800;letter-spacing:3px;'
                f'color:{GOLD};padding-bottom:2px;">PL CAPITAL</div>'
                f'<div style="font-size:.6rem;letter-spacing:1.5px;color:{MUTED};'
                f'margin-bottom:16px;">ALPHA RADAR</div>', unsafe_allow_html=True)

    st.markdown('<div class="sect" style="margin-top:0;">Benchmark</div>',
                unsafe_allow_html=True)
    broad = [b for b in BENCH_ALL if any(k in b.upper() for k in
             ("NIFTY 50", "NIFTY 100", "NIFTY 200", "NIFTY 500", "BSE 100",
              "BSE 200", "BSE 500", "SENSEX", "LARGEMIDCAP", "NEXT 50"))]
    sector_b = [b for b in BENCH_ALL if b not in broad]
    scope = st.radio("Benchmark family", ["Broad market", "Sector / thematic"],
                     horizontal=False, label_visibility="collapsed")
    options = broad if scope == "Broad market" else sector_b
    default = "NIFTY 100" if "NIFTY 100" in options else options[0]
    BENCH = st.selectbox("Compare against", options,
                         index=options.index(default))
    st.caption(f"Active weight, alpha and hit rate are all measured against "
               f"**{BENCH}**. Sector indices carry fewer snapshots, so curves "
               f"get shorter when you pick one.")

    if ETF_MAP:
        st.markdown('<div class="sect">ETF treatment</div>',
                    unsafe_allow_html=True)
        LOOK = st.toggle("Look through ETFs to their holdings",
                         value=True, key="lookthrough")
        st.caption(
            f"These funds run **{ETF_WT.mean():.1f}%** of the book in "
            f"{len(ETF_MAP)} banking and technology ETFs. Counted as single "
            f"line items they look like huge off-benchmark bets on securities "
            f"the index has never heard of, and no return can be derived for "
            f"them. Looking through replaces each ETF with the index it "
            f"tracks, at its constituent weights. On by default — it is the "
            f"economically correct view.")
    else:
        LOOK = False

    st.markdown('<div class="sect">Fund</div>', unsafe_allow_html=True)
    FUND = st.selectbox("Deep-dive fund", ALL_FUNDS,
                        index=ALL_FUNDS.index("Maximiser Fund V")
                        if "Maximiser Fund V" in ALL_FUNDS else 0)

    st.markdown('<div class="sect">Snapshot</div>', unsafe_allow_html=True)
    dlabels = {pd.Timestamp(d).strftime("%b %Y"): d for d in FUND_DATES}
    DATE = dlabels[st.selectbox("As-at month", list(dlabels),
                                index=len(dlabels) - 1)]

    st.markdown(f'<div style="margin-top:22px;padding-top:12px;border-top:1px solid {LINE};'
                f'font-size:.64rem;color:{MUTED};line-height:1.6;">'
                f'{len(ALL_FUNDS)} funds &middot; {len(FUND_DATES)} snapshots<br>'
                f'{pd.Timestamp(FIRST).strftime("%b %Y")} – '
                f'{pd.Timestamp(LATEST).strftime("%b %Y")}<br>'
                f'{len(BENCH_ALL)} benchmark indices<br>'
                f'<span style="color:{GOLD_DIM};">Returns derived from index '
                f'weights — see Method tab</span></div>', unsafe_allow_html=True)

if LOOK and ETF_MAP:
    df = _lookthrough(df_raw, ETF_MAP)

FUND_RETS, RISK, SCORE, TRADES, SECR, BRINSON, HITS, SIGS = _analytics(df, stk_rets, BENCH)


# ── CHART DEFAULTS ───────────────────────────────────────────────────────────
def style_fig(fig, height=400, legend=True):
    fig.update_layout(
        height=height, template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT, size=12),
        margin=dict(l=8, r=8, t=34, b=8),
        xaxis=dict(gridcolor=LINE, zerolinecolor="#333", linecolor=LINE),
        yaxis=dict(gridcolor=LINE, zerolinecolor="#333", linecolor=LINE),
        showlegend=legend,
        legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor=LINE, borderwidth=1,
                    font=dict(size=10)),
        hoverlabel=dict(bgcolor=SURFACE_2, bordercolor=GOLD,
                        font=dict(color=TEXT, size=11)),
    )
    return fig


def chart(fig, height=400, legend=True):
    st.plotly_chart(style_fig(fig, height, legend), use_container_width=True)


def table(d, height=None, **kw):
    kw.setdefault("use_container_width", True)
    kw.setdefault("hide_index", True)
    if height:
        kw["height"] = height
    st.dataframe(d, **kw)


# ── MARKET CONTEXT ───────────────────────────────────────────────────────────
def window_index_return(bench):
    """Compound the benchmark's derived period returns over the whole window."""
    ps = idx_rets.get(bench, {})
    if not ps:
        return np.nan
    v = 1.0
    for _, r in sorted(ps.items()):
        v *= (1 + r / 100.0)
    return (v - 1) * 100


BENCH_WINDOW_RET = window_index_return(BENCH)
N50_WINDOW_RET = window_index_return("NIFTY 50")


# ── MASTHEAD ─────────────────────────────────────────────────────────────────
st.markdown(f"""
<div class="masthead">
  <div>
    <div class="t2">Institutional Equity Sales &middot; Fund Positioning</div>
    <div class="t1">Alpha Radar</div>
  </div>
  <div class="logo">PL CAPITAL<small>Prabhudas Lilladher</small></div>
</div>
""", unsafe_allow_html=True)


TABS = st.tabs([
    "  Command Centre  ",
    "  Call List  ",
    "  Manager Profile  ",
    "  vs Index  ",
    "  Sectors & Stocks  ",
    "  Hits & Misses  ",
    "  Size & Style  ",
    "  Positions  ",
    "  Risk Metrics  ",
    "  Method & Sources  ",
])


# ═════════════════════════════════════════════════════════════════════════════
#  1 — COMMAND CENTRE
# ═════════════════════════════════════════════════════════════════════════════
with TABS[0]:
    tgt = E.target_score(df, SCORE, SIGS, E.NAV_TABLE, CAPS)
    board = RISK.merge(HITS, on="Fund", how="outer").merge(
        tgt[["Fund", "target_score", "turnover_bps", "turnover_per_month",
             "new_positions", "exits", "off_bench_bets", "holdings",
             "months_gap", "retention_pct", "suspect", "flag"]],
        on="Fund", how="outer")
    board["nav"] = board["Fund"].map(nav_of)
    board["aum"] = board["Fund"].map(aum_of)
    board["r1y"] = board["Fund"].map(r1y_of)
    board["active_ann"] = board["ann_return"] - board["bench_ann_return"]
    board["as_pct"] = [E.active_share(df, f, LATEST, BENCH) for f in board["Fund"]]

    # ── market tape ──────────────────────────────────────────────────────────
    best = board.nlargest(1, "active_ann").iloc[0] if board["active_ann"].notna().any() else None
    worst = board.nsmallest(1, "active_ann").iloc[0] if board["active_ann"].notna().any() else None
    tot_aum = board["aum"].sum(skipna=True)
    mv = board["active_ann"].mean()

    st.markdown(f"""
    <div class="tape">
      <div class="cell"><div class="k">{BENCH}</div>
        <div class="v" style="color:{UW if BENCH_WINDOW_RET<0 else POS};">
          {fmt(BENCH_WINDOW_RET,'%',1,True)}</div>
        <div class="u">over window &middot; {pd.Timestamp(FIRST).strftime('%b %y')}–{pd.Timestamp(LATEST).strftime('%b %y')}</div></div>
      <div class="cell"><div class="k">Nifty 50</div>
        <div class="v" style="color:{UW if N50_WINDOW_RET<0 else POS};">{fmt(N50_WINDOW_RET,'%',1,True)}</div>
        <div class="u">same window</div></div>
      <div class="cell"><div class="k">Funds tracked</div>
        <div class="v">{len(ALL_FUNDS)}</div>
        <div class="u">{len(FUND_DATES)} monthly snapshots</div></div>
      <div class="cell"><div class="k">AUM covered</div>
        <div class="v">{fmt(tot_aum,'',0)}</div>
        <div class="u">₹ crore &middot; {int(board['aum'].notna().sum())} of {len(ALL_FUNDS)} funds priced</div></div>
      <div class="cell"><div class="k">Best alpha</div>
        <div class="v" style="color:{POS};">{fmt(best['active_ann'],'%',1,True) if best is not None else '—'}</div>
        <div class="u">{best['Fund'][:26] if best is not None else '—'} &middot; p.a. vs index</div></div>
      <div class="cell"><div class="k">Worst alpha</div>
        <div class="v" style="color:{UW};">{fmt(worst['active_ann'],'%',1,True) if worst is not None else '—'}</div>
        <div class="u">{worst['Fund'][:26] if worst is not None else '—'} &middot; p.a. vs index</div></div>
      <div class="cell"><div class="k">Peer average</div>
        <div class="v" style="color:{UW if mv<0 else POS};">{fmt(mv,'%',2,True)}</div>
        <div class="u">alpha p.a. &middot; whole complex</div></div>
    </div>
    """, unsafe_allow_html=True)

    # ── what the ETF book is really doing ────────────────────────────────────
    if ETF_MAP:
        direct = df_raw[(~df_raw["is_index"]) & (df_raw["Date"] == LATEST)]
        holds_direct = (direct["Company"] == "ICICI Bank Ltd.").sum()
        bw_now = E.bench_weights(df, BENCH, LATEST)
        ici_bench = float(bw_now.get("ICICI Bank Ltd.", 0.0))
        if LOOK:
            lt_now = df[(~df["is_index"]) & (df["Date"] == LATEST)]
            ici_held = lt_now[lt_now["Company"] == "ICICI Bank Ltd."]
            ici_avg = ici_held["Weight"].mean() if len(ici_held) else 0.0
            ici_line = (f"With look-through on, their real ICICI Bank position "
                        f"averages <b>{ici_avg:.2f}%</b> against an index weight "
                        f"of {ici_bench:.2f}% — genuinely underweight by about "
                        f"<b>{ici_avg - ici_bench:+.1f} points</b>, not by the "
                        f"full index weight.")
        else:
            ici_line = (f"Look-through is <b>off</b>, so ICICI Bank shows as a "
                        f"{-ici_bench:+.1f} point underweight in every fund. "
                        f"That is an artefact — turn the toggle on in the "
                        f"sidebar to see the real number.")

        st.markdown(f"""<div class="note" style="border-left-color:{UW};">
        <b>Read this before anything else on the page.</b> These funds hold
        <b>{ETF_WT.mean():.1f}%</b> of the book on average — up to
        <b>{ETF_WT.max():.1f}%</b> — in {len(ETF_MAP)} banking and technology
        ETFs, not in shares. Counted naively every one of those is a large
        off-benchmark overweight in a security no index contains, which
        overstates active share by roughly 5–6 points and leaves a tenth of
        the portfolio with no return attached to it.<br><br>
        It also explains the ICICI Bank puzzle: only <b>{holds_direct}</b> of
        the {len(ALL_FUNDS)} funds holds ICICI Bank as a share — these are
        ICICI Prudential Life's own funds, so direct exposure is restricted.
        They take it through the bank ETFs instead. {ici_line}
        </div>""", unsafe_allow_html=True)

    # ── the call ─────────────────────────────────────────────────────────────
    st.markdown('<div class="sect" style="margin-top:4px;">Call these three first</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">Ranked on how much they are actually trading, '
                'how far they sit from the index, and how many off-benchmark names '
                'they run — a manager who is moving the book needs ideas. '
                'Score is 0–100 relative to this peer group.</div>',
                unsafe_allow_html=True)

    # Several "funds" here are one book in different unit-linked wrappers.
    # Show one card per family, or the desk makes three calls about the same
    # portfolio. The siblings are named on the card.
    FAMS = E.fund_families(df)
    fam_of = {f: i for i, fam in enumerate(FAMS) for f in fam}
    ranked = board.sort_values("target_score", ascending=False)
    top3, seen_fams = [], set()
    for _, r in ranked.iterrows():
        key = fam_of.get(r["Fund"])
        if key is not None and key in seen_fams:
            continue
        if key is not None:
            seen_fams.add(key)
        top3.append(r)
        if len(top3) == 3:
            break
    top3 = pd.DataFrame(top3)
    cols = st.columns(3)
    for i, (col, (_, r)) in enumerate(zip(cols, top3.iterrows())):
        fmname = df[(~df["is_index"]) & (df["Fund"] == r["Fund"])]["FM"]
        fmname = fmname.iloc[0] if len(fmname) else "—"
        hr = r.get("weighted_hit_rate")
        per_mo = r.get("turnover_per_month")
        mg = int(r.get("months_gap") or 1)
        reasons = []
        if pd.notna(per_mo) and per_mo > 0:
            reasons.append(f"moved <b>{per_mo:,.0f} bps</b> of weight per month")
        if r.get("new_positions", 0) or r.get("exits", 0):
            reasons.append(f"<b>{int(r.get('new_positions',0))} new</b> / "
                           f"<b>{int(r.get('exits',0))} exited</b>"
                           + (f" over {mg} months" if mg > 1 else ""))
        if pd.notna(r.get("off_bench_bets")):
            reasons.append(f"<b>{int(r['off_bench_bets'])}</b> off-benchmark bets")
        if pd.notna(hr):
            reasons.append(f"hit rate <b>{hr:.0f}%</b> on weighted bets")
        sibs = [x for x in FAMS[fam_of[r["Fund"]]]
                if x != r["Fund"]] if r["Fund"] in fam_of else []
        if sibs:
            reasons.append("same book as <b>" + ", ".join(sibs) + "</b> — "
                           "one call covers all of them")
        warn = ""
        if r.get("suspect"):
            warn = (f'<div style="font-size:.7rem;color:{UW};margin-top:7px;'
                    f'border-top:1px dotted {LINE};padding-top:6px;">'
                    f'⚠ Check the data before calling — {r.get("flag","")}. '
                    f'Treat the turnover above as unreliable.</div>')
        with col:
            st.markdown(f"""
            <div class="callcard">
              <div class="rank">Target #{i+1} &middot; score {r['target_score']:.0f}/100</div>
              <div class="nm">{r['Fund']}</div>
              <div class="fm">{fmname}</div>
              <div class="row"><span>NAV</span><span>{fmt(r['nav'],'',2) if pd.notna(r['nav']) else '—'} <small style="color:{MUTED}">₹/unit</small></span></div>
              <div class="row"><span>AUM</span><span>{fmt(r['aum'],'',0) if pd.notna(r['aum']) else '—'} <small style="color:{MUTED}">₹ cr</small></span></div>
              <div class="row"><span>Alpha vs index</span><span style="color:{POS if (pd.notna(r['active_ann']) and r['active_ann']>0) else UW};">{fmt(r['active_ann'],'%',2,True)} <small style="color:{MUTED}">p.a.</small></span></div>
              <div class="row"><span>Active share</span><span>{fmt(r['as_pct'],'%',1)}</span></div>
              <div class="why">{' &middot; '.join(reasons)}</div>{warn}
            </div>""", unsafe_allow_html=True)

    # ── master performance chart ─────────────────────────────────────────────
    st.markdown('<div class="sect">Every fund against the index</div>',
                unsafe_allow_html=True)
    st.markdown(f'<div class="lede">Growth of ₹100 invested at '
                f'{pd.Timestamp(FIRST).strftime("%d %b %Y")}, rebased so all lines '
                f'start together. The thick gold line is {BENCH}. Pick funds to '
                f'highlight; everything else stays faint for context.</div>',
                unsafe_allow_html=True)

    c1, c2 = st.columns([3, 1])
    with c2:
        hi_default = list(top3["Fund"])[:3]
        highlight = st.multiselect("Highlight", ALL_FUNDS, default=hi_default,
                                   key="cc_hi")
        show_all = st.checkbox("Show peer cloud", value=True, key="cc_all")
    with c1:
        gc = E.growth_curves(FUND_RETS)
        fig = go.Figure()
        if show_all:
            for s, g in gc[gc["kind"] == "Fund"].groupby("Series"):
                if s in highlight:
                    continue
                g = g.sort_values("Date")
                fig.add_trace(go.Scatter(
                    x=g["Date"], y=g["value"], mode="lines", name=s,
                    line=dict(color="#3a3a3a", width=1), showlegend=False,
                    hovertemplate=f"<b>{s}</b><br>₹%{{y:.1f}}<extra></extra>"))
        for j, s in enumerate(highlight):
            g = gc[(gc["Series"] == s)].sort_values("Date")
            if g.empty:
                continue
            fig.add_trace(go.Scatter(
                x=g["Date"], y=g["value"], mode="lines+markers", name=s,
                line=dict(color=SERIES[j % len(SERIES)], width=2),
                marker=dict(size=5),
                hovertemplate=f"<b>{s}</b><br>₹%{{y:.1f}}<extra></extra>"))
        gb = gc[gc["kind"] == "Benchmark"].sort_values("Date")
        if not gb.empty:
            fig.add_trace(go.Scatter(
                x=gb["Date"], y=gb["value"], mode="lines", name=BENCH,
                line=dict(color=GOLD, width=3.5),
                hovertemplate=f"<b>{BENCH}</b><br>₹%{{y:.1f}}<extra></extra>"))
        fig.add_hline(y=100, line_dash="dot", line_color="#444")
        fig.update_layout(yaxis_title="Value of ₹100 invested", xaxis_title=None)
        chart(fig, 430)

    st.markdown(f"""<div class="note">
      <b>Read the window carefully.</b> The holdings file ends
      {pd.Timestamp(LATEST).strftime('%d %b %Y')}, one month before the Nifty 50
      rallied <b>+13.4%</b> in November 2026. So every curve above stops just
      short of that move and looks weak in absolute terms, while the trailing
      1-year NAV returns in the table below are measured to late November and
      do include it. Judge the managers on the <b>alpha</b> column — the gap to
      the index over the same window — not on the absolute level.
    </div>""", unsafe_allow_html=True)

    # ── value-add quadrant ──────────────────────────────────────────────────
    st.markdown('<div class="sect">Who is paid for taking risk</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">Horizontal: how far the book sits from the '
                'index (active share, %). Vertical: what that distance earned '
                '(alpha, % per year). Bottom-right is the expensive problem — '
                'lots of active risk, nothing to show for it. Top-right is where '
                'conviction paid.</div>', unsafe_allow_html=True)

    q = board.dropna(subset=["as_pct", "active_ann"])
    if not q.empty:
        fig = go.Figure()
        mx, my = q["as_pct"].median(), 0.0
        fig.add_vline(x=mx, line_dash="dot", line_color="#444")
        fig.add_hline(y=my, line_dash="dash", line_color=GOLD_DIM)
        fig.add_trace(go.Scatter(
            x=q["as_pct"], y=q["active_ann"], mode="markers+text",
            text=[f.replace(" Fund", "").replace("Pension ", "P.")
                  for f in q["Fund"]],
            textposition="top center", textfont=dict(size=8.5, color=MUTED),
            marker=dict(
                size=np.clip(q["aum"].fillna(400) ** 0.33 * 2.2, 9, 34),
                color=q["active_ann"],
                colorscale=[[0, UW], [0.5, "#555"], [1, OW]],
                cmid=0, line=dict(color=GOLD_DIM, width=1),
                colorbar=dict(title=dict(text="Alpha<br>% p.a.", font=dict(size=9)),
                              thickness=9, len=.75, tickfont=dict(size=9))),
            customdata=np.stack([
                q["Fund"], q["aum"].fillna(-1), q["nav"].fillna(-1),
                q["weighted_hit_rate"].fillna(-1), q["info_ratio"].fillna(0)], -1),
            hovertemplate=("<b>%{customdata[0]}</b><br>"
                           "Active share %{x:.1f}%<br>"
                           "Alpha %{y:+.2f}% p.a.<br>"
                           "AUM ₹%{customdata[1]:,.0f} cr<br>"
                           "NAV ₹%{customdata[2]:,.2f}<br>"
                           "Weighted hit rate %{customdata[3]:.0f}%<br>"
                           "Info ratio %{customdata[4]:.2f}<extra></extra>"),
            showlegend=False))
        fig.update_layout(xaxis_title="Active share (% of portfolio away from index)",
                          yaxis_title="Alpha (% per year vs index)")
        chart(fig, 460, legend=False)

        a, b, c, d = st.columns(4)
        a.markdown('<div class="quad">Low risk, negative alpha<br>'
                   '<b style="color:#8a8a8a;">Closet tracker, still losing</b></div>',
                   unsafe_allow_html=True)
        b.markdown('<div class="quad">Low risk, positive alpha<br>'
                   '<b style="color:#8a8a8a;">Quietly efficient</b></div>',
                   unsafe_allow_html=True)
        c.markdown(f'<div class="quad" style="border-color:{UW};">High risk, negative alpha<br>'
                   f'<b style="color:{UW};">Paying for risk, not getting it</b></div>',
                   unsafe_allow_html=True)
        d.markdown(f'<div class="quad" style="border-color:{GOLD};">High risk, positive alpha<br>'
                   f'<b style="color:{GOLD};">Conviction that worked — best call</b></div>',
                   unsafe_allow_html=True)

    # ── leaderboard ─────────────────────────────────────────────────────────
    st.markdown('<div class="sect">Full leaderboard</div>', unsafe_allow_html=True)
    lb = board[["Fund", "nav", "aum", "r1y", "cum_return", "bench_cum_return",
                "active_ann", "as_pct", "weighted_hit_rate", "info_ratio",
                "beta", "turnover_per_month", "off_bench_bets", "holdings",
                "target_score", "flag"]].copy()
    lb = lb.sort_values("target_score", ascending=False)
    lb.columns = ["Fund", "NAV (₹/unit)", "AUM (₹ cr)", "NAV 1Y (%)",
                  "Window return (%)", "Index return (%)", "Alpha (% p.a.)",
                  "Active share (%)", "Hit rate, wtd (%)", "Info ratio (×)",
                  "Beta (×)", "Turnover (bps/month)", "Off-bench bets (n)",
                  "Holdings (n)", "Target score (0-100)", "Data flag"]
    table(lb, height=560, column_config={
        "Fund": st.column_config.TextColumn(width=200, pinned=True),
        "Alpha (% p.a.)": st.column_config.NumberColumn(format="%+.2f"),
        "Window return (%)": st.column_config.NumberColumn(format="%+.2f"),
        "Index return (%)": st.column_config.NumberColumn(format="%+.2f"),
        "NAV 1Y (%)": st.column_config.NumberColumn(format="%+.2f"),
        "NAV (₹/unit)": st.column_config.NumberColumn(format="%.2f"),
        "AUM (₹ cr)": st.column_config.NumberColumn(format="%.0f"),
        "Active share (%)": st.column_config.NumberColumn(format="%.1f"),
        "Hit rate, wtd (%)": st.column_config.ProgressColumn(
            format="%.0f", min_value=0, max_value=100),
        "Info ratio (×)": st.column_config.NumberColumn(format="%+.2f"),
        "Beta (×)": st.column_config.NumberColumn(format="%.2f"),
        "Turnover (bps/month)": st.column_config.NumberColumn(format="%.0f"),
        "Target score (0-100)": st.column_config.ProgressColumn(
            format="%.0f", min_value=0, max_value=100),
        "Data flag": st.column_config.TextColumn(width=210),
    })

    # ── crowding strip ──────────────────────────────────────────────────────
    st.markdown('<div class="sect">Where the complex is positioned</div>',
                unsafe_allow_html=True)
    st.markdown(f'<div class="lede">Average active weight across all funds, in '
                f'percentage points vs {BENCH}. A name on the left is one almost '
                f'nobody owns — if you have a buy case, there is room. A name on '
                f'the right is crowded, which means potential supply if the story '
                f'cracks.</div>', unsafe_allow_html=True)

    cr = E.crowding(df, BENCH, min_funds=4)
    if not cr.empty:
        cc1, cc2 = st.columns(2)
        with cc1:
            t = cr.nsmallest(14, "avg_active_wt").sort_values("avg_active_wt")
            fig = go.Figure(go.Bar(
                x=t["avg_active_wt"], y=t["Company"], orientation="h",
                marker_color=UW,
                text=[f"{v:+.2f} pp" for v in t["avg_active_wt"]],
                textposition="outside", textfont=dict(size=9),
                customdata=np.stack([t["bench_wt"], t["n_underweight"]], -1),
                hovertemplate=("<b>%{y}</b><br>Avg active %{x:+.2f} pp<br>"
                               "Index weight %{customdata[0]:.2f}%<br>"
                               "%{customdata[1]} funds underweight<extra></extra>")))
            fig.update_layout(title=dict(text="Most under-owned", font=dict(size=12, color=UW)),
                              xaxis_title="Average active weight (pp)",
                              yaxis=dict(tickfont=dict(size=9.5)))
            chart(fig, 420, legend=False)
        with cc2:
            t = cr.nlargest(14, "avg_active_wt").sort_values("avg_active_wt")
            fig = go.Figure(go.Bar(
                x=t["avg_active_wt"], y=t["Company"], orientation="h",
                marker_color=OW,
                text=[f"{v:+.2f} pp" for v in t["avg_active_wt"]],
                textposition="outside", textfont=dict(size=9),
                customdata=np.stack([t["bench_wt"], t["n_overweight"]], -1),
                hovertemplate=("<b>%{y}</b><br>Avg active %{x:+.2f} pp<br>"
                               "Index weight %{customdata[0]:.2f}%<br>"
                               "%{customdata[1]} funds overweight<extra></extra>")))
            fig.update_layout(title=dict(text="Most crowded", font=dict(size=12, color=OW)),
                              xaxis_title="Average active weight (pp)",
                              yaxis=dict(tickfont=dict(size=9.5)))
            chart(fig, 420, legend=False)


# ═════════════════════════════════════════════════════════════════════════════
#  2 — CALL LIST
# ═════════════════════════════════════════════════════════════════════════════
with TABS[1]:
    st.markdown('<div class="sect" style="margin-top:4px;">'
                f'Position changes — {pd.Timestamp(FUND_DATES[-2]).strftime("%b %Y")} '
                f'to {pd.Timestamp(LATEST).strftime("%b %Y")}</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">Every meaningful move in the last month, with '
                'what it means for a call. Weight changes are in basis points of '
                'the portfolio (100 bps = 1% of the fund).</div>',
                unsafe_allow_html=True)

    if SIGS.empty:
        st.warning("Need at least two snapshots to compute changes.")
    else:
        f1, f2, f3, f4 = st.columns([2, 2, 1.4, 1.4])
        with f1:
            sig_f = st.multiselect("Signal", ["New position", "Exited",
                                              "Adding", "Trimming"],
                                   default=["New position", "Exited",
                                            "Adding", "Trimming"])
        with f2:
            fund_f = st.multiselect("Fund", sorted(SIGS["Fund"].unique()))
        with f3:
            stance_f = st.selectbox("Stance vs index", ["All", "OW", "UW", "Neutral"])
        with f4:
            cap_f = st.selectbox("Market cap", ["All"] + sorted(
                SIGS["Cap"].dropna().unique()) if "Cap" in SIGS else ["All"])

        s = SIGS[SIGS["signal"].isin(sig_f)]
        if fund_f:
            s = s[s["Fund"].isin(fund_f)]
        if stance_f != "All":
            s = s[s["stance"] == stance_f]
        if cap_f != "All" and "Cap" in s:
            s = s[s["Cap"] == cap_f]

        def pitch(r):
            n = r["Company"]
            if r["signal"] == "New position":
                ctx = ("a name outside the index" if r["bench_wt"] == 0
                       else f"index weight {r['bench_wt']:.2f}%")
                return (f"Started {n} at {r['cur_wt']:.2f}% ({ctx}). Fresh "
                        f"conviction — he will want the latest view and may add.")
            if r["signal"] == "Exited":
                return (f"Sold {n} out completely, was {r['prev_wt']:.2f}%. "
                        f"He has a negative view or a funding need — likely supply.")
            if r["signal"] == "Adding":
                return (f"Added {abs(r['chg_bps']):.0f} bps to {n}, now "
                        f"{r['cur_wt']:.2f}% and {r['stance']} vs index. "
                        f"Building — show him more of this.")
            return (f"Cut {abs(r['chg_bps']):.0f} bps from {n}, now "
                    f"{r['cur_wt']:.2f}% and {r['stance']} vs index. "
                    f"Trimming — he may keep selling.")

        order = (s.groupby("Fund")["chg_bps"].apply(lambda x: x.abs().sum())
                  .sort_values(ascending=False))
        st.markdown(f'<div class="lede">{len(s)} moves across '
                    f'{s["Fund"].nunique()} funds, ordered by how much weight '
                    f'each manager shifted.</div>', unsafe_allow_html=True)

        for f in order.index:
            fs = s[s["Fund"] == f].sort_values("chg_bps", ascending=False)
            nb = int((fs["signal"] == "New position").sum())
            ex = int((fs["signal"] == "Exited").sum())
            ad = int((fs["signal"] == "Adding").sum())
            tr = int((fs["signal"] == "Trimming").sum())
            nv = nav_of(f)
            hr = HITS[HITS["Fund"] == f]["weighted_hit_rate"]
            hr = hr.iloc[0] if len(hr) else np.nan
            head = (f"{f}  ·  {order[f]:,.0f} bps moved  ·  "
                    f"{nb} new / {ex} out / {ad} added / {tr} trimmed"
                    + (f"  ·  NAV ₹{nv:,.2f}" if nv else ""))
            with st.expander(head):
                tags = ""
                if nb: tags += f'<span class="pill p-ow">{nb} new position</span>'
                if ex: tags += f'<span class="pill p-uw">{ex} exited</span>'
                if ad: tags += f'<span class="pill p-ow">{ad} adding</span>'
                if tr: tags += f'<span class="pill p-uw">{tr} trimming</span>'
                if pd.notna(hr):
                    tags += f'<span class="pill p-g">hit rate {hr:.0f}% weighted</span>'
                st.markdown(tags, unsafe_allow_html=True)

                # Lead with starts and exits, then the biggest weight moves
                prio = fs["signal"].isin(["New position", "Exited"])
                lead = (fs.assign(_p=(~prio).astype(int),
                                  _m=-fs["chg_bps"].abs())
                          .sort_values(["_p", "_m"])
                          .drop(columns=["_p", "_m"])
                          .head(6))
                if not lead.empty:
                    st.markdown(f'<div style="color:{GOLD};font-size:.64rem;'
                                f'letter-spacing:1.6px;text-transform:uppercase;'
                                f'margin:10px 0 4px;">What to say</div>',
                                unsafe_allow_html=True)
                    for _, r in lead.iterrows():
                        dot = OW if r["signal"] in ("New position", "Adding") else UW
                        st.markdown(
                            f'<div style="font-size:.78rem;padding:3px 0;">'
                            f'<span style="color:{dot};">●</span> {pitch(r)}</div>',
                            unsafe_allow_html=True)

                show = fs[["Company", "Sector", "signal", "chg_bps", "cur_wt",
                           "prev_wt", "bench_wt", "active_wt", "stance"]].copy()
                show.columns = ["Company", "Sector", "Signal", "Change (bps)",
                                "Weight now (%)", "Weight prev (%)",
                                "Index weight (%)", "Active weight (pp)", "Stance"]
                table(show, height=min(320, 60 + 32 * len(show)), column_config={
                    "Change (bps)": st.column_config.NumberColumn(format="%+.0f"),
                    "Weight now (%)": st.column_config.NumberColumn(format="%.2f"),
                    "Weight prev (%)": st.column_config.NumberColumn(format="%.2f"),
                    "Index weight (%)": st.column_config.NumberColumn(format="%.2f"),
                    "Active weight (pp)": st.column_config.NumberColumn(format="%+.2f"),
                })

        exp = s.copy()
        exp["Pitch"] = exp.apply(pitch, axis=1)
        st.download_button(
            "Download call list (CSV)",
            exp[["Fund", "Company", "Sector", "signal", "chg_bps", "cur_wt",
                 "bench_wt", "active_wt", "stance", "Pitch"]].to_csv(index=False),
            file_name=f"pl_call_list_{pd.Timestamp(LATEST).strftime('%Y_%m')}.csv",
            mime="text/csv")


# ═════════════════════════════════════════════════════════════════════════════
#  3 — MANAGER PROFILE
# ═════════════════════════════════════════════════════════════════════════════
with TABS[2]:
    fm = df[(~df["is_index"]) & (df["Fund"] == FUND)]["FM"]
    fm = fm.iloc[0] if len(fm) else "—"
    rr = RISK[RISK["Fund"] == FUND]
    hh = HITS[HITS["Fund"] == FUND]
    r = rr.iloc[0] if len(rr) else None
    h = hh.iloc[0] if len(hh) else None
    asv = E.active_share(df, FUND, LATEST, BENCH)

    st.markdown(f"""
    <div style="border:1px solid {LINE};border-left:3px solid {GOLD};
         background:{SURFACE};border-radius:4px;padding:14px 18px;margin:8px 0 4px;">
      <div style="font-size:1.15rem;font-weight:700;">{FUND}</div>
      <div style="font-size:.78rem;color:{MUTED};margin-top:2px;">
        Fund manager <b style="color:{GOLD};">{fm}</b> &middot; benchmarked to {BENCH}</div>
    </div>""", unsafe_allow_html=True)

    m = st.columns(7)
    specs = [
        ("NAV", fmt(nav_of(FUND), "", 2), "₹ per unit"),
        ("AUM", fmt(aum_of(FUND), "", 0), "₹ crore"),
        ("NAV 1Y", fmt(r1y_of(FUND), "%", 2, True), "to Nov 26, incl. rally"),
        ("Window return", fmt(r["cum_return"] if r is not None else None, "%", 2, True),
         f"{pd.Timestamp(FIRST).strftime('%b %y')}–{pd.Timestamp(LATEST).strftime('%b %y')}"),
        ("Alpha", fmt((r["ann_return"] - r["bench_ann_return"]) if r is not None else None,
                      "%", 2, True), "% per year vs index"),
        ("Active share", fmt(asv, "%", 1), "% away from index"),
        ("Hit rate", fmt(h["weighted_hit_rate"] if h is not None else None, "%", 0),
         "weighted by bet size"),
    ]
    for col, (k, v, u) in zip(m, specs):
        colr = TEXT
        if k in ("Alpha", "Window return", "NAV 1Y") and v != "—":
            colr = POS if v.startswith("+") else UW
        col.markdown(f'<div style="background:{SURFACE};border:1px solid {LINE};'
                     f'border-radius:4px;padding:9px 11px;">'
                     f'<div style="font-size:.6rem;letter-spacing:1.3px;color:{MUTED};'
                     f'text-transform:uppercase;">{k}</div>'
                     f'<div style="font-size:1.08rem;font-weight:700;color:{colr};'
                     f'margin-top:2px;">{v}</div>'
                     f'<div style="font-size:.6rem;color:{MUTED};margin-top:1px;">{u}</div>'
                     f'</div>', unsafe_allow_html=True)

    left, right = st.columns([1.25, 1])

    with left:
        st.markdown('<div class="sect">Fund against the index</div>',
                    unsafe_allow_html=True)
        gc1 = E.growth_curves(FUND_RETS, [FUND])
        if not gc1.empty:
            fig = go.Figure()
            for s, g in gc1.groupby("Series"):
                g = g.sort_values("Date")
                is_b = s == "Benchmark"
                fig.add_trace(go.Scatter(
                    x=g["Date"], y=g["value"], mode="lines+markers",
                    name=BENCH if is_b else s,
                    line=dict(color=GOLD if is_b else OW,
                              width=3 if is_b else 2.2),
                    marker=dict(size=5),
                    hovertemplate="₹%{y:.1f}<extra>" + (BENCH if is_b else s) + "</extra>"))
            fig.add_hline(y=100, line_dash="dot", line_color="#444")
            fig.update_layout(yaxis_title="Value of ₹100")
            chart(fig, 300)

        st.markdown('<div class="sect">Sector tilts, averaged over the window</div>',
                    unsafe_allow_html=True)
        st.markdown('<div class="lede">Active weight in percentage points. '
                    'Positive means he carries more than the index.</div>',
                    unsafe_allow_html=True)
        bsec = BRINSON[BRINSON["Fund"] == FUND].copy()
        if not bsec.empty:
            t = bsec[bsec["avg_active_wt"].abs() > 0.3].copy()
            t = t.sort_values("avg_active_wt")
            fig = go.Figure(go.Bar(
                x=t["avg_active_wt"], y=t["Sector"], orientation="h",
                marker_color=[OW if v > 0 else UW for v in t["avg_active_wt"]],
                text=[f"{v:+.1f}" for v in t["avg_active_wt"]],
                textposition="outside", textfont=dict(size=9),
                customdata=np.stack([t["avg_fund_wt"], t["avg_bench_wt"],
                                     t["total_bps"]], -1),
                hovertemplate=("<b>%{y}</b><br>His weight %{customdata[0]:.1f}%<br>"
                               "Index weight %{customdata[1]:.1f}%<br>"
                               "Active %{x:+.2f} pp<br>"
                               "Contribution %{customdata[2]:+.0f} bps<extra></extra>")))
            fig.update_layout(xaxis_title="Average active weight (pp vs index)",
                              yaxis=dict(tickfont=dict(size=9.5)))
            chart(fig, max(300, 22 * len(t) + 90), legend=False)

    with right:
        dna = E.positions(df, FUND, LATEST, BENCH, CAPS)
        hist = df[(~df["is_index"]) & (df["Fund"] == FUND)]
        nper = hist["Date"].nunique()
        held = hist.groupby("Company")["Date"].nunique()
        always = sorted(held[held >= max(3, int(0.8 * nper))].index)

        bw_latest = E.bench_weights(df, BENCH, LATEST)
        never = sorted(set(bw_latest[bw_latest > 0.15].index) - set(held.index))

        conv = []
        if not SCORE.empty:
            s = SCORE[(SCORE["Fund"] == FUND) & (SCORE["active_wt"] > 1.0)]
            conv = [k for k, v in s["Company"].value_counts().items()
                    if v >= max(1, nper // 2)][:10]

        st.markdown('<div class="sect">Always in the book</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="lede">Held in at least 80% of the '
                    f'{nper} snapshots. Block interest in these names has a '
                    f'ready buyer.</div>', unsafe_allow_html=True)
        st.markdown(" ".join(f'<span class="pill p-ow">{x}</span>' for x in always[:18])
                    or f'<span style="color:{MUTED};font-size:.78rem;">No stock held that consistently.</span>',
                    unsafe_allow_html=True)

        st.markdown('<div class="sect">High-conviction overweights</div>',
                    unsafe_allow_html=True)
        st.markdown('<div class="lede">More than 1 pp above index weight in most '
                    'months. These are his stated views — lead with them.</div>',
                    unsafe_allow_html=True)
        st.markdown(" ".join(f'<span class="pill p-g">{x}</span>' for x in conv)
                    or f'<span style="color:{MUTED};font-size:.78rem;">No persistent large overweight.</span>',
                    unsafe_allow_html=True)

        st.markdown('<div class="sect">Index names he refuses to own</div>',
                    unsafe_allow_html=True)
        st.markdown(f'<div class="lede">In {BENCH} above 0.15% weight, never held '
                    f'in any snapshot. Each one is either a view worth hearing or '
                    f'a mandate limit worth knowing.</div>', unsafe_allow_html=True)
        st.markdown(" ".join(f'<span class="pill p-n">{x}</span>' for x in never[:20])
                    or f'<span style="color:{MUTED};font-size:.78rem;">He owns everything material in the index.</span>',
                    unsafe_allow_html=True)

        # ── pitch brief ─────────────────────────────────────────────────────
        st.markdown('<div class="sect">How to pitch him</div>', unsafe_allow_html=True)
        lines = []
        if not bsec.empty:
            ow_s = bsec.nlargest(3, "avg_active_wt")
            uw_s = bsec.nsmallest(3, "avg_active_wt")
            ow_s = ow_s[ow_s["avg_active_wt"] > 0.5]["Sector"].tolist()
            uw_s = uw_s[uw_s["avg_active_wt"] < -0.5]["Sector"].tolist()
            if ow_s:
                lines.append(f"Runs overweight <b>{', '.join(ow_s)}</b>. "
                             f"Open with ideas there — he is already positioned "
                             f"and looking to add.")
            if uw_s:
                lines.append(f"Structurally light <b>{', '.join(uw_s)}</b>. "
                             f"A pitch here has to argue the sector first, not "
                             f"just the stock.")
            alloc = bsec["allocation_bps"].sum()
            selec = bsec["selection_bps"].sum()
            if abs(alloc) > abs(selec) * 1.3:
                lines.append(f"His alpha comes mostly from <b>sector calls</b> "
                             f"({alloc:+,.0f} bps) rather than stock picking "
                             f"({selec:+,.0f} bps). Sell him the macro and the "
                             f"sector rotation, not single names.")
            elif abs(selec) > abs(alloc) * 1.3:
                lines.append(f"His alpha comes mostly from <b>stock selection</b> "
                             f"({selec:+,.0f} bps) rather than sector allocation "
                             f"({alloc:+,.0f} bps). He wants bottom-up work and "
                             f"company access.")
        if not TRADES.empty:
            tr = TRADES[TRADES["Fund"] == FUND]
            if len(tr) >= 8:
                mom = 100 * (tr["style"] == "Momentum").mean()
                if mom >= 58:
                    lines.append(f"Adds to names that have already run "
                                 f"({mom:.0f}% of his moves follow the trend). "
                                 f"Bring him strength and upgrades, not falling knives.")
                elif mom <= 42:
                    lines.append(f"Buys weakness — only {mom:.0f}% of his moves "
                                 f"follow the trend. Bring him de-rated names with "
                                 f"a catalyst.")
                good = 100 * (tr["timing"] == "Good").mean()
                lines.append(f"His timing was right on <b>{good:.0f}%</b> of trades "
                             f"— the stock moved his way the month after he moved.")
        if r is not None and pd.notna(r.get("info_ratio")):
            ir_ = r["info_ratio"]
            verdict = ("strong risk-adjusted record, he will defend his process"
                       if ir_ > 0.5 else
                       "weak risk-adjusted record, he is under pressure to find ideas"
                       if ir_ < -0.5 else "middling record, open to new angles")
            lines.append(f"Information ratio <b>{ir_:+.2f}×</b> — {verdict}.")
        if always:
            lines.append(f"Holds <b>{len(always)}</b> names in every snapshot — "
                         f"natural demand if you are working a block in those.")

        st.markdown(f'<div class="note">' +
                    "".join(f"<div style='padding:4px 0;'>&bull; {x}</div>"
                            for x in lines) + "</div>", unsafe_allow_html=True)

    st.markdown('<div class="sect">Current book versus index</div>',
                unsafe_allow_html=True)
    p = E.positions(df, FUND, DATE, BENCH, CAPS)
    if not p.empty:
        only_held = st.checkbox("Only names he holds", value=True, key="prof_held")
        pp = p[p["fund_wt"] > 0] if only_held else p
        show = pp[["Company", "Sector", "Cap", "fund_wt", "bench_wt",
                   "active_wt", "Status"]].copy()
        show.columns = ["Company", "Sector", "Cap", "Fund weight (%)",
                        "Index weight (%)", "Active weight (pp)", "Stance"]
        table(show, height=420, column_config={
            "Fund weight (%)": st.column_config.NumberColumn(format="%.2f"),
            "Index weight (%)": st.column_config.NumberColumn(format="%.2f"),
            "Active weight (pp)": st.column_config.NumberColumn(format="%+.2f"),
        })


# ═════════════════════════════════════════════════════════════════════════════
#  4 — vs INDEX
# ═════════════════════════════════════════════════════════════════════════════
with TABS[3]:
    st.markdown('<div class="sect" style="margin-top:4px;">Fund versus index, '
                'and versus peers</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="lede">All lines are growth of ₹100 from '
                f'{pd.Timestamp(FIRST).strftime("%d %b %Y")}. The relative view '
                f'below divides the fund by the index, so a rising line means he '
                f'is pulling ahead regardless of market direction.</div>',
                unsafe_allow_html=True)

    c1, c2 = st.columns([1, 3])
    with c1:
        sel = st.multiselect("Funds to plot", ALL_FUNDS,
                             default=[FUND] + [f for f in
                                               ["Mid Cap Fund", "Bluechip Fund"]
                                               if f in ALL_FUNDS and f != FUND][:2],
                             key="vi_sel")
        mode = st.radio("View", ["Growth of ₹100", "Relative to index",
                                 "Period returns"], key="vi_mode")
    with c2:
        if sel:
            g = E.growth_curves(FUND_RETS, sel)
            if mode == "Growth of ₹100":
                fig = go.Figure()
                for j, s in enumerate(sel):
                    gg = g[g["Series"] == s].sort_values("Date")
                    fig.add_trace(go.Scatter(
                        x=gg["Date"], y=gg["value"], mode="lines+markers", name=s,
                        line=dict(color=SERIES[j % len(SERIES)], width=2.2),
                        marker=dict(size=5),
                        hovertemplate=f"<b>{s}</b><br>₹%{{y:.1f}}<extra></extra>"))
                gb = g[g["kind"] == "Benchmark"].sort_values("Date")
                fig.add_trace(go.Scatter(
                    x=gb["Date"], y=gb["value"], mode="lines", name=BENCH,
                    line=dict(color=GOLD, width=3.4),
                    hovertemplate=f"<b>{BENCH}</b><br>₹%{{y:.1f}}<extra></extra>"))
                fig.add_hline(y=100, line_dash="dot", line_color="#444")
                fig.update_layout(yaxis_title="Value of ₹100 (₹)")
                chart(fig, 460)

            elif mode == "Relative to index":
                gb = g[g["kind"] == "Benchmark"].set_index("Date")["value"]
                fig = go.Figure()
                for j, s in enumerate(sel):
                    gg = g[g["Series"] == s].set_index("Date")["value"]
                    common = gg.index.intersection(gb.index)
                    rel = 100 * gg[common] / gb[common]
                    fig.add_trace(go.Scatter(
                        x=common, y=rel.values, mode="lines+markers", name=s,
                        line=dict(color=SERIES[j % len(SERIES)], width=2.2),
                        marker=dict(size=5),
                        hovertemplate=f"<b>{s}</b><br>%{{y:.1f}} (100 = index)<extra></extra>"))
                fig.add_hline(y=100, line_color=GOLD, line_width=2.5,
                              annotation_text=f"{BENCH} = 100",
                              annotation_font_color=GOLD)
                fig.update_layout(yaxis_title="Fund ÷ index, rebased to 100")
                chart(fig, 460)

            else:
                fr = FUND_RETS[FUND_RETS["Fund"].isin(sel)].copy()
                fr["Period"] = [pd.Timestamp(d).strftime("%b %y")
                                for d in fr["d1"]]
                fig = go.Figure()
                for j, s in enumerate(sel):
                    ss = fr[fr["Fund"] == s]
                    fig.add_trace(go.Bar(
                        x=ss["Period"], y=ss["fund_ret"], name=s,
                        marker_color=SERIES[j % len(SERIES)],
                        hovertemplate=f"<b>{s}</b><br>%{{y:+.2f}}%<extra></extra>"))
                bb = fr[fr["Fund"] == sel[0]]
                fig.add_trace(go.Scatter(
                    x=bb["Period"], y=bb["bench_ret"], name=BENCH,
                    mode="lines+markers", line=dict(color=GOLD, width=3),
                    marker=dict(size=8, symbol="diamond"),
                    hovertemplate=f"<b>{BENCH}</b><br>%{{y:+.2f}}%<extra></extra>"))
                fig.update_layout(barmode="group",
                                  yaxis_title="Period return (%)")
                chart(fig, 460)

    st.markdown('<div class="sect">Period by period, against the index</div>',
                unsafe_allow_html=True)
    fr = FUND_RETS[FUND_RETS["Fund"] == FUND].sort_values("d0").copy()
    if not fr.empty:
        fr["Period"] = [f"{pd.Timestamp(a).strftime('%b %y')} → "
                        f"{pd.Timestamp(b).strftime('%b %y')}"
                        for a, b in zip(fr["d0"], fr["d1"])]
        show = fr[["Period", "fund_ret", "bench_ret", "active_ret", "coverage"]].copy()
        show.columns = ["Period", f"{FUND} (%)", f"{BENCH} (%)",
                        "Active (pp)", "Holdings priced (%)"]
        table(show, column_config={
            f"{FUND} (%)": st.column_config.NumberColumn(format="%+.2f"),
            f"{BENCH} (%)": st.column_config.NumberColumn(format="%+.2f"),
            "Active (pp)": st.column_config.NumberColumn(format="%+.2f"),
            "Holdings priced (%)": st.column_config.ProgressColumn(
                format="%.0f", min_value=0, max_value=100),
        })
        st.caption("“Holdings priced” is the share of portfolio weight we could "
                   "recover a return for from index membership. The rest is "
                   "unlisted, newly listed, or outside every index in the file.")

    st.markdown('<div class="sect">Rolling momentum of the active bet</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">Active return per period, in percentage '
                'points. Bars above zero are months he beat the index. The gold '
                'line is the cumulative total — this is the shape of his alpha, '
                'and where the momentum turned.</div>', unsafe_allow_html=True)
    if not fr.empty:
        fr2 = fr.dropna(subset=["active_ret"]).copy()
        fr2["cum"] = ((1 + fr2["active_ret"] / 100).cumprod() - 1) * 100
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=fr2["Period"], y=fr2["active_ret"], name="Active return",
            marker_color=[OW if v > 0 else UW for v in fr2["active_ret"]],
            hovertemplate="%{y:+.2f} pp<extra>vs index</extra>"))
        fig.add_trace(go.Scatter(
            x=fr2["Period"], y=fr2["cum"], name="Cumulative", yaxis="y2",
            mode="lines+markers", line=dict(color=GOLD, width=3),
            marker=dict(size=7),
            hovertemplate="%{y:+.2f}%<extra>cumulative</extra>"))
        fig.update_layout(
            yaxis=dict(title="Active return in period (pp)"),
            yaxis2=dict(title="Cumulative active return (%)", overlaying="y",
                        side="right", gridcolor="rgba(0,0,0,0)"),
            xaxis=dict(tickangle=-30))
        chart(fig, 400)


# ═════════════════════════════════════════════════════════════════════════════
#  5 — SECTORS & STOCKS
# ═════════════════════════════════════════════════════════════════════════════
with TABS[4]:
    st.markdown('<div class="sect" style="margin-top:4px;">Was he right about '
                'the sector, or about the stocks inside it?</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">Brinson-Fachler attribution, in basis points '
                'of active return over the window. <b>Allocation</b> is what his '
                'over- or under-weight in the sector earned. <b>Selection</b> is '
                'what his choice of stocks within the sector earned. A manager '
                'strong on selection wants company meetings; one strong on '
                'allocation wants the macro call.</div>', unsafe_allow_html=True)

    bs = BRINSON[BRINSON["Fund"] == FUND].copy()
    if bs.empty:
        st.info("No sector attribution available for this fund and benchmark.")
    else:
        a_tot, s_tot = bs["allocation_bps"].sum(), bs["selection_bps"].sum()
        i_tot = bs["interaction_bps"].sum()
        k1, k2, k3, k4 = st.columns(4)
        for col, (k, v, u) in zip(
            [k1, k2, k3, k4],
            [("Sector allocation", a_tot, "bps of active return"),
             ("Stock selection", s_tot, "bps of active return"),
             ("Interaction", i_tot, "bps of active return"),
             ("Total active", a_tot + s_tot + i_tot, "bps over window")]):
            col.markdown(
                f'<div style="background:{SURFACE};border:1px solid {LINE};'
                f'border-radius:4px;padding:11px 13px;">'
                f'<div style="font-size:.6rem;letter-spacing:1.3px;color:{MUTED};'
                f'text-transform:uppercase;">{k}</div>'
                f'<div style="font-size:1.3rem;font-weight:700;margin-top:2px;'
                f'color:{POS if v>0 else UW};">{v:+,.0f}</div>'
                f'<div style="font-size:.6rem;color:{MUTED};">{u}</div></div>',
                unsafe_allow_html=True)

        t = bs[bs["total_bps"].abs() > 1].sort_values("total_bps")
        fig = go.Figure()
        fig.add_trace(go.Bar(y=t["Sector"], x=t["allocation_bps"],
                             name="Allocation (sector call)", orientation="h",
                             marker_color=GOLD,
                             hovertemplate="%{y}<br>Allocation %{x:+.0f} bps<extra></extra>"))
        fig.add_trace(go.Bar(y=t["Sector"], x=t["selection_bps"],
                             name="Selection (stock picking)", orientation="h",
                             marker_color=OW,
                             hovertemplate="%{y}<br>Selection %{x:+.0f} bps<extra></extra>"))
        fig.update_layout(barmode="relative",
                          xaxis_title="Contribution to active return (bps)",
                          yaxis=dict(tickfont=dict(size=9.5)))
        chart(fig, max(340, 23 * len(t) + 100))

        show = bs[["Sector", "avg_fund_wt", "avg_bench_wt", "avg_active_wt",
                   "allocation_bps", "selection_bps", "interaction_bps",
                   "total_bps"]].copy()
        show.columns = ["Sector", "His weight (%)", "Index weight (%)",
                        "Active (pp)", "Allocation (bps)", "Selection (bps)",
                        "Interaction (bps)", "Total (bps)"]
        table(show, height=400, column_config={
            "His weight (%)": st.column_config.NumberColumn(format="%.2f"),
            "Index weight (%)": st.column_config.NumberColumn(format="%.2f"),
            "Active (pp)": st.column_config.NumberColumn(format="%+.2f"),
            "Allocation (bps)": st.column_config.NumberColumn(format="%+.0f"),
            "Selection (bps)": st.column_config.NumberColumn(format="%+.0f"),
            "Interaction (bps)": st.column_config.NumberColumn(format="%+.0f"),
            "Total (bps)": st.column_config.NumberColumn(format="%+.0f"),
        })

    # ── sector curves ───────────────────────────────────────────────────────
    st.markdown('<div class="sect">His sector sleeve against the same sector '
                'in the index</div>', unsafe_allow_html=True)
    st.markdown('<div class="lede">Growth of ₹100 inside one sector only. Where '
                'his line sits above the index line, his stock picking in that '
                'sector added value — independent of whether the sector itself '
                'went up.</div>', unsafe_allow_html=True)

    secs_avail = sorted(SECR[SECR["Fund"] == FUND]["Sector"].dropna().unique())
    if secs_avail:
        topsec = (BRINSON[BRINSON["Fund"] == FUND]
                  .nlargest(3, "avg_fund_wt")["Sector"].tolist())
        pick = st.multiselect("Sectors", secs_avail,
                              default=[s for s in topsec if s in secs_avail][:3],
                              key="sec_pick")
        if pick:
            sc = E.sector_curves(SECR, FUND, pick)
            if not sc.empty:
                cols = st.columns(min(3, len(pick)))
                for col, sec in zip(cols, pick):
                    g = sc[sc["Sector"] == sec]
                    fig = go.Figure()
                    for s, gg in g.groupby("Series"):
                        gg = gg.sort_values("Date")
                        his = s.startswith("His")
                        fig.add_trace(go.Scatter(
                            x=gg["Date"], y=gg["value"], mode="lines",
                            name="His book" if his else "Index",
                            line=dict(color=OW if his else GOLD,
                                      width=2.4 if his else 2.4,
                                      dash=None if his else "dot"),
                            hovertemplate="₹%{y:.1f}<extra>" +
                                          ("His " + sec if his else "Index " + sec) +
                                          "</extra>"))
                    fig.add_hline(y=100, line_dash="dot", line_color="#444")
                    fig.update_layout(title=dict(text=sec, font=dict(size=12, color=GOLD)),
                                      yaxis_title="₹100 →")
                    with col:
                        chart(fig, 280)

    # ── stock curves ────────────────────────────────────────────────────────
    st.markdown('<div class="sect">Individual holdings against the index</div>',
                unsafe_allow_html=True)
    st.markdown(f'<div class="lede">Growth of ₹100 per stock versus {BENCH}. '
                f'Only names priced across the full window appear, so the lines '
                f'are comparable end to end.</div>', unsafe_allow_html=True)

    hold_now = (df[(~df["is_index"]) & (df["Fund"] == FUND) & (df["Date"] == LATEST)]
                .nlargest(40, "Weight"))
    c1, c2 = st.columns([1, 3])
    with c1:
        picks = st.multiselect("Stocks", hold_now["Company"].tolist(),
                               default=hold_now["Company"].head(5).tolist(),
                               key="stk_pick")
    with c2:
        if picks:
            sc = E.stock_curves(stk_rets, idx_rets, picks, BENCH)
            if sc.empty:
                st.info("None of those names are priced across the whole window.")
            else:
                fig = go.Figure()
                j = 0
                for s, g in sc.groupby("Series"):
                    g = g.sort_values("Date")
                    is_b = s == BENCH
                    fig.add_trace(go.Scatter(
                        x=g["Date"], y=g["value"], mode="lines", name=s,
                        line=dict(color=GOLD if is_b else SERIES[j % len(SERIES)],
                                  width=3.4 if is_b else 2),
                        hovertemplate=f"<b>{s}</b><br>₹%{{y:.1f}}<extra></extra>"))
                    if not is_b:
                        j += 1
                fig.add_hline(y=100, line_dash="dot", line_color="#444")
                fig.update_layout(yaxis_title="Value of ₹100 (₹)")
                chart(fig, 430)

    st.markdown('<div class="sect">Every holding, scored</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">Return over the window, how it did against '
                'the index, and what his active position in it contributed to '
                'alpha. Sorted by contribution, so the names that made and lost '
                'him money are at the two ends.</div>', unsafe_allow_html=True)

    if not SCORE.empty:
        s = SCORE[SCORE["Fund"] == FUND]
        agg = (s.groupby(["Company", "Sector", "Cap"])
                .agg(avg_active=("active_wt", "mean"),
                     contrib=("contrib_bps", "sum"),
                     hits=("verdict", lambda x: (x == "Hit").sum()),
                     bets=("verdict", "size"))
                .reset_index())
        agg["hit_rate"] = 100 * agg["hits"] / agg["bets"]
        cum = (s.groupby("Company")["stock_ret"]
                .apply(lambda x: ((1 + x / 100).prod() - 1) * 100)
                .rename("stock_window_ret").reset_index())
        agg = agg.merge(cum, on="Company", how="left").sort_values(
            "contrib", ascending=False)
        show = agg[["Company", "Sector", "Cap", "avg_active", "stock_window_ret",
                    "contrib", "hit_rate", "bets"]].copy()
        show.columns = ["Company", "Sector", "Cap", "Avg active (pp)",
                        "Stock return, window (%)", "Contribution (bps)",
                        "Hit rate (%)", "Periods held"]
        table(show, height=460, column_config={
            "Avg active (pp)": st.column_config.NumberColumn(format="%+.2f"),
            "Stock return, window (%)": st.column_config.NumberColumn(format="%+.1f"),
            "Contribution (bps)": st.column_config.NumberColumn(format="%+.1f"),
            "Hit rate (%)": st.column_config.ProgressColumn(
                format="%.0f", min_value=0, max_value=100),
        })


# ═════════════════════════════════════════════════════════════════════════════
#  6 — HITS & MISSES
# ═════════════════════════════════════════════════════════════════════════════
with TABS[5]:
    st.markdown('<div class="sect" style="margin-top:4px;">Every call, scored '
                'right or wrong</div>', unsafe_allow_html=True)
    st.markdown('<div class="lede">A bet is a <b>hit</b> when the position and '
                'the outcome agree: overweight a stock that beat the index, or '
                'underweight one that lagged it. Contribution is active weight '
                '× relative return, in basis points of alpha. This is the '
                'scorecard — what he got right, what he missed, and what it '
                'cost.</div>', unsafe_allow_html=True)

    if SCORE.empty:
        st.info("No scored bets for this benchmark.")
    else:
        s = SCORE[SCORE["Fund"] == FUND]
        h = HITS[HITS["Fund"] == FUND]
        hh = h.iloc[0] if len(h) else None

        k = st.columns(6)
        ow = s[s["side"] == "Overweight"]
        uw = s[s["side"] == "Underweight"]
        stats = [
            ("Bets scored", f"{len(s):,}", "position-periods"),
            ("Hit rate", fmt(hh["hit_rate"] if hh is not None else None, "%", 0),
             "share of bets that worked"),
            ("Weighted hit rate", fmt(hh["weighted_hit_rate"] if hh is not None else None, "%", 0),
             "weighted by bet size"),
            ("Net alpha from bets", fmt(s["contrib_bps"].sum(), "", 0, True), "bps"),
            ("From overweights", fmt(ow["contrib_bps"].sum(), "", 0, True),
             f"bps · {100*(ow['verdict']=='Hit').mean():.0f}% hit" if len(ow) else "bps"),
            ("From underweights", fmt(uw["contrib_bps"].sum(), "", 0, True),
             f"bps · {100*(uw['verdict']=='Hit').mean():.0f}% hit" if len(uw) else "bps"),
        ]
        for col, (a, b, c) in zip(k, stats):
            colr = TEXT
            if b.startswith("+"): colr = POS
            elif b.startswith("-"): colr = UW
            col.markdown(f'<div style="background:{SURFACE};border:1px solid {LINE};'
                         f'border-radius:4px;padding:9px 11px;">'
                         f'<div style="font-size:.58rem;letter-spacing:1.2px;'
                         f'color:{MUTED};text-transform:uppercase;">{a}</div>'
                         f'<div style="font-size:1.05rem;font-weight:700;'
                         f'color:{colr};margin-top:2px;">{b}</div>'
                         f'<div style="font-size:.58rem;color:{MUTED};">{c}</div>'
                         f'</div>', unsafe_allow_html=True)

        g1, g2 = st.columns(2)
        with g1:
            st.markdown('<div class="sect">Biggest wins</div>', unsafe_allow_html=True)
            t = (s.groupby(["Company", "side"])["contrib_bps"].sum()
                  .reset_index().nlargest(12, "contrib_bps")
                  .sort_values("contrib_bps"))
            fig = go.Figure(go.Bar(
                x=t["contrib_bps"], y=t["Company"], orientation="h",
                marker_color=POS, text=[f"{v:+.0f}" for v in t["contrib_bps"]],
                textposition="outside", textfont=dict(size=9),
                customdata=t["side"],
                hovertemplate="<b>%{y}</b><br>%{customdata}<br>%{x:+.0f} bps<extra></extra>"))
            fig.update_layout(xaxis_title="Contribution to alpha (bps)",
                              yaxis=dict(tickfont=dict(size=9.5)))
            chart(fig, 380, legend=False)
        with g2:
            st.markdown('<div class="sect">Biggest misses</div>', unsafe_allow_html=True)
            t = (s.groupby(["Company", "side"])["contrib_bps"].sum()
                  .reset_index().nsmallest(12, "contrib_bps")
                  .sort_values("contrib_bps", ascending=False))
            fig = go.Figure(go.Bar(
                x=t["contrib_bps"], y=t["Company"], orientation="h",
                marker_color=UW, text=[f"{v:+.0f}" for v in t["contrib_bps"]],
                textposition="outside", textfont=dict(size=9),
                customdata=t["side"],
                hovertemplate="<b>%{y}</b><br>%{customdata}<br>%{x:+.0f} bps<extra></extra>"))
            fig.update_layout(xaxis_title="Contribution to alpha (bps)",
                              yaxis=dict(tickfont=dict(size=9.5)))
            chart(fig, 380, legend=False)

        st.markdown('<div class="sect">Did he buy before it worked?</div>',
                    unsafe_allow_html=True)
        st.markdown('<div class="lede">Each dot is a position change. Horizontal '
                    'is how much weight he moved, in basis points. Vertical is '
                    'what the stock did the <b>following</b> period, in per cent. '
                    'Top-right and bottom-left are good timing — he added before '
                    'a rise, or cut before a fall. The other two quadrants are '
                    'where it went against him.</div>', unsafe_allow_html=True)

        if not TRADES.empty:
            tr = TRADES[TRADES["Fund"] == FUND]
            if len(tr) < 5:
                st.info("Too few position changes to read a pattern.")
            else:
                cA, cB = st.columns([2.2, 1])
                with cA:
                    fig = go.Figure()
                    fig.add_hline(y=0, line_color="#444")
                    fig.add_vline(x=0, line_color="#444")
                    for lbl, col_ in (("Good", POS), ("Bad", UW)):
                        t = tr[tr["timing"] == lbl]
                        fig.add_trace(go.Scatter(
                            x=t["chg_bps"], y=t["next_ret"], mode="markers",
                            name=f"{lbl} timing",
                            marker=dict(color=col_, size=7, opacity=.75,
                                        line=dict(width=.5, color="#000")),
                            customdata=np.stack([t["Company"], t["action"],
                                                 t["prior_ret"]], -1),
                            hovertemplate=("<b>%{customdata[0]}</b><br>"
                                           "%{customdata[1]} %{x:+.0f} bps<br>"
                                           "Prior period %{customdata[2]:+.1f}%<br>"
                                           "Next period %{y:+.1f}%<extra></extra>")))
                    fig.update_layout(
                        xaxis_title="Weight change he made (bps)",
                        yaxis_title="Stock return the next period (%)")
                    chart(fig, 420)
                with cB:
                    good = 100 * (tr["timing"] == "Good").mean()
                    mom = 100 * (tr["style"] == "Momentum").mean()
                    st.markdown(
                        f'<div class="note"><b>Timing.</b> {good:.0f}% of his '
                        f'{len(tr)} moves were followed by the stock going his '
                        f'way. Coin-flip is 50%.<br><br>'
                        f'<b>Style.</b> {mom:.0f}% of moves went <i>with</i> the '
                        f'prior move — he '
                        f'{"chases strength" if mom>=58 else "buys weakness" if mom<=42 else "is style-neutral"}'
                        f'.<br><br><b>Use it.</b> '
                        f'{"Bring him upgrades and names already working." if mom>=58 else "Bring him de-rated names with a catalyst." if mom<=42 else "Either angle lands; lead with the stronger argument."}'
                        f'</div>', unsafe_allow_html=True)
                    bd = (tr.groupby(["action", "timing"]).size()
                            .unstack(fill_value=0))
                    fig = go.Figure()
                    for lbl, col_ in (("Good", POS), ("Bad", UW)):
                        if lbl in bd:
                            fig.add_trace(go.Bar(x=bd.index, y=bd[lbl], name=lbl,
                                                 marker_color=col_))
                    fig.update_layout(barmode="stack", yaxis_title="Trades (n)",
                                      xaxis_title=None)
                    chart(fig, 240)

        st.markdown('<div class="sect">Peer comparison — who actually calls it '
                    'right</div>', unsafe_allow_html=True)
        hb = HITS.merge(RISK[["Fund", "ann_return", "bench_ann_return",
                              "info_ratio"]], on="Fund", how="left")
        hb["alpha_ann"] = hb["ann_return"] - hb["bench_ann_return"]
        show = hb[["Fund", "bets", "hit_rate", "weighted_hit_rate", "alpha_bps",
                   "alpha_ann", "info_ratio", "best_bps", "worst_bps"]].copy()
        show.columns = ["Fund", "Bets (n)", "Hit rate (%)",
                        "Hit rate, weighted (%)", "Alpha from bets (bps)",
                        "Alpha (% p.a.)", "Info ratio (×)",
                        "Best single bet (bps)", "Worst single bet (bps)"]
        table(show.sort_values("Hit rate, weighted (%)", ascending=False),
              height=440, column_config={
                  "Fund": st.column_config.TextColumn(width=200, pinned=True),
                  "Hit rate (%)": st.column_config.NumberColumn(format="%.1f"),
                  "Hit rate, weighted (%)": st.column_config.ProgressColumn(
                      format="%.0f", min_value=0, max_value=100),
                  "Alpha from bets (bps)": st.column_config.NumberColumn(format="%+.0f"),
                  "Alpha (% p.a.)": st.column_config.NumberColumn(format="%+.2f"),
                  "Info ratio (×)": st.column_config.NumberColumn(format="%+.2f"),
                  "Best single bet (bps)": st.column_config.NumberColumn(format="%+.0f"),
                  "Worst single bet (bps)": st.column_config.NumberColumn(format="%+.0f"),
              })


# ═════════════════════════════════════════════════════════════════════════════
#  7 — SIZE & STYLE
# ═════════════════════════════════════════════════════════════════════════════
with TABS[6]:
    st.markdown('<div class="sect" style="margin-top:4px;">Large, mid and small '
                'cap — where the money actually sits</div>', unsafe_allow_html=True)
    st.markdown('<div class="lede">Each stock is bucketed by index membership: '
                'Nifty 100 and BSE LargeCap are large, the midcap indices are '
                'mid, the smallcap indices are small. Weights are per cent of '
                'portfolio. A manager drifting down the cap curve is reaching '
                'for return and will listen to small and mid ideas.</div>',
                unsafe_allow_html=True)

    capx = E.cap_exposure(df, CAPS)
    ORDER = ["Large", "Mid", "Small", "Unlisted / Other"]
    CAPCOL = {"Large": OW, "Mid": GOLD, "Small": POS, "Unlisted / Other": "#555"}

    c1, c2 = st.columns([1.3, 1])
    with c1:
        st.markdown(f'<div class="sect">{FUND} — cap mix over time</div>',
                    unsafe_allow_html=True)
        t = capx[capx["Fund"] == FUND]
        fig = go.Figure()
        for b in ORDER:
            tb = t[t["Cap"] == b].sort_values("Date")
            if tb.empty:
                continue
            fig.add_trace(go.Scatter(
                x=tb["Date"], y=tb["pct"], name=b, mode="lines",
                stackgroup="one", line=dict(width=.5, color=CAPCOL[b]),
                fillcolor=CAPCOL[b],
                hovertemplate=f"<b>{b}</b><br>%{{y:.1f}}% of book<extra></extra>"))
        fig.update_layout(yaxis_title="% of portfolio weight",
                          yaxis=dict(range=[0, 100]))
        chart(fig, 360)
    with c2:
        st.markdown('<div class="sect">Shift over the window</div>',
                    unsafe_allow_html=True)
        st.markdown('<div class="lede">Change in cap weight from first snapshot '
                    'to last, in percentage points.</div>', unsafe_allow_html=True)
        first = t[t["Date"] == t["Date"].min()].set_index("Cap")["pct"]
        last = t[t["Date"] == t["Date"].max()].set_index("Cap")["pct"]
        delta = (last.reindex(ORDER).fillna(0) - first.reindex(ORDER).fillna(0))
        fig = go.Figure(go.Bar(
            x=delta.values, y=delta.index, orientation="h",
            marker_color=[OW if v > 0 else UW for v in delta.values],
            text=[f"{v:+.1f} pp" for v in delta.values], textposition="outside",
            hovertemplate="<b>%{y}</b><br>%{x:+.2f} pp<extra></extra>"))
        fig.update_layout(xaxis_title="Change in weight (pp)")
        chart(fig, 360, legend=False)

    st.markdown('<div class="sect">Cap mix across every fund, latest snapshot</div>',
                unsafe_allow_html=True)
    cl = capx[capx["Date"] == capx["Date"].max()]
    piv = cl.pivot_table(index="Fund", columns="Cap", values="pct",
                         aggfunc="sum").reindex(columns=ORDER).fillna(0)
    piv = piv.sort_values("Small", ascending=False)
    fig = go.Figure()
    for b in ORDER:
        if b not in piv:
            continue
        fig.add_trace(go.Bar(y=piv.index, x=piv[b], name=b, orientation="h",
                             marker_color=CAPCOL[b],
                             hovertemplate=f"<b>%{{y}}</b><br>{b} %{{x:.1f}}%<extra></extra>"))
    fig.update_layout(barmode="stack", xaxis_title="% of portfolio weight",
                      yaxis=dict(tickfont=dict(size=9.5)))
    chart(fig, max(420, 21 * len(piv) + 110))

    st.markdown('<div class="sect">Did the small and mid bets pay?</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">Alpha contribution by cap bucket, in basis '
                'points, and hit rate within each. This is the direct answer to '
                'whether he should be running down the cap curve at all.</div>',
                unsafe_allow_html=True)
    if not SCORE.empty:
        s = SCORE[SCORE["Fund"] == FUND]
        cap_agg = (s.groupby("Cap")
                    .agg(contrib=("contrib_bps", "sum"),
                         bets=("verdict", "size"),
                         hits=("verdict", lambda x: (x == "Hit").sum()),
                         avg_active=("active_wt", "mean"))
                    .reindex(ORDER).dropna(how="all").reset_index())
        cap_agg["hit_rate"] = 100 * cap_agg["hits"] / cap_agg["bets"]
        cc1, cc2 = st.columns([1, 1])
        with cc1:
            fig = go.Figure(go.Bar(
                x=cap_agg["Cap"], y=cap_agg["contrib"],
                marker_color=[POS if v > 0 else UW for v in cap_agg["contrib"]],
                text=[f"{v:+.0f}" for v in cap_agg["contrib"]],
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>%{y:+.0f} bps<extra></extra>"))
            fig.update_layout(yaxis_title="Alpha contribution (bps)")
            chart(fig, 320, legend=False)
        with cc2:
            show = cap_agg[["Cap", "bets", "hit_rate", "contrib", "avg_active"]].copy()
            show.columns = ["Cap bucket", "Bets (n)", "Hit rate (%)",
                            "Alpha (bps)", "Avg active (pp)"]
            table(show, column_config={
                "Hit rate (%)": st.column_config.ProgressColumn(
                    format="%.0f", min_value=0, max_value=100),
                "Alpha (bps)": st.column_config.NumberColumn(format="%+.0f"),
                "Avg active (pp)": st.column_config.NumberColumn(format="%+.2f"),
            })
            st.markdown(f'<div class="note" style="font-size:.74rem;">'
                        f'Small and mid caps fell harder than large through the '
                        f'March 2026 drawdown — Nifty Midcap 100 was down 17.5% '
                        f'in that month against 11.3% for the Nifty 50. Read a '
                        f'negative small-cap contribution in that light before '
                        f'calling it bad stock picking.</div>',
                        unsafe_allow_html=True)


# ═════════════════════════════════════════════════════════════════════════════
#  8 — POSITIONS
# ═════════════════════════════════════════════════════════════════════════════
with TABS[7]:
    st.markdown('<div class="sect" style="margin-top:4px;">Who owns what</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">The ownership grid across the complex, for '
                'working blocks and finding natural buyers. Figures are per cent '
                'of each fund.</div>', unsafe_allow_html=True)

    q1, q2, q3 = st.columns([2, 1.4, 1.4])
    with q1:
        qs = st.text_input("Search company", placeholder="HDFC, Infosys, Reliance…")
    with q2:
        qsec = st.selectbox("Sector", ["All"] + sorted(
            df[~df["is_index"]]["Sector"].dropna().unique()), key="pos_sec")
    with q3:
        qcap = st.selectbox("Cap", ["All"] + ORDER, key="pos_cap")

    cur = df[(~df["is_index"]) & (df["Date"] == DATE)].copy()
    cur["Cap"] = cur["Company"].map(lambda c: CAPS.get(c, "Unlisted / Other"))
    if qs:
        cur = cur[cur["Company"].str.contains(qs, case=False, na=False)]
    if qsec != "All":
        cur = cur[cur["Sector"] == qsec]
    if qcap != "All":
        cur = cur[cur["Cap"] == qcap]

    if cur.empty:
        st.warning("Nothing matches those filters.")
    else:
        bw = E.bench_weights(df, BENCH, DATE)
        piv = cur.pivot_table(index="Company", columns="Fund", values="Weight",
                              aggfunc="first")
        meta = pd.DataFrame({
            "Holders (n)": piv.notna().sum(axis=1),
            "Avg weight (%)": piv.mean(axis=1),
            "Max weight (%)": piv.max(axis=1),
            "Index weight (%)": [float(bw.get(c, 0.0)) for c in piv.index],
        })
        meta["Avg active (pp)"] = meta["Avg weight (%)"] - meta["Index weight (%)"]
        meta = meta.sort_values("Holders (n)", ascending=False)
        st.markdown(f'<div class="lede">{len(meta)} names.</div>',
                    unsafe_allow_html=True)
        table(meta.reset_index(), height=380, column_config={
            "Company": st.column_config.TextColumn(width=220, pinned=True),
            "Avg weight (%)": st.column_config.NumberColumn(format="%.2f"),
            "Max weight (%)": st.column_config.NumberColumn(format="%.2f"),
            "Index weight (%)": st.column_config.NumberColumn(format="%.2f"),
            "Avg active (pp)": st.column_config.NumberColumn(format="%+.2f"),
        })

        with st.expander("Full fund-by-stock grid (% of fund)"):
            table(piv.reindex(meta.index).round(2).reset_index(), height=480)

    fams = E.fund_families(df)
    if fams:
        st.markdown('<div class="sect">These are not as many funds as they look</div>',
                    unsafe_allow_html=True)
        st.markdown(f'<div class="lede">{sum(len(f) for f in fams)} of the '
                    f'{len(ALL_FUNDS)} funds hold an identical list of names on '
                    f'the latest date, in {len(fams)} groups. They are one '
                    f'strategy wrapped in different unit-linked products, with '
                    f'weights that differ only slightly. One call covers the '
                    f'family — and the same idea should not be logged three '
                    f'times as three independent decisions.</div>',
                    unsafe_allow_html=True)
        for fam in fams:
            aums = [f"{x} ({aum_of(x):,.0f} cr)" if aum_of(x) else x for x in fam]
            st.markdown(
                f'<div style="background:{SURFACE};border:1px solid {LINE};'
                f'border-left:3px solid {GOLD};border-radius:4px;padding:8px 13px;'
                f'margin-bottom:6px;font-size:.78rem;">'
                + " &nbsp;·&nbsp; ".join(aums) + "</div>",
                unsafe_allow_html=True)

    if ETF_MAP:
        st.markdown('<div class="sect">The ETF sleeve</div>',
                    unsafe_allow_html=True)
        st.markdown(f'<div class="lede">What each manager holds in ETFs rather '
                    f'than shares, as a per cent of the fund. This is real '
                    f'bank and technology exposure that a naive read of the '
                    f'holdings file misses entirely — and it is where the '
                    f'desk\'s ICICI Bank position actually lives.</div>',
                    unsafe_allow_html=True)
        e1, e2 = st.columns([1.2, 1])
        with e1:
            ew = ETF_WT.sort_values()
            fig = go.Figure(go.Bar(
                x=ew.values, y=ew.index, orientation="h", marker_color=GOLD,
                text=[f"{v:.1f}%" for v in ew.values], textposition="outside",
                textfont=dict(size=9),
                hovertemplate="<b>%{y}</b><br>%{x:.2f}% in ETFs<extra></extra>"))
            fig.update_layout(xaxis_title="% of fund held in ETFs",
                              yaxis=dict(tickfont=dict(size=9)))
            chart(fig, max(380, 20 * len(ew) + 100), legend=False)
        with e2:
            agg = (ETF_ROWS.groupby("Company")
                   .agg(Funds=("Fund", "nunique"),
                        **{"Avg weight (%)": ("Weight", "mean"),
                           "Max weight (%)": ("Weight", "max")})
                   .reset_index())
            agg["Tracks"] = agg["Company"].map(ETF_MAP)
            agg = agg[["Company", "Tracks", "Funds", "Avg weight (%)",
                       "Max weight (%)"]].sort_values("Funds", ascending=False)
            table(agg, height=380, column_config={
                "Company": st.column_config.TextColumn("ETF", width=250),
                "Avg weight (%)": st.column_config.NumberColumn(format="%.2f"),
                "Max weight (%)": st.column_config.NumberColumn(format="%.2f"),
            })
            if ETF_UNMAPPED:
                st.caption("Not mapped to an underlying index: "
                           + ", ".join(ETF_UNMAPPED))

    st.markdown('<div class="sect">In the index, not in his book</div>',
                unsafe_allow_html=True)
    st.markdown(f'<div class="lede">Names in {BENCH} that <b>{FUND}</b> does not '
                f'own at all, biggest index weight first. Each is an open '
                f'conversation — and the ones his peers do own are the easiest '
                f'place to start.</div>', unsafe_allow_html=True)
    bw = E.bench_weights(df, BENCH, DATE)
    allcur = df[(~df["is_index"]) & (df["Date"] == DATE)]
    his = set(allcur[allcur["Fund"] == FUND]["Company"])
    gap = []
    for c in bw[bw > 0.05].index:
        if c in his:
            continue
        others = allcur[allcur["Company"] == c]
        gap.append({
            "Company": c,
            "Index weight (%)": round(float(bw[c]), 2),
            "Peers holding (n)": int(len(others)),
            "Peer avg weight (%)": round(float(others["Weight"].mean()), 2)
                                   if len(others) else 0.0,
            "Who owns it": ", ".join(others.nlargest(3, "Weight")["Fund"].tolist())
                           or "nobody in the complex",
        })
    if gap:
        table(pd.DataFrame(gap).sort_values("Index weight (%)", ascending=False),
              height=380, column_config={
                  "Company": st.column_config.TextColumn(width=210),
                  "Who owns it": st.column_config.TextColumn(width=330),
                  "Peers holding (n)": st.column_config.NumberColumn(format="%d"),
              })
    else:
        st.success(f"{FUND} owns every material name in {BENCH}.")


# ═════════════════════════════════════════════════════════════════════════════
#  9 — RISK METRICS
# ═════════════════════════════════════════════════════════════════════════════
with TABS[8]:
    st.markdown('<div class="sect" style="margin-top:4px;">Risk-adjusted '
                'performance</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="lede">The four standard measures, annualised, '
                f'computed on holdings-based returns over '
                f'{pd.Timestamp(FIRST).strftime("%b %Y")}–'
                f'{pd.Timestamp(LATEST).strftime("%b %Y")} against {BENCH}, with '
                f'a risk-free rate of {E.RISK_FREE_ANNUAL}% per year.</div>',
                unsafe_allow_html=True)

    defs = [
        ("Sharpe ratio", "(Return − Risk-free) ÷ Volatility",
         "Return per unit of total risk. Unitless. Higher is better; below zero "
         "means cash beat the fund."),
        ("Treynor ratio", "(Return − Risk-free) ÷ Beta",
         "Return per unit of market risk, in % per year. Rewards a manager who "
         "gets return without leaning on beta."),
        ("Jensen's alpha", "Return − [Risk-free + Beta × (Index − Risk-free)]",
         "What he added beyond what his beta alone would have delivered, in % "
         "per year. The cleanest read on skill."),
        ("Information ratio", "(Return − Index) ÷ Tracking error",
         "Alpha per unit of active risk. Unitless. Above 0.5 is good, above 1.0 "
         "is rare over a full cycle."),
    ]
    dc = st.columns(4)
    for col, (nm, formula, what) in zip(dc, defs):
        col.markdown(
            f'<div style="background:{SURFACE};border:1px solid {LINE};'
            f'border-top:2px solid {GOLD};border-radius:4px;padding:11px 13px;'
            f'height:100%;">'
            f'<div style="font-size:.78rem;font-weight:700;color:{GOLD};">{nm}</div>'
            f'<div style="font-size:.66rem;color:{TEXT};margin:5px 0;'
            f'font-family:monospace;">{formula}</div>'
            f'<div style="font-size:.68rem;color:{MUTED};line-height:1.45;">{what}</div>'
            f'</div>', unsafe_allow_html=True)

    rr = RISK[RISK["Fund"] == FUND]
    if len(rr):
        r = rr.iloc[0]
        st.markdown(f'<div class="sect">{FUND}</div>', unsafe_allow_html=True)
        k = st.columns(8)
        vals = [
            ("Sharpe", fmt(r["sharpe"], "×", 2, True), "per unit total risk"),
            ("Treynor", fmt(r["treynor"], "%", 2, True), "% p.a. per unit beta"),
            ("Jensen α", fmt(r["jensen_alpha"], "%", 2, True), "% per year"),
            ("Info ratio", fmt(r["info_ratio"], "×", 2, True), "per unit active risk"),
            ("Beta", fmt(r["beta"], "×", 2), "vs index"),
            ("Volatility", fmt(r["volatility"], "%", 1), "% p.a. std dev"),
            ("Tracking error", fmt(r["tracking_error"], "%", 1), "% p.a."),
            ("₹100 became", fmt(r["growth_of_100"], "", 1),
             f"₹ · index {r['bench_growth_of_100']:.1f}"),
        ]
        for col, (a, b, c) in zip(k, vals):
            colr = TEXT
            if b.startswith("+"): colr = POS
            elif b.startswith("-"): colr = UW
            col.markdown(f'<div style="background:{SURFACE};border:1px solid {LINE};'
                         f'border-radius:4px;padding:9px 10px;">'
                         f'<div style="font-size:.57rem;letter-spacing:1.1px;'
                         f'color:{MUTED};text-transform:uppercase;">{a}</div>'
                         f'<div style="font-size:1.02rem;font-weight:700;'
                         f'color:{colr};margin-top:2px;">{b}</div>'
                         f'<div style="font-size:.56rem;color:{MUTED};">{c}</div>'
                         f'</div>', unsafe_allow_html=True)

    st.markdown('<div class="sect">All funds ranked</div>', unsafe_allow_html=True)
    metric = st.selectbox("Rank by", ["info_ratio", "jensen_alpha", "sharpe",
                                      "treynor", "ann_return", "volatility",
                                      "beta", "tracking_error"],
                          format_func=lambda x: {
                              "info_ratio": "Information ratio (×)",
                              "jensen_alpha": "Jensen's alpha (% p.a.)",
                              "sharpe": "Sharpe ratio (×)",
                              "treynor": "Treynor ratio (% p.a.)",
                              "ann_return": "Annualised return (%)",
                              "volatility": "Volatility (% p.a.)",
                              "beta": "Beta (×)",
                              "tracking_error": "Tracking error (% p.a.)"}[x])

    rk = RISK.sort_values(metric, ascending=False)
    fig = go.Figure(go.Bar(
        x=rk[metric], y=rk["Fund"], orientation="h",
        marker_color=[POS if v > 0 else UW for v in rk[metric]],
        text=[f"{v:+.2f}" for v in rk[metric]], textposition="outside",
        textfont=dict(size=9),
        hovertemplate="<b>%{y}</b><br>%{x:+.3f}<extra></extra>"))
    fig.update_layout(xaxis_title=metric.replace("_", " ").title(),
                      yaxis=dict(tickfont=dict(size=9.5), autorange="reversed"))
    chart(fig, max(440, 21 * len(rk) + 110), legend=False)

    show = RISK[["Fund", "months", "cum_return", "bench_cum_return",
                 "ann_return", "volatility", "beta", "sharpe", "treynor",
                 "jensen_alpha", "info_ratio", "tracking_error",
                 "growth_of_100", "avg_coverage"]].copy()
    show.columns = ["Fund", "Months (n)", "Window return (%)",
                    "Index return (%)", "Annualised (%)", "Volatility (% p.a.)",
                    "Beta (×)", "Sharpe (×)", "Treynor (% p.a.)",
                    "Jensen α (% p.a.)", "Info ratio (×)",
                    "Tracking error (% p.a.)", "₹100 became (₹)",
                    "Holdings priced (%)"]
    table(show.sort_values("Info ratio (×)", ascending=False), height=520,
          column_config={
              "Fund": st.column_config.TextColumn(width=200, pinned=True),
              "Window return (%)": st.column_config.NumberColumn(format="%+.2f"),
              "Index return (%)": st.column_config.NumberColumn(format="%+.2f"),
              "Annualised (%)": st.column_config.NumberColumn(format="%+.2f"),
              "Volatility (% p.a.)": st.column_config.NumberColumn(format="%.1f"),
              "Beta (×)": st.column_config.NumberColumn(format="%.2f"),
              "Sharpe (×)": st.column_config.NumberColumn(format="%+.2f"),
              "Treynor (% p.a.)": st.column_config.NumberColumn(format="%+.2f"),
              "Jensen α (% p.a.)": st.column_config.NumberColumn(format="%+.2f"),
              "Info ratio (×)": st.column_config.NumberColumn(format="%+.2f"),
              "Tracking error (% p.a.)": st.column_config.NumberColumn(format="%.1f"),
              "₹100 became (₹)": st.column_config.NumberColumn(format="%.1f"),
              "Holdings priced (%)": st.column_config.ProgressColumn(
                  format="%.0f", min_value=0, max_value=100),
          })

    st.markdown('<div class="sect">Risk against return</div>', unsafe_allow_html=True)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=RISK["volatility"], y=RISK["ann_return"], mode="markers+text",
        text=[f.replace(" Fund", "").replace("Pension ", "P.") for f in RISK["Fund"]],
        textposition="top center", textfont=dict(size=8.5, color=MUTED),
        marker=dict(size=12, color=RISK["info_ratio"],
                    colorscale=[[0, UW], [.5, "#555"], [1, OW]], cmid=0,
                    line=dict(color=GOLD_DIM, width=1),
                    colorbar=dict(title=dict(text="Info<br>ratio", font=dict(size=9)),
                                  thickness=9, len=.7, tickfont=dict(size=9))),
        customdata=np.stack([RISK["Fund"], RISK["sharpe"], RISK["beta"],
                             RISK["jensen_alpha"]], -1),
        hovertemplate=("<b>%{customdata[0]}</b><br>Volatility %{x:.1f}% p.a.<br>"
                       "Return %{y:+.2f}% p.a.<br>Sharpe %{customdata[1]:+.2f}<br>"
                       "Beta %{customdata[2]:.2f}<br>"
                       "Jensen α %{customdata[3]:+.2f}%<extra></extra>"),
        showlegend=False))
    if RISK["bench_volatility"].notna().any():
        fig.add_trace(go.Scatter(
            x=[RISK["bench_volatility"].iloc[0]],
            y=[RISK["bench_ann_return"].iloc[0]],
            mode="markers+text", text=[BENCH], textposition="bottom center",
            textfont=dict(size=10, color=GOLD),
            marker=dict(size=17, color=GOLD, symbol="diamond"),
            hovertemplate=f"<b>{BENCH}</b><br>Volatility %{{x:.1f}}%<br>"
                          f"Return %{{y:+.2f}}%<extra></extra>",
            showlegend=False))
    fig.update_layout(xaxis_title="Volatility (% per year)",
                      yaxis_title="Annualised return (% per year)")
    chart(fig, 480, legend=False)


# ═════════════════════════════════════════════════════════════════════════════
#  10 — METHOD & SOURCES
# ═════════════════════════════════════════════════════════════════════════════
with TABS[9]:
    st.markdown('<div class="sect" style="margin-top:4px;">How the numbers are '
                'built</div>', unsafe_allow_html=True)

    st.markdown(f"""<div class="note">
    <b>The problem.</b> The holdings file carries weights, not prices. Without
    returns there is no way to say whether a manager's bet worked.<br><br>

    <b>The way round it.</b> In a market-cap weighted index that is not being
    rebalanced, a constituent's weight only moves because its price moved
    relative to the index:<br>
    <code style="color:{GOLD};">w(t+1) / w(t) = (1 + stock return) / (1 + index return)</code><br>
    So the weight ratio <i>is</i> the stock's relative return.<br><br>

    <b>Why we trust it here.</b> For every stock in both NIFTY 50 and NIFTY 100,
    the ratio of the two weight-ratios should be one constant. On this file it
    is, to a coefficient of variation of <b>0.54%–0.75%</b> in every period.
    These are genuine market-cap weights behaving exactly as the identity
    predicts.<br><br>

    <b>Pinning the chain.</b> One published return series anchors everything.
    NIFTY NEXT 50 and the midcap indices share no constituents with NIFTY 50,
    so they are pinned through NIFTY 100 and NIFTY 500, which overlap both.
    The sanity check passes: in March 2026 the Nifty 50 fell 11.3%, Next 50
    16.4%, Midcap 100 17.5% — small caps falling harder, as they do.<br><br>

    <b>Then.</b> Stock returns give fund returns from the weights, active
    weight × relative return gives each bet's contribution in basis points,
    and the rest follows.
    </div>""", unsafe_allow_html=True)

    if ETF_MAP:
        st.markdown('<div class="sect">ETF look-through</div>',
                    unsafe_allow_html=True)
        st.markdown(f"""<div class="note">
        <b>The problem.</b> These funds hold {ETF_WT.mean():.1f}% of the book on
        average in {len(ETF_MAP)} banking and technology ETFs. As single line
        items each is a large position in a security no index contains: it
        reads as an off-benchmark overweight, no return can be derived for it,
        and the bank exposure it represents is invisible to the sector
        numbers.<br><br>
        <b>The treatment.</b> Each ETF is replaced by the index it tracks,
        scaled to the position. A 3% holding in a Nifty Bank ETF becomes 3%
        spread across the Nifty Bank constituents at their index weights.
        Where a fund owns a stock both directly and inside an ETF the weights
        are added, which is the true exposure.<br><br>
        <b>What it fixes.</b> Portfolio weights are unchanged to six decimal
        places. Active share falls about 5–6 points to its honest level, the
        share of the book we can price rises from <b>82% to 93%</b>, and
        ICICI Bank goes from held by nobody to held by 22 of
        {len(ALL_FUNDS)} funds at roughly 3.3%.<br><br>
        <b>The approximation.</b> The file has no Nifty Private Bank index, and
        BSE Top 10 Banks is not quite Nifty Bank, so both are mapped to Nifty
        Bank as the closest available proxy. Both are bank baskets dominated by
        the same few names, so the sector and stock conclusions hold; treat the
        last decimal with care.
        </div>""", unsafe_allow_html=True)

    st.markdown('<div class="sect">What to be careful about</div>',
                unsafe_allow_html=True)
    st.markdown(f"""<div class="note" style="border-left-color:{UW};">
    <b>1. The window stops one month early.</b> Holdings end
    {pd.Timestamp(LATEST).strftime('%d %b %Y')}. The Nifty 50 then rose
    <b>+13.4%</b> in November 2026. Every derived return here excludes that;
    the trailing 1-year NAV figures include it. That is the whole reason the
    two disagree in sign.<br><br>

    <b>2. Returns are derived, not measured.</b> Good enough to rank and
    attribute bets. Not an official performance record — don't quote them as
    one.<br><br>

    <b>3. Coverage is 78%–93% of portfolio weight.</b> Unlisted, newly listed
    and off-index names carry no derivable return. The “Holdings priced”
    column shows this per fund; returns are renormalised over covered weight.<br><br>

    <b>4. Two gaps span two months.</b> Dec 2025→Feb 2026 and Aug→Oct 2026.
    Annualisation accounts for the real month count, but monthly attribution in
    those windows is coarser.<br><br>

    <b>5. Most sector indices carry only three snapshots.</b> Broad indices
    carry nine. Pick a sector benchmark and curves shorten accordingly.<br><br>

    <b>6. NAV and AUM are single-point estimates.</b> Treat them as indicative
    until a proper NAV history is loaded.
    </div>""", unsafe_allow_html=True)

    st.markdown('<div class="sect">Sources</div>', unsafe_allow_html=True)
    src = pd.DataFrame([
        ["Fund holdings, index constituent weights", "icici_data.csv",
         "Client export", f"{len(FUND_DATES)} monthly snapshots, "
         f"{pd.Timestamp(FIRST).strftime('%b %Y')}–{pd.Timestamp(LATEST).strftime('%b %Y')}"],
        ["NIFTY 50 monthly returns (the anchor)", "chartmine.ai/seasonality/nifty-50",
         "Web", "Close-to-close monthly % change, 2025 and 2026"],
        ["Nifty 50 index levels, cross-check", "investing.com, 5paisa.com",
         "Web", "30 Oct 2026 close 23,053 · 30 Nov 2026 close 26,151 (+13.4%)"],
        ["Risk-free rate", "RBI treasury bill auction results (rbi.org.in)",
         "Web", f"91-day cut-offs ran ~5.2%–5.9%; {E.RISK_FREE_ANNUAL}% used"],
        ["Policy rate context", "RBI national summary data", "Web",
         "Repo 5.50%, Nov 2026"],
        ["Fund NAV, AUM, trailing returns", "PolicyBazaar, Morningstar India",
         "Web", "As at Nov 2026; trailing 1Y includes the Nov rally"],
        ["All derived returns and attribution", "engine.py", "Computed",
         "Index-weight drift method, validated as described above"],
    ], columns=["What", "Source", "Type", "Detail"])
    table(src, column_config={
        "What": st.column_config.TextColumn(width=280),
        "Source": st.column_config.TextColumn(width=300),
        "Type": st.column_config.TextColumn(width=90),
        "Detail": st.column_config.TextColumn(width=420),
    })

    st.markdown('<div class="sect">Continuity check on the latest snapshot</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">A real book keeps most of its names month '
                'to month. Where retention is low the snapshot is usually a '
                'restatement, a merger or an export problem rather than '
                'trading — and left unchecked it looks like enormous turnover '
                'and sends the desk to call that manager first. Flagged funds '
                'stay visible but are pushed down the target ranking.</div>',
                unsafe_allow_html=True)
    cont = E.holdings_continuity(df)
    if not cont.empty:
        cc = cont.copy()
        cc["prev_date"] = [pd.Timestamp(x).strftime("%b %Y") for x in cc["prev_date"]]
        cc = cc[["Fund", "prev_date", "months_gap", "n_prev", "n_now",
                 "retained", "retention_pct", "turnover_bps_per_month", "flag"]]
        cc.columns = ["Fund", "Compared with", "Gap (months)", "Names before",
                      "Names now", "Retained", "Retention (%)",
                      "Turnover (bps/month)", "Flag"]
        table(cc.sort_values("Retention (%)"), height=400, column_config={
            "Fund": st.column_config.TextColumn(width=200),
            "Retention (%)": st.column_config.ProgressColumn(
                format="%.0f", min_value=0, max_value=100),
            "Turnover (bps/month)": st.column_config.NumberColumn(format="%.0f"),
            "Flag": st.column_config.TextColumn(width=260),
        })

    st.markdown('<div class="sect">Data coverage check</div>',
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="lede">Snapshot dates and how many funds '
                    'reported on each.</div>', unsafe_allow_html=True)
        d = (df[~df["is_index"]].groupby("Date")
             .agg(Funds=("Fund", "nunique"), Rows=("Weight", "size"),
                  Stocks=("Company", "nunique")).reset_index())
        d["Date"] = [pd.Timestamp(x).strftime("%d %b %Y") for x in d["Date"]]
        table(d)
    with c2:
        st.markdown('<div class="lede">Benchmark indices in the file and how '
                    'many snapshots each has. Nine is the full run.</div>',
                    unsafe_allow_html=True)
        b = (df[df["is_index"]].groupby("Fund")
             .agg(Snapshots=("Date", "nunique"),
                  Constituents=("Company", "nunique")).reset_index()
             .rename(columns={"Fund": "Index"})
             .sort_values(["Snapshots", "Constituents"], ascending=False))
        table(b, height=400)

    st.caption("PL Alpha Radar · built for the Prabhudas Lilladher institutional "
               "sales desk · derived analytics, not an official performance record")
