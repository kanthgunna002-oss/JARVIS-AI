
import yfinance as yf
import pandas as pd


MARKETS = {
    "NIFTY 50": "^NSEI",
    "BANK NIFTY": "^NSEBANK",
    "SENSEX": "^BSESN",
}


def get_market_data(
    symbol="^NSEI",
    period="5d",
    interval="5m"
):
    try:
        if symbol not in MARKETS.values():
            raise ValueError("Unsupported market symbol")

        df = yf.download(
            symbol,
            period=period,
            interval=interval,
            progress=False,
            auto_adjust=False,
            threads=False
        )

        if df is None or df.empty:
            raise ValueError("Market data unavailable")

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        required = ["Open", "High", "Low", "Close", "Volume"]

        for col in required:
            if col not in df.columns:
                raise ValueError(f"Missing column: {col}")

        df = df[required].copy()
        df = df.dropna(
            subset=["Open", "High", "Low", "Close"]
        )

        if df.empty:
            raise ValueError("No valid candles available")

        return df

    except Exception as e:
        raise RuntimeError(
            f"Market data error: {e}"
        ) from e
