
import pandas as pd


def generate_signal(df):

    if df is None or len(df) < 35:
        return {
            "signal": "WAIT",
            "reason": "Insufficient market data"
        }

    latest = df.iloc[-1]

    required = [
        "EMA_9",
        "EMA_21",
        "RSI",
        "MACD",
        "MACD_Signal"
    ]

    if any(col not in df.columns for col in required):
        return {
            "signal": "WAIT",
            "reason": "Indicators missing"
        }

    values = [latest[col] for col in required]

    if any(pd.isna(value) for value in values):
        return {
            "signal": "WAIT",
            "reason": "Indicator data unavailable"
        }

    ema_bullish = latest["EMA_9"] > latest["EMA_21"]
    rsi = latest["RSI"]
    macd = latest["MACD"]
    macd_signal = latest["MACD_Signal"]

    bullish = (
        ema_bullish
        and rsi > 50
        and macd > macd_signal
    )

    strong_bullish = (
        ema_bullish
        and rsi >= 60
        and macd > macd_signal
        and macd > 0
    )

    bearish = (
        latest["EMA_9"] < latest["EMA_21"]
        and rsi < 50
        and macd < macd_signal
    )

    strong_bearish = (
        latest["EMA_9"] < latest["EMA_21"]
        and rsi <= 40
        and macd < macd_signal
        and macd < 0
    )

    if strong_bullish:
        return {
            "signal": "STRONG BUY",
            "reason": "Strong EMA, RSI and MACD bullish confirmation"
        }

    if strong_bearish:
        return {
            "signal": "STRONG SELL",
            "reason": "Strong EMA, RSI and MACD bearish confirmation"
        }

    if bullish:
        return {
            "signal": "BUY",
            "reason": "EMA, RSI and MACD bullish confirmation"
        }

    if bearish:
        return {
            "signal": "SELL",
            "reason": "EMA, RSI and MACD bearish confirmation"
        }

    return {
        "signal": "WAIT",
        "reason": "No clear confirmation"
    }
