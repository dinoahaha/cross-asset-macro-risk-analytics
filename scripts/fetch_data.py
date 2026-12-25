import sqlite3
from pathlib import Path
import pandas as pd
import yfinance as yf

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "market_risk.db"

ASSETS = [
    ("SPY", "SPDR S&P 500 ETF", "Equity", "US Broad Market"),
    ("QQQ", "Invesco QQQ Trust", "Equity", "US Tech / Growth"),
    ("GLD", "SPDR Gold Shares", "Commodity", "Safe Haven"),
    ("TLT", "iShares 20+ Year Treasury Bond", "Fixed Income", "Long-Duration Bonds"),
    ("^VIX", "CBOE Volatility Index", "Volatility", "Market Fear Gauge"),
    ("BTC-USD", "Bitcoin USD", "Crypto", "High-Beta Alternative"),
]

START_DATE = "2015-01-01"
# Lock snapshot to latest full FRED month for 100% reproducible Excel/BI validation
END_DATE = "2026-11-30"


def fetch_market_data() -> pd.DataFrame:
    # Pad yfinance end date because it is exclusive and UTC/NY boundaries differ
    yf_end = (pd.Timestamp(END_DATE) + pd.Timedelta(days=2)).strftime("%Y-%m-%d")
    records = []
    for ticker, *_ in ASSETS:
        print(f"Downloading {ticker}...")
        # Use auto_adjust=True for split/dividend-adjusted total return prices
        df = yf.Ticker(ticker).history(start=START_DATE, end=yf_end, auto_adjust=True)
        if df.empty:
            continue
        df = df.reset_index()
        # Strip timezones so US equity and 24/7 crypto dates align cleanly
        df["date"] = (
            pd.to_datetime(df["Date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d")
        )
        df["ticker"] = ticker
        subset = df[["date", "ticker", "Open", "High", "Low", "Close", "Volume"]].copy()
        subset.columns = ["date", "ticker", "open", "high", "low", "close", "volume"]
        subset = subset[
            (subset["date"] >= START_DATE) & (subset["date"] <= END_DATE)
        ].dropna(subset=["close"])
        subset = subset.drop_duplicates(subset=["date", "ticker"]).sort_values("date")
        records.append(subset)
    return pd.concat(records, ignore_index=True)


def fetch_fred_series(series_id: str) -> pd.DataFrame:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    print(f"Downloading FRED {series_id}...")
    df = pd.read_csv(url, names=["date", "value"], header=0)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df[(df["date"] >= START_DATE) & (df["date"] <= END_DATE)].dropna(
        subset=["value"]
    )
    df["series_id"] = series_id
    return df[["date", "series_id", "value"]]


def main() -> None:
    dim_assets = pd.DataFrame(
        ASSETS, columns=["ticker", "asset_name", "asset_class", "portfolio_role"]
    )
    fact_prices = fetch_market_data()
    fact_macro = pd.concat(
        [fetch_fred_series("FEDFUNDS"), fetch_fred_series("CPIAUCSL")],
        ignore_index=True,
    )

    fact_prices.to_csv(DATA_DIR / "raw_daily_prices.csv", index=False)
    fact_macro.to_csv(DATA_DIR / "raw_macro.csv", index=False)

    with sqlite3.connect(DB_PATH) as conn:
        dim_assets.to_sql("dim_assets", conn, if_exists="replace", index=False)
        fact_prices.to_sql("fact_daily_prices", conn, if_exists="replace", index=False)
        fact_macro.to_sql("fact_macro", conn, if_exists="replace", index=False)

    print(f"\nSaved to {DB_PATH}")
    print(fact_prices.groupby("ticker")["date"].agg(["count", "min", "max"]))


if __name__ == "__main__":
    main()
