DROP VIEW IF EXISTS v_regime_summary;

CREATE VIEW v_regime_summary AS
-- Summarize asset performance and tail behavior across VIX volatility regimes
SELECT
	ticker,
	asset_class,
	market_regime,
	COUNT(*) AS trading_days,
	ROUND(AVG(daily_return) * 100, 3) AS avg_daily_return_pct,
	ROUND(MIN(daily_return) * 100, 2) AS worst_day_pct,
	ROUND(MAX(daily_return) * 100, 2) AS best_day_pct,
	ROUND(AVG(CASE WHEN daily_return < 0 THEN 1.0 ELSE 0.0 END) * 100, 2) AS down_days_pct
FROM v_clean_returns
WHERE market_regime IS NOT NULL
GROUP BY ticker, asset_class, market_regime
ORDER BY market_regime, ticker;
