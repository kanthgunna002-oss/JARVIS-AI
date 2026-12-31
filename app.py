from groww_client import GrowwClient
# -*- coding: utf-8 -*-
import asyncio
import os
import sqlite3
import psycopg
from psycopg.rows import dict_row
from pathlib import Path
from datetime import datetime
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import edge_tts
from streamlit_autorefresh import st_autorefresh

from market_data import get_market_data, MARKETS
from indicators import calculate_indicators
from signals import generate_signal
from news_sources import get_market_news


# ==========================================
# JARVIS PAPER TRADE DATABASE
# Local: SQLite | Render: Neon PostgreSQL
# ==========================================
PAPER_DB_PATH = Path(__file__).resolve().parent / "jarvis_paper_trades.db"
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()


def get_paper_db_connection():
    if DATABASE_URL:
        return psycopg.connect(DATABASE_URL, row_factory=dict_row), True

    conn = sqlite3.connect(PAPER_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn, False


def init_paper_trade_db():
    conn, use_postgres = get_paper_db_connection()
    try:
        if use_postgres:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS paper_trades (
                    id BIGSERIAL PRIMARY KEY,
                    trade_key TEXT NOT NULL UNIQUE,
                    market TEXT NOT NULL,
                    side TEXT NOT NULL,
                    entry DOUBLE PRECISION NOT NULL,
                    "exit" DOUBLE PRECISION,
                    pnl_points DOUBLE PRECISION,
                    status TEXT NOT NULL,
                    candle TEXT,
                    created_at TEXT NOT NULL
                )
            """)
        else:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS paper_trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trade_key TEXT NOT NULL UNIQUE,
                    market TEXT NOT NULL,
                    side TEXT NOT NULL,
                    entry REAL NOT NULL,
                    "exit" REAL,
                    pnl_points REAL,
                    status TEXT NOT NULL,
                    candle TEXT,
                    created_at TEXT NOT NULL
                )
            """)
        conn.commit()
    finally:
        conn.close()


def save_paper_trade(trade):
    trade_key = "|".join([
        str(trade["market"]),
        str(trade["side"]),
        f'{float(trade["entry"]):.8f}',
        str(trade["status"]),
        str(trade["candle"]),
    ])

    created_at = (
        trade.get("created_at")
        or datetime.now().astimezone().isoformat(timespec="seconds")
    )

    conn, use_postgres = get_paper_db_connection()
    try:
        if use_postgres:
            cursor = conn.execute("""
                INSERT INTO paper_trades
                (trade_key, market, side, entry, "exit", pnl_points,
                 status, candle, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (trade_key) DO NOTHING
            """, (
                trade_key,
                trade["market"],
                trade["side"],
                float(trade["entry"]),
                trade["exit"],
                trade["pnl_points"],
                trade["status"],
                str(trade["candle"]),
                created_at,
            ))
        else:
            cursor = conn.execute("""
                INSERT OR IGNORE INTO paper_trades
                (trade_key, market, side, entry, "exit", pnl_points,
                 status, candle, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trade_key,
                trade["market"],
                trade["side"],
                float(trade["entry"]),
                trade["exit"],
                trade["pnl_points"],
                trade["status"],
                str(trade["candle"]),
                created_at,
            ))

        conn.commit()
        return cursor.rowcount == 1
    finally:
        conn.close()


def load_paper_trade_history():
    conn, use_postgres = get_paper_db_connection()
    try:
        rows = conn.execute("""
            SELECT market, side, entry, "exit", pnl_points,
                   status, candle, created_at
            FROM paper_trades
            ORDER BY id ASC
        """).fetchall()

        return [dict(row) for row in rows]
    finally:
        conn.close()


init_paper_trade_db()


# ==========================================
# PAGE SETTINGS
# ==========================================
st.set_page_config(
    page_title="JARVIS AI Trading Terminal",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Compact terminal styling
st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp {
    background: radial-gradient(circle at 12% 0%, rgba(14,116,144,.15), transparent 28%),
                linear-gradient(135deg,#070d18 0%,#0b1220 55%,#101827 100%);
    color: #e5edf7;
}
[data-testid="stHeader"] { background: rgba(7,13,24,.82); }
.block-container { max-width: 1900px !important; padding: .65rem 1rem 1.4rem !important; }
h1 { color:#e6f7ff !important; font-size:1.8rem !important; margin:0 0 .1rem 0 !important; }
h2,h3 { color:#d9e8f7 !important; }
p,label,[data-testid="stCaptionContainer"] { color:#a9bbcf; }
[data-testid="stMetric"] {
    background:linear-gradient(145deg,rgba(20,42,70,.96),rgba(13,24,40,.96));
    border:1px solid #29445f; border-radius:10px; padding:8px 10px; min-height:78px;
}
[data-testid="stMetricLabel"] { color:#9fb5cb !important; font-size:.72rem !important; }
[data-testid="stMetricValue"] { color:#e0f2fe !important; font-size:1.15rem !important; font-weight:800 !important; }
[data-testid="stVerticalBlockBorderWrapper"] {
    background:rgba(15,27,43,.72); border:1px solid #263d55 !important; border-radius:12px !important;
}
[data-testid="stSidebar"] { background:linear-gradient(180deg,#0b1524,#101d2e); border-right:1px solid #243b53; }
[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3 { color:#7dd3fc !important; }
.stButton > button {
    width:100%; border:1px solid #1685b5; border-radius:9px; color:#f0f9ff;
    background:linear-gradient(100deg,#075985,#1d4ed8); font-weight:750; min-height:2.25rem;
}
.stButton > button:hover { border-color:#7dd3fc; color:white; }
.js-plotly-plot { border:1px solid #263d55; border-radius:10px; background:rgba(10,18,31,.75); }
hr { border-color:#263d55 !important; }
div[data-testid="stAudio"] { border:1px solid #29445f; border-radius:10px; }
footer { visibility:hidden; }
.small-muted { color:#94a3b8; font-size:.76rem; }
.terminal-title { color:#7dd3fc; font-weight:850; letter-spacing:.12em; font-size:.72rem; }
</style>
""", unsafe_allow_html=True)

# GLOBAL COMPACT UI - 20 PERCENT
st.markdown("""
<style>
html { font-size: 88% !important; }

/* JARVIS EXTRA COMPACT SPACING */

/* REDUCE GAP BELOW BUY SELL SIGNAL */

/* TIGHT SIGNAL CARD BOTTOM */
[data-testid="stVerticalBlockBorderWrapper"] {
    padding-bottom: 0 !important;
}
[data-testid="stVerticalBlock"] {
    gap: 0.10rem !important;
}

.stMarkdown h3 {
    margin-top: 0.10rem !important;
    margin-bottom: 0.05rem !important;
    line-height: 1.05 !important;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    padding-bottom: 0.10rem !important;
}
[data-testid="stVerticalBlock"] {
    gap: 0.20rem !important;
}

[data-testid="stVerticalBlock"] {
    gap: 0.35rem !important;
}
[data-testid="stHorizontalBlock"] {
    gap: 0.45rem !important;
}
[data-testid="stElementContainer"] {
    margin-bottom: 0 !important;
}
[data-testid="stMetric"] {
    padding: 5px 7px !important;
    min-height: 58px !important;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    padding: 0.45rem !important;
}
.block-container {
    padding-top: 0 !important;
    padding-bottom: 0 !important;
}


.stApp { zoom: 1; }

.block-container {
    padding-top: 0.8rem !important;
    padding-bottom: 0rem !important;
    padding-left: 1rem !important;
    padding-right: 1rem !important;
    max-width: 100% !important;
}

h1 { font-size: 1.65rem !important; }
h2 { font-size: 1.40rem !important; }
h3 { font-size: 1.18rem !important; }

p, label, .stMarkdown, .stCaption,
[data-testid="stMetricLabel"],
[data-testid="stMetricValue"],
[data-testid="stMetricDelta"] {
    font-size: 0.82rem !important;
}

[data-testid="stMetric"] {
    padding: 0.35rem !important;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    padding: 0.55rem !important;
}

.stButton button {
    min-height: 2rem !important;
    padding: 0.25rem 0.65rem !important;
    font-size: 0.82rem !important;
}

[data-testid="stDataFrame"],
[data-testid="stTable"] {
    font-size: 0.78rem !important;
}

[data-testid="stVerticalBlock"] {
    gap: 0.65rem !important;
}

[data-testid="stPlotlyChart"] {
    margin-top: -0.25rem !important;
    margin-bottom: -0.25rem !important;
}

hr {
    margin-top: 0.45rem !important;
    margin-bottom: 0.45rem !important;
}

/* JARVIS FINAL SCREEN SPACE FIX */
html { font-size: 88% !important; }

[data-testid="stVerticalBlock"] {
    gap: 0.12rem !important;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    padding: 0.15rem !important;
    padding-bottom: 0.05rem !important;
}

[data-testid="stMetric"] {
    min-height: 42px !important;
    padding: 0.18rem 0.30rem !important;
}

[data-testid="stElementContainer"] {
    margin-bottom: 0 !important;
}

hr {
    margin-top: 0.15rem !important;
    margin-bottom: 0.15rem !important;
}


/* JARVIS SIDEBAR WHITE BOX TEXT VISIBILITY */
[data-testid="stSidebar"] [data-baseweb="select"] *,
[data-testid="stSidebar"] [data-baseweb="input"] input,
[data-testid="stSidebar"] input {
    color: #111827 !important;
    -webkit-text-fill-color: #111827 !important;
}

[data-testid="stSidebar"] [data-baseweb="select"] > div,
[data-testid="stSidebar"] [data-baseweb="input"] > div {
    background-color: #ffffff !important;
}

/* JARVIS COLORFUL SIDEBAR TEXT FIX */
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] div[class*="singleValue"],
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] span {
    color: #075985 !important;
    -webkit-text-fill-color: #075985 !important;
    font-weight: 800 !important;
}

[data-testid="stSidebar"] [data-testid="stNumberInput"] input {
    color: #075985 !important;
    -webkit-text-fill-color: #075985 !important;
    font-weight: 800 !important;
    background-color: #ffffff !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] label,
[data-testid="stSidebar"] [data-testid="stNumberInput"] label {
    color: #38BDF8 !important;
    font-weight: 800 !important;
}
</style>
""", unsafe_allow_html=True)


# Yahoo source is polled every 15 seconds; it is not tick-by-tick streaming.
st_autorefresh(interval=15 * 1000, key="jarvis_auto_refresh")


# ==========================================
# HEADER
# ==========================================
head_left, head_right = st.columns([3, 1])

with head_left:
    st.title("🤖 JARVIS AI TRADING TERMINAL")
    st.caption("NIFTY 50  •  BANK NIFTY  •  SENSEX  |  TECHNICAL MARKET INTELLIGENCE")

with head_right:
    st.markdown(
        "<div style='text-align:right;padding-top:12px;color:#34d399;font-weight:800'>PAPER ANALYSIS MODE</div>",
        unsafe_allow_html=True
    )

st.warning("ANALYSIS MODE ONLY — No real Buy/Sell orders will be placed.")


# ==========================================
# SIDEBAR CONTROLS
# ==========================================
st.sidebar.header("🤖 JARVIS CONTROLS")

selected_market = st.sidebar.selectbox(
    "Select Your Market",
    list(MARKETS.keys())
)

selected_symbol = MARKETS[selected_market]

st.sidebar.selectbox(
    "Chart Timeframe",
    ["5 Minutes (Yahoo data)"],
    disabled=True
)

refresh = st.sidebar.button("🔄 Refresh Market Data")


with st.sidebar.expander("MACD SETTINGS", expanded=True):

    macd_fast = st.sidebar.number_input(
        "Fast Length",
        min_value=2,
        max_value=50,
        value=12,
        step=1,
        key="macd_fast"
    )

    macd_slow = st.sidebar.number_input(
        "Slow Length",
        min_value=3,
        max_value=100,
        value=26,
        step=1,
        key="macd_slow"
    )

    macd_signal_period = st.sidebar.number_input(
        "Signal Smoothing",
        min_value=2,
        max_value=50,
        value=9,
        step=1,
        key="macd_signal"
    )

    st.caption("Source: Close | Oscillator MA: EMA | Signal MA: EMA")

    if macd_fast >= macd_slow:
        st.warning("Fast Length should be smaller than Slow Length.")


# ==========================================
# TELUGU FEMALE VOICE TEST
# ==========================================
with st.sidebar.expander("VOICE ALERT TEST"):

    if st.button("Test Telugu Female Voice", key="sidebar_voice_test"):

        try:

            async def _voice_test():

                comm = edge_tts.Communicate(
                    "\u0C08\u0C26\u0C3F \u0C1C\u0C3E\u0C30\u0C4D\u0C35\u0C3F\u0C38\u0C4D \u0C24\u0C46\u0C32\u0C41\u0C17\u0C41 \u0C35\u0C3E\u0C2F\u0C3F\u0C38\u0C4D \u0C2A\u0C30\u0C40\u0C15\u0C4D\u0C37. \u0C2E\u0C40 \u0C1F\u0C4D\u0C30\u0C47\u0C21\u0C3F\u0C02\u0C17\u0C4D \u0C28\u0C3F\u0C30\u0C4D\u0C23\u0C2F\u0C3E\u0C32\u0C28\u0C41 \u0C1C\u0C3E\u0C17\u0C4D\u0C30\u0C24\u0C4D\u0C24\u0C17\u0C3E \u0C2A\u0C30\u0C3F\u0C36\u0C40\u0C32\u0C3F\u0C02\u0C1A\u0C02\u0C21\u0C3F.",
                    voice="te-IN-ShrutiNeural",
                    rate="-5%",
                    volume="+0%",
                    pitch="+0Hz"
                )

                parts = []

                async for chunk in comm.stream():

                    if chunk["type"] == "audio":
                        parts.append(chunk["data"])

                return b"".join(parts)

            audio = asyncio.run(_voice_test())

            if audio:
                st.audio(
                    audio,
                    format="audio/mp3",
                    autoplay=False
                )
            else:
                st.error("Voice audio could not be generated.")

        except Exception as exc:
            st.error(f"Voice Test Error: {exc}")


# ==========================================
# SESSION STATE
# ==========================================
if "jarvis_market_states" not in st.session_state:
    st.session_state.jarvis_market_states = {}

if selected_symbol not in st.session_state.jarvis_market_states:
    st.session_state.jarvis_market_states[selected_symbol] = {
        "setup": None,
        "last_signal": None
    }

market_state = st.session_state.jarvis_market_states[selected_symbol]

# JARVIS MULTI-MARKET SIGNAL HISTORY
if "jarvis_signal_history" not in st.session_state:
    st.session_state.jarvis_signal_history = []

# JARVIS PAPER TRADE P/L HISTORY
if "jarvis_paper_trade_history" not in st.session_state:
    st.session_state.jarvis_paper_trade_history = load_paper_trade_history()

if "jarvis_last_market_signals" not in st.session_state:
    st.session_state.jarvis_last_market_signals = {}



# ==========================================
# GROWW READ-ONLY CONNECTION
# ==========================================
if "groww_client" not in st.session_state:
    st.session_state.groww_client = GrowwClient()

if "groww_connection" not in st.session_state:
    st.session_state.groww_connection = (
        st.session_state.groww_client.test_connection()
    )

groww_client = st.session_state.groww_client
groww_connection = st.session_state.groww_connection


# ==========================================
# HELPERS
# ==========================================
async def create_telugu_voice(message):

    communicate = edge_tts.Communicate(
        message,
        voice="te-IN-ShrutiNeural",
        rate="-5%",
        volume="+0%",
        pitch="+0Hz"
    )

    audio_parts = []

    async for chunk in communicate.stream():

        if chunk["type"] == "audio":
            audio_parts.append(chunk["data"])

    return b"".join(audio_parts)


def generate_voice(message):
    return asyncio.run(create_telugu_voice(message))


def safe_float(value):

    try:
        result = float(value)
        return None if pd.isna(result) else result

    except (TypeError, ValueError):
        return None


def get_signal_side(signal):

    if signal in ("BUY", "STRONG BUY"):
        return "BUY"

    if signal in ("SELL", "STRONG SELL"):
        return "SELL"

    return None


@st.cache_data(ttl=15, show_spinner=False)
def load_market_data(symbol):

    raw_data = get_market_data(symbol)

    if raw_data is None or raw_data.empty:
        return pd.DataFrame()

    return calculate_indicators(raw_data)


@st.cache_data(ttl=300, show_spinner=False)
def load_market_news():
    return get_market_news(hours=24, limit=20)


if refresh:
    st.cache_data.clear()


# ==========================================
# MAIN DATA + INDICATORS
# ==========================================
try:

    with st.spinner("JARVIS is collecting market data..."):
        df = load_market_data(selected_symbol)

    if df is None or df.empty:
        st.error("Market data is not available.")
        st.stop()

    required_columns = [
        "Open",
        "High",
        "Low",
        "Close",
        "Volume",
        "EMA_9",
        "EMA_21",
        "RSI",
        "MACD",
        "MACD_Signal",
        "ATR",
        "VWAP"
    ]

    missing = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing:
        st.error("Missing indicators: " + ", ".join(missing))
        st.stop()

    if len(df) < 35:
        st.warning("Not enough candles for reliable indicator calculations.")
        st.stop()


    # ======================================
    # MACD SETTINGS CALCULATION
    # ======================================
    if macd_fast < macd_slow:

        close_series = pd.to_numeric(
            df["Close"],
            errors="coerce"
        )

        fast_ema = close_series.ewm(
            span=int(macd_fast),
            adjust=False
        ).mean()

        slow_ema = close_series.ewm(
            span=int(macd_slow),
            adjust=False
        ).mean()

        df["MACD"] = fast_ema - slow_ema

        df["MACD_Signal"] = df["MACD"].ewm(
            span=int(macd_signal_period),
            adjust=False
        ).mean()

        df["MACD_Hist"] = df["MACD"] - df["MACD_Signal"]

    else:
        df["MACD_Hist"] = df["MACD"] - df["MACD_Signal"]


    # ======================================
    # LATEST MARKET VALUES
    # ======================================
    latest = df.iloc[-1]
    previous = df.iloc[-2]

    close_value = safe_float(latest["Close"])
    previous_close = safe_float(previous["Close"])

    ema9_value = safe_float(latest["EMA_9"])
    ema21_value = safe_float(latest["EMA_21"])

    rsi_value = safe_float(latest["RSI"])

    macd_value = safe_float(latest["MACD"])
    macd_signal_value = safe_float(latest["MACD_Signal"])

    vwap_value = safe_float(latest["VWAP"])
    atr_value = safe_float(latest["ATR"])

    volume_value = safe_float(latest.get("Volume"))

    if close_value is None or previous_close is None:
        st.error("Invalid price data received.")
        st.stop()

    change = close_value - previous_close

    change_pct = (
        change / previous_close * 100
        if previous_close else 0
    )


    # ======================================
    # SIGNAL GENERATION + PAPER SETUP
    # ======================================
    signal_data = generate_signal(df)

    signal = str(
        signal_data.get("signal", "WAIT")
    ).upper()

    reason = signal_data.get(
        "reason",
        "No signal reason provided."
    )

    current_side = get_signal_side(signal)

    # Independent confirmation safety checks
    buy_confirmed = (
        signal in ("BUY", "STRONG BUY")
        and ema9_value is not None
        and ema21_value is not None
        and ema9_value > ema21_value
        and rsi_value is not None
        and rsi_value > 50
        and macd_value is not None
        and macd_signal_value is not None
        and macd_value > macd_signal_value
    )

    sell_confirmed = (
        signal in ("SELL", "STRONG SELL")
        and ema9_value is not None
        and ema21_value is not None
        and ema9_value < ema21_value
        and rsi_value is not None
        and rsi_value < 50
        and macd_value is not None
        and macd_signal_value is not None
        and macd_value < macd_signal_value
    )

    signal_confirmed = buy_confirmed or sell_confirmed

    previous_signal = market_state["last_signal"]

    signal_changed = signal != previous_signal

    previous_side = get_signal_side(
        previous_signal or "WAIT"
    )

    entry_price = close_value

    setup = market_state["setup"]

    target_alert_audio = None

    setup_completed_this_run = False

    current_candle = str(latest.name)


    # ======================================
    # MONITOR OPEN PAPER SETUP
    # ======================================
    if setup is not None and setup["status"] == "OPEN":

        if current_candle != setup["created_candle"]:

            candle_high = safe_float(latest["High"])
            candle_low = safe_float(latest["Low"])

            target_hit = False
            stop_hit = False

            if candle_high is not None and candle_low is not None:

                if setup["side"] == "BUY":

                    target_hit = candle_high >= setup["target"]
                    stop_hit = candle_low <= setup["stop"]

                elif setup["side"] == "SELL":

                    target_hit = candle_low <= setup["target"]
                    stop_hit = candle_high >= setup["stop"]


            alert_message = None

            if target_hit and stop_hit:

                setup["status"] = "BOTH LEVELS TOUCHED"

                alert_message = (
                    "టార్గెట్ మరియు స్టాప్ లాస్ రెండూ తాకాయి. ఏది ముందుగా తాకిందో నిర్ధారించలేము. దయచేసి చార్ట్ను పరిశీలించండి."
                )

            elif target_hit:

                setup["status"] = "TARGET HIT"

                alert_message = (
                    "టార్గెట్ హిట్ అయింది. దయచేసి మీ పొజిషన్ను చెక్ చేయండి."
                )

            elif stop_hit:

                setup["status"] = "STOP LOSS HIT"

                alert_message = (
                    "స్టాప్ లాస్ హిట్ అయింది. దయచేసి మీ పొజిషన్ను చెక్ చేయండి."
                )


            # Save completed paper trade exactly once
            if alert_message:
                if setup["status"] == "TARGET HIT":
                    exit_price = float(setup["target"])
                    pnl_points = (
                        exit_price - float(setup["entry"])
                        if setup["side"] == "BUY"
                        else float(setup["entry"]) - exit_price
                    )
                elif setup["status"] == "STOP LOSS HIT":
                    exit_price = float(setup["stop"])
                    pnl_points = (
                        exit_price - float(setup["entry"])
                        if setup["side"] == "BUY"
                        else float(setup["entry"]) - exit_price
                    )
                else:
                    exit_price = None
                    pnl_points = None

                completed_trade = {
                    "market": selected_symbol,
                    "side": setup["side"],
                    "entry": float(setup["entry"]),
                    "exit": exit_price,
                    "pnl_points": pnl_points,
                    "status": setup["status"],
                    "candle": current_candle,
                    "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                }

                if save_paper_trade(completed_trade):
                    st.session_state.jarvis_paper_trade_history.append(
                        completed_trade
                    )

                setup_completed_this_run = True

                try:
                    target_alert_audio = generate_voice(alert_message)

                except Exception as voice_error:
                    st.warning(
                        f"Target alert voice unavailable: {voice_error}"
                    )

            setup["last_checked_candle"] = current_candle

            market_state["setup"] = setup


    # ======================================
    # CREATE NEW PAPER SETUP
    # ======================================
    setup = market_state["setup"]

    setup_is_available = (
        setup is None or setup["status"] != "OPEN"
    )

    new_direction_signal = (
        current_side is not None
        and signal_changed
        and (
            previous_side is None
            or current_side != previous_side
        )
    )

    if (
        setup_is_available
        and not setup_completed_this_run
        and new_direction_signal
        and signal_confirmed
        and entry_price is not None
        and atr_value is not None
        and atr_value > 0
    ):

        if current_side == "BUY":

            target = entry_price + (2.0 * atr_value)
            stop = entry_price - (1.5 * atr_value)

        else:

            target = entry_price - (2.0 * atr_value)
            stop = entry_price + (1.5 * atr_value)


        market_state["setup"] = {
            "side": current_side,
            "entry": entry_price,
            "target": target,
            "stop": stop,
            "status": "OPEN",
            "created_candle": current_candle,
            "last_checked_candle": current_candle,
        }


    market_state["last_signal"] = signal

    setup = market_state["setup"]


    # ======================================
    # TELUGU SIGNAL VOICE ALERTS
    # ======================================
    voice_messages = {

        "STRONG BUY":
            "\u0c2c\u0c32\u0c2e\u0c48\u0c28 \u0c15\u0c4a\u0c28\u0c41\u0c17\u0c4b\u0c32\u0c41 \u0c38\u0c3f\u0c17\u0c4d\u0c28\u0c32\u0c4d \u0c35\u0c1a\u0c4d\u0c1a\u0c3f\u0c02\u0c26\u0c3f. \u0c07\u0c26\u0c3f \u0c35\u0c3f\u0c36\u0c4d\u0c32\u0c47\u0c37\u0c23 \u0c2e\u0c3e\u0c24\u0c4d\u0c30\u0c2e\u0c47. \u0c2e\u0c40 \u0c30\u0c3f\u0c38\u0c4d\u0c15\u0c4d \u0c2a\u0c4d\u0c32\u0c3e\u0c28\u0c4d\u0c28\u0c41 \u0c1a\u0c46\u0c15\u0c4d \u0c1a\u0c47\u0c38\u0c3f \u0c28\u0c3f\u0c30\u0c4d\u0c23\u0c2f\u0c02 \u0c24\u0c40\u0c38\u0c41\u0c15\u0c4b\u0c02\u0c21\u0c3f.",

        "BUY":
            "\u0c15\u0c4a\u0c28\u0c41\u0c17\u0c4b\u0c32\u0c41 \u0c38\u0c3f\u0c17\u0c4d\u0c28\u0c32\u0c4d \u0c35\u0c1a\u0c4d\u0c1a\u0c3f\u0c02\u0c26\u0c3f. \u0c07\u0c26\u0c3f \u0c35\u0c3f\u0c36\u0c4d\u0c32\u0c47\u0c37\u0c23 \u0c2e\u0c3e\u0c24\u0c4d\u0c30\u0c2e\u0c47. \u0c2e\u0c40 \u0c30\u0c3f\u0c38\u0c4d\u0c15\u0c4d \u0c2a\u0c4d\u0c32\u0c3e\u0c28\u0c4d\u0c28\u0c41 \u0c1a\u0c46\u0c15\u0c4d \u0c1a\u0c47\u0c38\u0c3f \u0c28\u0c3f\u0c30\u0c4d\u0c23\u0c2f\u0c02 \u0c24\u0c40\u0c38\u0c41\u0c15\u0c4b\u0c02\u0c21\u0c3f.",

        "STRONG SELL":
            "\u0c2c\u0c32\u0c2e\u0c48\u0c28 \u0c05\u0c2e\u0c4d\u0c2e\u0c15\u0c02 \u0c38\u0c3f\u0c17\u0c4d\u0c28\u0c32\u0c4d \u0c35\u0c1a\u0c4d\u0c1a\u0c3f\u0c02\u0c26\u0c3f. \u0c07\u0c26\u0c3f \u0c35\u0c3f\u0c36\u0c4d\u0c32\u0c47\u0c37\u0c23 \u0c2e\u0c3e\u0c24\u0c4d\u0c30\u0c2e\u0c47. \u0c2e\u0c40 \u0c30\u0c3f\u0c38\u0c4d\u0c15\u0c4d \u0c2a\u0c4d\u0c32\u0c3e\u0c28\u0c4d\u0c28\u0c41 \u0c1a\u0c46\u0c15\u0c4d \u0c1a\u0c47\u0c38\u0c3f \u0c28\u0c3f\u0c30\u0c4d\u0c23\u0c2f\u0c02 \u0c24\u0c40\u0c38\u0c41\u0c15\u0c4b\u0c02\u0c21\u0c3f.",

        "SELL":
            "\u0c05\u0c2e\u0c4d\u0c2e\u0c15\u0c02 \u0c38\u0c3f\u0c17\u0c4d\u0c28\u0c32\u0c4d \u0c35\u0c1a\u0c4d\u0c1a\u0c3f\u0c02\u0c26\u0c3f. \u0c07\u0c26\u0c3f \u0c35\u0c3f\u0c36\u0c4d\u0c32\u0c47\u0c37\u0c23 \u0c2e\u0c3e\u0c24\u0c4d\u0c30\u0c2e\u0c47. \u0c2e\u0c40 \u0c30\u0c3f\u0c38\u0c4d\u0c15\u0c4d \u0c2a\u0c4d\u0c32\u0c3e\u0c28\u0c4d\u0c28\u0c41 \u0c1a\u0c46\u0c15\u0c4d \u0c1a\u0c47\u0c38\u0c3f \u0c28\u0c3f\u0c30\u0c4d\u0c23\u0c2f\u0c02 \u0c24\u0c40\u0c38\u0c41\u0c15\u0c4b\u0c02\u0c21\u0c3f.",

        "WAIT":
            "\u0c2a\u0c4d\u0c30\u0c38\u0c4d\u0c24\u0c41\u0c24\u0c02 \u0c35\u0c47\u0c1a\u0c3f \u0c09\u0c02\u0c21\u0c02\u0c21\u0c3f. \u0c38\u0c4d\u0c2a\u0c37\u0c4d\u0c1f\u0c2e\u0c48\u0c28 \u0c38\u0c3f\u0c17\u0c4d\u0c28\u0c32\u0c4d \u0c32\u0c47\u0c26\u0c41."
    }


    if signal_changed and signal in voice_messages:

        try:

            signal_audio = generate_voice(
                voice_messages[signal]
            )

            if signal_audio:

                st.audio(
                    signal_audio,
                    format="audio/mp3",
                    autoplay=True
                )

        except Exception as voice_error:

            st.caption(
                f"Signal voice unavailable: {voice_error}"
            )


    # ======================================
    # COMPACT INDICATOR STRIP
    # ======================================
    st.markdown(
        f"<div class='terminal-title'>{selected_market.upper()} MARKET SNAPSHOT</div>",
        unsafe_allow_html=True
    )

    metric_cols = st.columns(8, gap="small")

    metric_values = [

        ("LTP", f"{close_value:,.2f}",
         f"{change:+,.2f} ({change_pct:+.2f}%)"),

        ("EMA 9",
         f"{ema9_value:,.2f}" if ema9_value is not None else "N/A",
         None),

        ("EMA 21",
         f"{ema21_value:,.2f}" if ema21_value is not None else "N/A",
         None),

        ("RSI",
         f"{rsi_value:.2f}" if rsi_value is not None else "N/A",
         None),

        ("MACD",
         f"{macd_value:.2f}" if macd_value is not None else "N/A",
         None),

        ("VWAP",
         f"{vwap_value:,.2f}" if vwap_value is not None else "N/A",
         None),

        ("ATR",
         f"{atr_value:.2f}" if atr_value is not None else "N/A",
         None),

        ("VOLUME",
         f"{volume_value:,.0f}" if volume_value is not None else "N/A",
         None),
    ]

    for col, (label, value, delta) in zip(
        metric_cols,
        metric_values
    ):
        col.metric(label, value, delta)


    # ======================================

    # ======================================
    # MULTI-MARKET AI SIGNAL ANALYSIS
    # ======================================
    st.subheader("MULTI-MARKET AI SIGNALS")
    st.caption("NIFTY 50 | BANK NIFTY | SENSEX")

    market_signal_cards = st.columns(3, gap="small")

    for (market_name, market_symbol), market_card in zip(
        MARKETS.items(), market_signal_cards
    ):

        with market_card:
            with st.container(border=True):

                st.markdown(f"**{market_name}**")

                try:
                    market_df = load_market_data(market_symbol)

                    if market_df is None or market_df.empty:
                        raise ValueError("Market data unavailable")

                    market_latest = market_df.iloc[-1]

                    market_ltp = float(market_latest["Close"])
                    market_ema9 = float(market_latest["EMA_9"])
                    market_ema21 = float(market_latest["EMA_21"])
                    market_rsi = float(market_latest["RSI"])
                    market_macd = float(market_latest["MACD"])

                    market_signal_data = generate_signal(market_df)
                    market_signal = str(
                        market_signal_data.get("signal", "WAIT")
                    ).upper()
                    market_reason = str(
                        market_signal_data.get("reason", "")
                    )

                    previous_signal = (
                        st.session_state.jarvis_last_market_signals.get(
                            market_symbol
                        )
                    )

                    has_market_history = any(
                        item.get("Market") == market_name
                        for item in st.session_state.jarvis_signal_history
                    )

                    if previous_signal != market_signal or not has_market_history:
                        st.session_state.jarvis_signal_history.append({
                            "Time": pd.Timestamp.now().strftime(
                                "%Y-%m-%d %H:%M:%S"
                            ),
                            "Market": market_name,
                            "Signal": market_signal,
                            "LTP": round(market_ltp, 2),
                            "Reason": market_reason
                        })

                        st.session_state.jarvis_last_market_signals[
                            market_symbol
                        ] = market_signal

                        st.session_state.jarvis_signal_history = (
                            st.session_state.jarvis_signal_history[-100:]
                        )


                    st.metric("LTP", f"{market_ltp:,.2f}")

                    metric_a, metric_b = st.columns(2)
                    metric_a.metric("EMA 9", f"{market_ema9:,.2f}")
                    metric_b.metric("EMA 21", f"{market_ema21:,.2f}")

                    metric_c, metric_d = st.columns(2)
                    metric_c.metric("RSI", f"{market_rsi:.2f}")
                    metric_d.metric("MACD", f"{market_macd:.2f}")

                    signal_icons = {
                        "STRONG BUY": "\U0001F7E2",
                        "BUY": "\U0001F7E9",
                        "STRONG SELL": "\U0001F534",
                        "SELL": "\U0001F7E5",
                        "WAIT": "\U0001F7E1"
                    }

                    st.divider()
                    st.markdown(
                        f"**{signal_icons.get(market_signal, '?')} "
                        f"{market_signal}**"
                    )
                    if market_reason and market_reason.strip():
                        st.caption(market_reason)

                except Exception as market_error:
                    st.warning("DATA / INDICATORS UNAVAILABLE")
                    st.caption(str(market_error))

    st.divider()


    # ======================================
    # JARVIS SIGNAL HISTORY
    # ======================================
    st.subheader("JARVIS SIGNAL HISTORY")
    st.caption(
        "Records are added when a market signal changes. "
        "Maximum 100 records in this session."
    )

    if st.session_state.jarvis_signal_history:
        history_df = pd.DataFrame(
            st.session_state.jarvis_signal_history
        ).iloc[::-1]

        st.dataframe(
            history_df,
            width="stretch",
            hide_index=True,
            height=150
        )
    else:
        st.info("No signal history available yet.")

    st.divider()


    # ======================================
    # MARKET STRENGTH COMPARISON
    # ======================================
    st.subheader("MARKET STRENGTH COMPARISON")

    strength_results = []

    for market_name, market_symbol in MARKETS.items():
        try:
            strength_df = load_market_data(market_symbol)

            if strength_df is None or strength_df.empty:
                continue

            latest = strength_df.iloc[-1]
            signal_result = generate_signal(strength_df)
            current_signal = str(
                signal_result.get("signal", "WAIT")
            ).upper()

            rsi = float(latest["RSI"])
            ema9 = float(latest["EMA_9"])
            ema21 = float(latest["EMA_21"])

            strength_score = 0

            if ema9 > ema21:
                strength_score += 1
            elif ema9 < ema21:
                strength_score -= 1

            if rsi > 50:
                strength_score += 1
            elif rsi < 50:
                strength_score -= 1

            if current_signal == "STRONG BUY":
                strength_score += 2
            elif current_signal == "BUY":
                strength_score += 1
            elif current_signal == "STRONG SELL":
                strength_score -= 2
            elif current_signal == "SELL":
                strength_score -= 1

            strength_results.append({
                "market": market_name,
                "signal": current_signal,
                "score": strength_score,
                "rsi": rsi
            })

        except Exception:
            continue

    if strength_results:
        scores = [item["score"] for item in strength_results]
        highest_score = max(scores)
        lowest_score = min(scores)

        if highest_score == lowest_score:
            if highest_score > 0:
                st.info("ALL MARKETS EQUALLY STRONG")
            elif highest_score < 0:
                st.warning("ALL MARKETS EQUALLY WEAK")
            else:
                st.info("ALL MARKETS HAVE NEUTRAL STRENGTH")
        else:
            strongest_markets = [
                x["market"] for x in strength_results
                if x["score"] == highest_score
            ]
            weakest_markets = [
                x["market"] for x in strength_results
                if x["score"] == lowest_score
            ]

            best_col, weak_col = st.columns(2)

            with best_col:
                st.metric(
                    "STRONGEST MARKET",
                    ", ".join(strongest_markets),
                    f"Score: {highest_score}"
                )

            with weak_col:
                st.metric(
                    "WEAKEST MARKET",
                    ", ".join(weakest_markets),
                    f"Score: {lowest_score}"
                )

        st.markdown("**SIGNAL COMPARISON & RANKING**")

        ranked_results = sorted(
            strength_results,
            key=lambda x: x["score"],
            reverse=True
        )

        previous_score = None
        current_rank = 0

        for index, item in enumerate(ranked_results, start=1):
            if item["score"] != previous_score:
                current_rank = index
                previous_score = item["score"]

            rank_medals = {
                1: "\U0001F947",
                2: "\U0001F948",
                3: "\U0001F949"
            }
            rank_icon = rank_medals.get(current_rank, f"#{current_rank}")

            st.write(
                f"{rank_icon} Rank {current_rank} | {item['market']}: "
                f"{item['signal']} | Score: {item['score']} | "
                f"RSI: {item['rsi']:.2f}"
            )

            if item["rsi"] < 30:
                st.warning(f"{item['market']}: RSI OVERSOLD")
            elif item["rsi"] > 70:
                st.warning(f"{item['market']}: RSI OVERBOUGHT")

        buy_markets = [
            x["market"] for x in strength_results
            if x["signal"] in ("BUY", "STRONG BUY")
        ]

        sell_markets = [
            x["market"] for x in strength_results
            if x["signal"] in ("SELL", "STRONG SELL")
        ]

        if buy_markets:
            st.success("BUY SETUP: " + ", ".join(buy_markets))
        else:
            st.info("BUY SETUP: No confirmed BUY signal")

        if sell_markets:
            st.warning("SELL SETUP: " + ", ".join(sell_markets))
        else:
            st.info("SELL SETUP: No confirmed SELL signal")

    else:
        st.warning("Market strength data unavailable.")

    st.divider()

    # TERMINAL THREE-PANEL LAYOUT
    # ======================================
    left_panel, chart_panel, right_panel = st.columns(
        [0.82, 2.55, 1.05],
        gap="small"
    )


    # ======================================
    # MARKET WATCH
    # ======================================
    with left_panel:

        with st.container(border=True):

            st.markdown("**MARKET WATCH**")

            for market_name, market_symbol in MARKETS.items():

                st.markdown(f"**{market_name}**")

                try:
                    if market_symbol == selected_symbol:
                        market_ltp = close_value
                    else:
                        watch_df = load_market_data(market_symbol)

                        if watch_df is None or watch_df.empty:
                            raise ValueError("No market data")

                        watch_prices = watch_df["Close"].dropna()

                        if watch_prices.empty:
                            raise ValueError("No closing price")

                        market_ltp = float(watch_prices.iloc[-1])

                    st.caption(f"LTP: {market_ltp:,.2f}")

                except Exception:
                    st.caption("DATA UNAVAILABLE")

            st.divider()

            st.markdown("**TECHNICAL STATUS**")

            st.caption(
                f"EMA Trend: "
                f"{'Bullish' if ema9_value is not None and ema21_value is not None and ema9_value > ema21_value else 'Bearish' if ema9_value is not None and ema21_value is not None else 'N/A'}"
            )

            st.caption(
                f"RSI: {rsi_value:.2f}"
                if rsi_value is not None else "RSI: N/A"
            )

            st.caption(
                f"VWAP: "
                f"{'Above' if vwap_value is not None and close_value > vwap_value else 'Below' if vwap_value is not None else 'N/A'}"
            )

            st.caption(
                f"ATR: {atr_value:.2f}"
                if atr_value is not None else "ATR: N/A"
            )


    # ======================================
    # LIVE MARKET CHART
    # ======================================
    with chart_panel:

        st.markdown("**\U0001F4C8 LIVE MARKET CHART**")

        st.caption(
            "5-minute Yahoo Finance candles \u2022 Dashboard refresh: 15 seconds"
        )

        chart_df = df.tail(100).copy()

        fig = make_subplots(
            rows=3,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.035,
            row_heights=[0.62, 0.17, 0.21],
            subplot_titles=(
                "PRICE • EMA 9 • EMA 21 • VWAP",
                "RSI (14)",
                "MACD • SIGNAL • HISTOGRAM"
            ),
        )


        fig.add_trace(
            go.Candlestick(
                x=chart_df.index,
                open=chart_df["Open"],
                high=chart_df["High"],
                low=chart_df["Low"],
                close=chart_df["Close"],
                name="Price",
                increasing_line_color="#22c55e",
                decreasing_line_color="#ef4444",
            ),
            row=1,
            col=1
        )


        fig.add_trace(
            go.Scatter(
                x=chart_df.index,
                y=chart_df["EMA_9"],
                name="EMA 9",
                line=dict(color="#f59e0b", width=1.5)
            ),
            row=1,
            col=1
        )


        fig.add_trace(
            go.Scatter(
                x=chart_df.index,
                y=chart_df["EMA_21"],
                name="EMA 21",
                line=dict(color="#38bdf8", width=1.5)
            ),
            row=1,
            col=1
        )


        fig.add_trace(
            go.Scatter(
                x=chart_df.index,
                y=chart_df["VWAP"],
                name="VWAP",
                line=dict(
                    color="#c084fc",
                    width=1.5,
                    dash="dot"
                )
            ),
            row=1,
            col=1
        )


        fig.add_trace(
            go.Scatter(
                x=chart_df.index,
                y=chart_df["RSI"],
                name="RSI",
                line=dict(color="#facc15", width=1.4)
            ),
            row=2,
            col=1
        )

        fig.add_hline(
            y=70,
            line_dash="dash",
            line_color="#ef4444",
            opacity=.65,
            row=2,
            col=1
        )

        fig.add_hline(
            y=30,
            line_dash="dash",
            line_color="#22c55e",
            opacity=.65,
            row=2,
            col=1
        )


        hist = pd.to_numeric(
            chart_df["MACD_Hist"],
            errors="coerce"
        ).fillna(0)

        hist_colors = [
            "#22c55e" if value >= 0 else "#ef4444"
            for value in hist
        ]

        fig.add_trace(
            go.Bar(
                x=chart_df.index,
                y=hist,
                name="Histogram",
                marker_color=hist_colors,
                opacity=.7
            ),
            row=3,
            col=1
        )


        fig.add_trace(
            go.Scatter(
                x=chart_df.index,
                y=chart_df["MACD"],
                name="MACD",
                line=dict(color="#38bdf8", width=1.5)
            ),
            row=3,
            col=1
        )


        fig.add_trace(
            go.Scatter(
                x=chart_df.index,
                y=chart_df["MACD_Signal"],
                name="Signal",
                line=dict(color="#f59e0b", width=1.5)
            ),
            row=3,
            col=1
        )


        fig.update_layout(
            height=625,
            template="plotly_dark",
            margin=dict(l=8, r=8, t=42, b=8),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(8,15,27,.7)",
            font=dict(size=10, color="#dbeafe"),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="left",
                x=0
            ),
            xaxis_rangeslider_visible=False,
            hovermode="x unified",
        )

        fig.update_xaxes(
            showgrid=True,
            gridcolor="rgba(100,116,139,.18)"
        )

        fig.update_yaxes(
            showgrid=True,
            gridcolor="rgba(100,116,139,.18)"
        )

        fig.update_yaxes(
            range=[0, 100],
            row=2,
            col=1
        )

        st.plotly_chart(
            fig,
            width="stretch",
            config={
                "displayModeBar": True,
                "scrollZoom": True
            }
        )


    # ======================================
    # JARVIS SIGNAL + PAPER SETUP
    # ======================================
    with right_panel:

        with st.container(border=True):

            st.markdown("**\U0001F916 JARVIS SIGNAL**")

            signal_icon = {
                "STRONG BUY": "\U0001F7E2",
                "BUY": "\U0001F7E9",
                "STRONG SELL": "\U0001F534",
                "SELL": "\U0001F7E5",
                "WAIT": "\U0001F7E1"
            }

            if signal == "STRONG BUY":
                st.markdown(
                    f"""<div style="background:#14532d;color:#4ade80;
                    padding:12px;border-radius:10px;text-align:center;
                    font-size:25px;font-weight:900;">
                    {signal_icon.get(signal, '')} STRONG BUY
                    </div>""",
                    unsafe_allow_html=True
                )
            elif signal == "STRONG SELL":
                st.markdown(
                    f"""<div style="background:#7f1d1d;color:#fca5a5;
                    padding:12px;border-radius:10px;text-align:center;
                    font-size:25px;font-weight:900;">
                    {signal_icon.get(signal, '')} STRONG SELL
                    </div>""",
                    unsafe_allow_html=True
                )
            else:
                st.markdown(
                    f"## {signal_icon.get(signal, '?')} {signal}"
                )

            st.caption(str(reason))
            st.divider()
            st.markdown("**\u26A1 JARVIS TRADE DECISION**")
            is_buy = buy_confirmed
            is_sell = sell_confirmed

            if is_buy:
                st.success("BUY NOW - PAPER ANALYSIS")
                ema_ok = ema9_value is not None and ema21_value is not None and ema9_value > ema21_value
                rsi_ok = rsi_value is not None and rsi_value > 50
                macd_ok = macd_value is not None and macd_signal_value is not None and macd_value > macd_signal_value
            elif is_sell:
                st.error("SELL NOW - PAPER ANALYSIS")
                ema_ok = ema9_value is not None and ema21_value is not None and ema9_value < ema21_value
                rsi_ok = rsi_value is not None and rsi_value < 50
                macd_ok = macd_value is not None and macd_signal_value is not None and macd_value < macd_signal_value
            else:
                st.warning("WAIT - CONFIRMATION REQUIRED")
                ema_ok = False
                rsi_ok = False
                macd_ok = False

            st.write("EMA 9 / EMA 21: " + ("CONFIRMED" if ema_ok else "WAITING"))
            st.write("RSI: " + ("CONFIRMED" if rsi_ok else "WAITING"))
            st.write("MACD: " + ("CONFIRMED" if macd_ok else "WAITING"))

            if is_buy or is_sell:
                st.markdown("**INDICATIVE TRADE LEVELS**")
                if close_value is not None and atr_value is not None and atr_value > 0:
                    entry = float(close_value)
                    if is_buy:
                        target = entry + (2.0 * atr_value)
                        stop = entry - (1.5 * atr_value)
                    else:
                        target = entry - (2.0 * atr_value)
                        stop = entry + (1.5 * atr_value)
                    st.metric("ENTRY", f"{entry:,.2f}")
                    st.metric("TARGET", f"{target:,.2f}")
                    st.metric("STOP LOSS", f"{stop:,.2f}")
                else:
                    st.warning("Price or ATR data unavailable.")
            else:
                st.info("WAIT: BUY / SELL confirmation is not available.")

            st.divider()

            st.markdown("**🎯 PAPER SETUP**")

            if setup is not None:

                st.metric("SIDE", setup["side"])

                st.metric(
                    "ENTRY",
                    f"{setup['entry']:,.2f}"
                )

                st.metric(
                    "TARGET",
                    f"{setup['target']:,.2f}"
                )

                st.metric(
                    "STOP LOSS",
                    f"{setup['stop']:,.2f}"
                )

                if setup["status"] == "OPEN":

                    st.info("Monitoring active")

                elif setup["status"] == "TARGET HIT":

                    st.success("🎯 TARGET HIT")

                elif setup["status"] == "STOP LOSS HIT":

                    st.error("🛑 STOP LOSS HIT")

                elif setup["status"] == "BOTH LEVELS TOUCHED":

                    st.warning(
                        "Both levels touched in one candle; order unknown."
                    )

            else:

                st.info("No active paper setup.")

            # ===========================            # ======================================
            # JARVIS PAPER TRADING P/L REPORT
            # ======================================
            st.divider()
            st.markdown("## JARVIS PAPER TRADING P/L REPORT")

            history = st.session_state.jarvis_paper_trade_history

            total_trades = len(history)
            wins = sum(1 for trade in history if trade["status"] == "TARGET HIT")
            losses = sum(1 for trade in history if trade["status"] == "STOP LOSS HIT")
            ambiguous = sum(1 for trade in history if trade["status"] == "BOTH LEVELS TOUCHED")

            completed = wins + losses
            win_rate = (wins / completed * 100) if completed else 0.0

            valid_pnl = [
                trade["pnl_points"]
                for trade in history
                if trade["pnl_points"] is not None
            ]
            net_pnl = sum(valid_pnl)

            # Daily report uses the local date stored with each trade
            today = datetime.now().astimezone().date().isoformat()
            daily_history = [
                trade for trade in history
                if str(trade.get("created_at", ""))[:10] == today
            ]

            daily_wins = sum(
                1 for trade in daily_history
                if trade["status"] == "TARGET HIT"
            )
            daily_losses = sum(
                1 for trade in daily_history
                if trade["status"] == "STOP LOSS HIT"
            )
            daily_ambiguous = sum(
                1 for trade in daily_history
                if trade["status"] == "BOTH LEVELS TOUCHED"
            )
            daily_completed = daily_wins + daily_losses
            daily_win_rate = (
                daily_wins / daily_completed * 100
                if daily_completed else 0.0
            )
            daily_net_pnl = sum(
                trade["pnl_points"]
                for trade in daily_history
                if trade["pnl_points"] is not None
            )

            st.markdown("### TODAY'S PAPER P/L")

            day1, day2, day3, day4, day5 = st.columns(5)
            day1.metric("TODAY TRADES", len(daily_history))
            day2.metric("WINS", daily_wins)
            day3.metric("LOSSES", daily_losses)
            day4.metric("WIN RATE", f"{daily_win_rate:.1f}%")
            day5.metric("DAILY NET P/L", f"{daily_net_pnl:+.2f}")

            if daily_ambiguous:
                st.warning(
                    f"{daily_ambiguous} today's trade(s) have ambiguous results "
                    "and are excluded from P/L."
                )

            st.markdown("### OVERALL PAPER P/L")

            pnl1, pnl2, pnl3, pnl4, pnl5 = st.columns(5)
            pnl1.metric("TOTAL TRADES", total_trades)
            pnl2.metric("WINS", wins)
            pnl3.metric("LOSSES", losses)
            pnl4.metric("WIN RATE", f"{win_rate:.1f}%")
            pnl5.metric("NET P/L (POINTS)", f"{net_pnl:+.2f}")

            if ambiguous:
                st.warning(
                    f"{ambiguous} trade(s) have ambiguous results because "
                    "target and stop loss were touched in the same candle. "
                    "They are excluded from P/L."
                )

            report_rows = []

            for trade in reversed(history):
                report_rows.append({
                    "DATE/TIME": trade.get("created_at", "N/A"),
                    "MARKET": trade["market"],
                    "SIDE": trade["side"],
                    "ENTRY": round(trade["entry"], 2),
                    "EXIT": (
                        round(trade["exit"], 2)
                        if trade["exit"] is not None else "UNKNOWN"
                    ),
                    "P/L POINTS": (
                        round(trade["pnl_points"], 2)
                        if trade["pnl_points"] is not None else "N/A"
                    ),
                    "STATUS": trade["status"],
                })

            report_df = pd.DataFrame(
                report_rows,
                columns=[
                    "DATE/TIME", "MARKET", "SIDE", "ENTRY",
                    "EXIT", "P/L POINTS", "STATUS"
                ]
            )

            if history:
                st.markdown("### COMPLETED PAPER TRADE HISTORY")
                st.dataframe(
                    report_df,
                    hide_index=True,
                    width="stretch"
                )
            else:
                st.info(
                    "No completed paper trades yet. History will appear here "
                    "after target or stop loss is hit."
                )

            csv_data = report_df.to_csv(index=False).encode("utf-8-sig")

            st.download_button(
                label="DOWNLOAD PAPER TRADE HISTORY (CSV)",
                data=csv_data,
                file_name=f"jarvis_paper_trades_{today}.csv",
                mime="text/csv",
                key="jarvis_paper_trade_csv_download"
            )

            st.caption(
                "P/L is calculated in index points, not rupees. "
                "This is paper analysis only. Trade history is stored permanently "
                "in SQLite locally and Neon PostgreSQL on Render."
            )

            if target_alert_audio:

                st.audio(
                    target_alert_audio,
                    format="audio/mp3",
                    autoplay=True
                )


    st.caption(
        "Paper monitoring uses available candle High/Low. "
        "Signals are technical analysis outputs, not guaranteed predictions."
    )


    # ======================================
    # MARKET NEWS + LATEST DATA
    # ======================================
    news_panel, data_panel = st.columns(
        [1.25, 1],
        gap="small"
    )


    # ======================================
    # MARKET NEWS
    # ======================================
    with news_panel:

        with st.container(border=True):

            st.markdown("**📰 MARKET NEWS & UPDATES**")

            try:

                news_items = load_market_news()

                if not news_items:

                    st.info("No market news available right now.")

                else:

                    for item in news_items[:6]:

                        if isinstance(item, dict):

                            category = item.get(
                                "category",
                                "MARKET NEWS"
                            )

                            source = item.get(
                                "source",
                                "Unknown"
                            )

                            title = item.get(
                                "title",
                                "Untitled"
                            )

                            sentiment = item.get(
                                "sentiment",
                                "N/A"
                            )

                            published = item.get(
                                "published",
                                item.get("published_at", "")
                            )

                            link = item.get(
                                "link",
                                item.get("url", "")
                            )

                            st.caption(
                                f"{category} | {source} | {sentiment}"
                            )

                            st.markdown(f"**{title}**")

                            if published:
                                st.caption(str(published))

                            if link:
                                st.markdown(f"[Read News]({link})")

                            st.divider()

                        else:
                            st.write(item)

            except Exception as news_error:

                st.warning(
                    f"Market news could not be loaded: {news_error}"
                )


    # ======================================
    # LATEST MARKET DATA
    # ======================================
    with data_panel:

        with st.container(border=True):

            st.markdown("**🧾 LATEST MARKET DATA**")

            if "Volume" in df.columns:

                valid_volume = pd.to_numeric(
                    df["Volume"],
                    errors="coerce"
                ).fillna(0)

                if (valid_volume == 0).all():

                    st.warning(
                        "Yahoo Finance is returning zero volume. "
                        "Volume confirmation is unavailable."
                    )

            display_cols = [
                "Open",
                "High",
                "Low",
                "Close",
                "Volume",
                "EMA_9",
                "EMA_21",
                "RSI",
                "MACD",
                "MACD_Signal",
                "VWAP",
                "ATR"
            ]

            st.dataframe(
                df[display_cols].tail(8),
                width="stretch",
                height=300
            )


    st.caption(
        "JARVIS AI Trading — Analysis Mode Only. "
        "Yahoo data refreshes every 15 seconds during available data periods; "
        "this is not tick-by-tick WebSocket streaming."
    )


except Exception as error:

    st.error("JARVIS Dashboard encountered an error.")

    st.exception(error)
