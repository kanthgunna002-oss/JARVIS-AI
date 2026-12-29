import pandas as pd

from ta.trend import EMAIndicator, MACD
from ta.momentum import RSIIndicator
from ta.volatility import AverageTrueRange


def calculate_indicators(df):

    if df is None or df.empty:
        raise ValueError("Market data is empty")

    df = df.copy()

    # Handle Yahoo Finance MultiIndex columns
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    required = ["Open", "High", "Low", "Close", "Volume"]

    for col in required:
        if col not in df.columns:
            raise ValueError(f"Missing market data column: {col}")

        df[col] = pd.to_numeric(df[col], errors="coerce")

    # EMA 9
    df["EMA_9"] = EMAIndicator(
        close=df["Close"],
        window=9
    ).ema_indicator()

    # EMA 21
    df["EMA_21"] = EMAIndicator(
        close=df["Close"],
        window=21
    ).ema_indicator()

    # RSI
    df["RSI"] = RSIIndicator(
        close=df["Close"],
        window=14
    ).rsi()

    # MACD
    macd = MACD(close=df["Close"])

    df["MACD"] = macd.macd()
    df["MACD_Signal"] = macd.macd_signal()
    df["MACD_Hist"] = macd.macd_diff()

    # ATR - Target and Stop Loss calculation
    atr = AverageTrueRange(
        high=df["High"],
        low=df["Low"],
        close=df["Close"],
        window=14
    )

    df["ATR"] = atr.average_true_range()

    # VWAP
    typical_price = (
        df["High"] + df["Low"] + df["Close"]
    ) / 3

    cumulative_volume = df["Volume"].cumsum()

    df["VWAP"] = (
        (typical_price * df["Volume"]).cumsum()
        / cumulative_volume.replace(0, float("nan"))
    )

    return df