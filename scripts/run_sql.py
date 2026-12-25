import sqlite3
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "market_risk.db"
SQL_DIR = PROJECT_ROOT / "sql"


def run_sql_scripts(conn: sqlite3.Connection) -> list[str]:
    # Run numbered SQL files in order so dependent views build cleanly
    executed = []
    for sql_file in sorted(SQL_DIR.glob("*.sql")):
        conn.executescript(sql_file.read_text(encoding="utf-8"))
        executed.append(sql_file.name)
    return executed


def main() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        executed = run_sql_scripts(conn)

        stray_vix = pd.read_sql_query(
            """
            SELECT v.date AS stray_vix_date, ROUND(v.close, 2) AS vix_close
            FROM fact_daily_prices v
            LEFT JOIN fact_daily_prices s
                ON v.date = s.date AND s.ticker = 'SPY'
            WHERE v.ticker = '^VIX' AND s.date IS NULL
            ORDER BY v.date;
            """,
            conn,
        )

        missing_btc = pd.read_sql_query(
            """
            SELECT s.date AS missing_btc_date
            FROM fact_daily_prices s
            LEFT JOIN fact_daily_prices b
                ON s.date = b.date AND b.ticker = 'BTC-USD'
            WHERE s.ticker = 'SPY'
                AND s.close IS NOT NULL
                AND b.date IS NULL
            ORDER BY s.date;
            """,
            conn,
        )

        missing_cpi = pd.read_sql_query(
            """
            SELECT f.date AS missing_cpi_month
            FROM fact_macro f
            LEFT JOIN fact_macro c
                ON f.date = c.date AND c.series_id = 'CPIAUCSL'
            WHERE f.series_id = 'FEDFUNDS' AND c.date IS NULL
            ORDER BY f.date;
            """,
            conn,
        )

        alignment_check = pd.read_sql_query(
            """
            SELECT
                ticker,
                COUNT(*) AS trading_days,
                MIN(date) AS start_date,
                MAX(date) AS end_date,
                SUM(close_price IS NULL) AS null_close,
                SUM(daily_return IS NULL) AS null_return,
                SUM(vix_close IS NULL) AS null_vix
            FROM v_clean_returns
            GROUP BY ticker
            ORDER BY ticker;
            """,
            conn,
        )

        regime_summary = pd.read_sql_query(
            "SELECT * FROM v_regime_summary;",
            conn,
        )

    print("Executed SQL scripts:", ", ".join(executed), "\n")

    print("=== DATA QUALITY CHECKS ===")
    print("\n1. Misaligned ^VIX dates (dropped by SPY calendar anchor):")
    print(stray_vix.to_string(index=False) if not stray_vix.empty else "None")

    print("\n2. SPY trading days missing from BTC-USD:")
    print(missing_btc.to_string(index=False) if not missing_btc.empty else "None")

    print("\n3. Missing CPIAUCSL months vs FEDFUNDS:")
    print(missing_cpi.to_string(index=False) if not missing_cpi.empty else "None")

    print("\n4. Clean returns alignment & NULL check (v_clean_returns):")
    print(alignment_check.to_string(index=False))

    print("\n=== VOLATILITY REGIME SUMMARY (v_regime_summary) ===")
    print(regime_summary.to_string(index=False))


if __name__ == "__main__":
    main()
