
import asyncio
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
# PAGE SETTINGS
# ==========================================

st.set_page_config(
    page_title="JARVIS AI Trading",
    page_icon="🤖",
    layout="wide"
)

st_autorefresh(
    interval=15 * 1000,
    key="jarvis_auto_refresh"
)

st.title("🤖 JARVIS AI TRADING")
st.caption("NIFTY 50 | BANK NIFTY | SENSEX")

st.warning(
    "ANALYSIS MODE ONLY — No real Buy/Sell orders will be placed."
)


# ==========================================
# SIDEBAR
# ==========================================

st.sidebar.header("JARVIS Controls")

selected_market = st.sidebar.selectbox(
    "Select Your Market",
    list(MARKETS.keys())
)

selected_symbol = MARKETS[selected_market]

timeframe = st.sidebar.selectbox(
    "Chart Timeframe",
    ["5 Minutes (Yahoo data)"]
)

refresh = st.sidebar.button("🔄 Refresh Market Data")


# ==========================================
# SESSION STATE
# ==========================================

if "jarvis_market_states" not in st.session_state:
    st.session_state.jarvis_market_states = {}

if selected_symbol not in st.session_state.jarvis_market_states:
    st.session_state.jarvis_market_states[selected_symbol] = {
        "setup": None,
        "last_signal": None,
    }

market_state = st.session_state.jarvis_market_states[
    selected_symbol
]


# ==========================================
# VOICE FUNCTION
# ==========================================

async def create_telugu_voice(message):

    communicate = edge_tts.Communicate(
        message,
        voice="te-IN-ShrutiNeural",
        rate="+8%",
        volume="+30%",
        pitch="+15Hz"
    )

    audio_parts = []

    async for chunk in communicate.stream():

        if chunk["type"] == "audio":
            audio_parts.append(chunk["data"])

    return b"".join(audio_parts)


def generate_voice(message):
    return asyncio.run(create_telugu_voice(message))


# ==========================================
# FEMALE VOICE TEST
# ==========================================

st.subheader("🔊 Telugu Female Voice Test")

if st.button("🔊 Test Telugu Female Voice"):

    try:

        with st.spinner("Generating Female Voice..."):

            test_audio = generate_voice(
                "బై కన్ఫర్మ్ సిగ్నల్ వచ్చింది. BUY చేయడానికి ముందు మీ ట్రేడింగ్ ప్లాన్‌ను చెక్ చేయండి."
            )

        if test_audio:

            st.audio(
                test_audio,
                format="audio/mp3",
                autoplay=True
            )

        else:
            st.error("Voice audio could not be generated.")

    except Exception as voice_error:
        st.error(f"Voice Test Error: {voice_error}")


# ==========================================
# MARKET DATA
# ==========================================

@st.cache_data(ttl=15, show_spinner=False)
def load_market_data(symbol):

    raw_data = get_market_data(symbol)

    if raw_data is None or raw_data.empty:
        return pd.DataFrame()

    return calculate_indicators(raw_data)


if refresh:
    st.cache_data.clear()


# ==========================================
# NEWS CACHE
# ==========================================

@st.cache_data(ttl=300, show_spinner=False)
def load_market_news():
    return get_market_news(hours=24, limit=20)


# ==========================================
# SIGNAL HELPERS
# ==========================================

def get_signal_side(signal):

    if signal in ("BUY", "STRONG BUY"):
        return "BUY"

    if signal in ("SELL", "STRONG SELL"):
        return "SELL"

    return None


def safe_float(value):

    try:
        result = float(value)

        if pd.isna(result):
            return None

        return result

    except (TypeError, ValueError):
        return None


# ==========================================
# MAIN DASHBOARD
# ==========================================

try:

    with st.spinner("JARVIS is collecting market data..."):

        df = load_market_data(selected_symbol)

    if df is None or df.empty:

        st.error("Market data is not available.")
        st.stop()


    # ======================================
    # REQUIRED COLUMNS
    # ======================================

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

        st.error(
            "Missing indicators: " + ", ".join(missing)
        )
        st.stop()


    if len(df) < 35:

        st.warning("Not enough candles for reliable indicator calculations.")
        st.stop()


    latest = df.iloc[-1]

    previous = (
        df.iloc[-2]
        if len(df) > 1
        else latest
    )


    # ======================================
    # SIGNAL GENERATION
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

    previous_signal = market_state["last_signal"]

    signal_changed = signal != previous_signal

    previous_side = get_signal_side(
        previous_signal or "WAIT"
    )


    # ======================================
    # ENTRY, TARGET & STOP LOSS
    # ======================================

    entry_price = safe_float(latest["Close"])
    atr_value = safe_float(latest["ATR"])

    setup = market_state["setup"]

    target_alert_audio = None

    current_candle = str(latest.name)


    # ======================================
    # TARGET / STOP LOSS MONITOR
    # ======================================

    if setup is not None and setup["status"] == "OPEN":

        if current_candle != setup["created_candle"]:

            candle_high = safe_float(latest["High"])
            candle_low = safe_float(latest["Low"])

            target_hit = False
            stop_hit = False

            if candle_high is not None and candle_low is not None:

                if setup["side"] == "BUY":

                    target_hit = (
                        candle_high >= setup["target"]
                    )

                    stop_hit = (
                        candle_low <= setup["stop"]
                    )

                elif setup["side"] == "SELL":

                    target_hit = (
                        candle_low <= setup["target"]
                    )

                    stop_hit = (
                        candle_high >= setup["stop"]
                    )

                alert_message = None

                if target_hit and stop_hit:

                    setup["status"] = "BOTH LEVELS TOUCHED"

                    alert_message = (
                        "టార్గెట్ మరియు స్టాప్ లాస్ రెండూ తాకాయి. "
                        "ఏది ముందుగా తాకిందో నిర్ధారించలేము. "
                        "దయచేసి చెక్ చేయండి."
                    )

                elif target_hit:

                    setup["status"] = "TARGET HIT"

                    alert_message = (
                        "టార్గెట్ హిట్ అయింది. "
                        "దయచేసి మీ పొజిషన్ చెక్ చేయండి."
                    )

                elif stop_hit:

                    setup["status"] = "STOP LOSS HIT"

                    alert_message = (
                        "స్టాప్ లాస్ హిట్ అయింది. "
                        "దయచేసి మీ పొజిషన్ చెక్ చేయండి."
                    )

                if alert_message:

                    try:

                        target_alert_audio = generate_voice(
                            alert_message
                        )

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
        setup is None
        or setup["status"] != "OPEN"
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
        and new_direction_signal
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

            "last_checked_candle": current_candle
        }


    # ======================================
    # UPDATE LAST SIGNAL
    # ======================================

    market_state["last_signal"] = signal

    setup = market_state["setup"]


    # ======================================
    # SIGNAL VOICE ALERT
    # ======================================

    voice_messages = {

        "STRONG BUY":
            "స్ట్రాంగ్ బై సిగ్నల్ వచ్చింది. BUY చేయడానికి సిద్ధంగా ఉండండి.",

        "BUY":
            "బై కన్ఫర్మ్ సిగ్నల్ వచ్చింది. BUY చేయండి.",

        "STRONG SELL":
            "స్ట్రాంగ్ సెల్ సిగ్నల్ వచ్చింది. SELL చేయడానికి సిద్ధంగా ఉండండి.",

        "SELL":
            "సెల్ కన్ఫర్మ్ సిగ్నల్ వచ్చింది. SELL చేయండి.",

        "WAIT":
            "ప్రస్తుతం వెయిట్ చేయండి. స్పష్టమైన సిగ్నల్ లేదు."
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
    # DISPLAY ENTRY / TARGET / STOP LOSS
    # ======================================

    st.subheader("🎯 JARVIS Entry, Target & Stop Loss")

    if setup is not None:

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Entry Price",
            f"{setup['entry']:,.2f}"
        )

        col2.metric(
            "Target Price",
            f"{setup['target']:,.2f}"
        )

        col3.metric(
            "Stop Loss",
            f"{setup['stop']:,.2f}"
        )

        if setup["status"] == "OPEN":

            st.info(
                f"Monitoring active: {setup['side']} Paper Setup"
            )

        elif setup["status"] == "TARGET HIT":

            st.success("🎯 TARGET HIT")

        elif setup["status"] == "STOP LOSS HIT":

            st.error("🛑 STOP LOSS HIT")

        elif setup["status"] == "BOTH LEVELS TOUCHED":

            st.warning(
                "Target and Stop Loss both touched in the same candle. "
                "Order of touch is unknown."
            )

    else:

        st.info(
            "WAIT Signal - ప్రస్తుతం Entry, Target, Stop Loss లేవు."
        )

        if atr_value is None or atr_value <= 0:
            st.warning("ATR data is not available.")


    if target_alert_audio:

        st.audio(
            target_alert_audio,
            format="audio/mp3",
            autoplay=True
        )


    st.caption(
        "Paper monitoring only. Alerts are based on available "
        "5-minute candle High/Low data."
    )


    # ======================================
    # MARKET OVERVIEW
    # ======================================

    st.subheader(f"📊 {selected_market} Overview")

    close_value = safe_float(latest["Close"])
    ema9_value = safe_float(latest["EMA_9"])
    ema21_value = safe_float(latest["EMA_21"])
    rsi_value = safe_float(latest["RSI"])
    macd_value = safe_float(latest["MACD"])
    vwap_value = safe_float(latest["VWAP"])

    previous_close = safe_float(previous["Close"])

    if close_value is None or previous_close is None:

        st.error("Invalid price data received.")
        st.stop()

    change = close_value - previous_close

    change_pct = (
        change / previous_close * 100
        if previous_close != 0
        else 0
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Close",
        f"{close_value:,.2f}",
        f"{change:+,.2f} ({change_pct:+.2f}%)"
    )

    c2.metric(
        "EMA 9",
        f"{ema9_value:,.2f}" if ema9_value is not None else "N/A"
    )

    c3.metric(
        "EMA 21",
        f"{ema21_value:,.2f}" if ema21_value is not None else "N/A"
    )

    c4.metric(
        "RSI",
        f"{rsi_value:.2f}" if rsi_value is not None else "N/A"
    )

    c5, c6, c7 = st.columns(3)

    c5.metric(
        "MACD",
        f"{macd_value:.2f}" if macd_value is not None else "N/A"
    )

    volume_value = safe_float(latest.get("Volume"))

    c6.metric(
        "Volume",
        f"{volume_value:,.0f}" if volume_value is not None else "N/A"
    )

    c7.metric(
        "VWAP",
        f"{vwap_value:,.2f}" if vwap_value is not None else "N/A"
    )


    # ======================================
    # JARVIS TRADING SIGNAL
    # ======================================

    st.subheader("🤖 JARVIS Trading Signal")

    signal_colors = {

        "STRONG BUY": "🟢",
        "BUY": "🟩",
        "STRONG SELL": "🔴",
        "SELL": "🟥",
        "WAIT": "🟡"
    }

    st.markdown(
        f"## {signal_colors.get(signal, '⚪')} {signal}"
    )

    st.write("**Reason:**", reason)

    if signal in ("BUY", "STRONG BUY"):

        st.success("Bullish confirmation detected.")

    elif signal in ("SELL", "STRONG SELL"):

        st.error("Bearish confirmation detected.")

    else:

        st.warning(
            "No clear confirmation. Please wait."
        )

    st.caption(
        "Signals are technical analysis outputs, not guaranteed predictions."
    )


    # ======================================
    # CHART
    # ======================================

    st.subheader("📈 Candlestick Chart with EMA")

    chart_df = df.tail(120).copy()

    fig = make_subplots(

        rows=3,

        cols=1,

        shared_xaxes=True,

        vertical_spacing=0.04,

        row_heights=[0.58, 0.20, 0.22],

        subplot_titles=(
            "Price + EMA",
            "RSI",
            "MACD"
        )
    )

    fig.add_trace(

        go.Candlestick(

            x=chart_df.index,

            open=chart_df["Open"],

            high=chart_df["High"],

            low=chart_df["Low"],

            close=chart_df["Close"],

            name="Price"
        ),

        row=1,

        col=1
    )

    fig.add_trace(

        go.Scatter(

            x=chart_df.index,

            y=chart_df["EMA_9"],

            name="EMA 9"
        ),

        row=1,

        col=1
    )

    fig.add_trace(

        go.Scatter(

            x=chart_df.index,

            y=chart_df["EMA_21"],

            name="EMA 21"
        ),

        row=1,

        col=1
    )

    fig.add_trace(

        go.Scatter(

            x=chart_df.index,

            y=chart_df["RSI"],

            name="RSI"
        ),

        row=2,

        col=1
    )

    fig.add_hline(
        y=70,
        line_dash="dash",
        row=2,
        col=1
    )

    fig.add_hline(
        y=30,
        line_dash="dash",
        row=2,
        col=1
    )

    fig.add_trace(

        go.Scatter(

            x=chart_df.index,

            y=chart_df["MACD"],

            name="MACD"
        ),

        row=3,

        col=1
    )

    fig.add_trace(

        go.Scatter(

            x=chart_df.index,

            y=chart_df["MACD_Signal"],

            name="MACD Signal"
        ),

        row=3,

        col=1
    )

    fig.update_layout(

        height=850,

        xaxis_rangeslider_visible=False,

        template="plotly_dark"
    )

    st.plotly_chart(
        fig,
        width="stretch"
    )


    # ======================================
    # LATEST MARKET DATA
    # ======================================

    st.subheader("🧾 Latest Market Data")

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

    st.dataframe(
        df.tail(15),
        width="stretch"
    )


    # ======================================
    # MARKET NEWS
    # ======================================

    st.subheader("📰 Market News")

    try:

        news_items = load_market_news()

        if news_items is None or len(news_items) == 0:

            st.info(
                "No market news available right now."
            )

        else:

            for item in news_items[:10]:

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

                    with st.container(border=True):

                        st.caption(
                            f"{category} | {source} | {sentiment}"
                        )

                        st.markdown(f"**{title}**")

                        if published:
                            st.caption(str(published))

                        if link:
                            st.markdown(
                                f"[Read News]({link})"
                            )

                else:

                    st.write(item)

    except Exception as news_error:

        st.warning(
            f"Market news could not be loaded: {news_error}"
        )


    # ======================================
    # FOOTER
    # ======================================

    st.caption(
        "JARVIS AI Trading — Analysis Mode. "
        "Always verify prices and risk before trading."
    )


except Exception as error:

    st.error(
        "JARVIS Dashboard encountered an error."
    )

    st.exception(error)
