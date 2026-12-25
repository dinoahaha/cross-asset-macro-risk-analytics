DROP VIEW IF EXISTS v_clean_returns;

CREATE VIEW v_clean_returns AS
WITH trading_calendar AS (
	-- Anchor to valid US equity trading days to drop crypto weekends and stray VIX dates
	SELECT date
	FROM fact_daily_prices
	WHERE ticker = 'SPY'
		AND close IS NOT NULL
),
aligned_prices AS (
	SELECT
		p.date,
		p.ticker,
		a.asset_class,
		p.close,
		LAG(p.close) OVER (PARTITION BY p.ticker ORDER BY p.date) AS prev_close
	FROM fact_daily_prices p
	INNER JOIN trading_calendar c ON p.date = c.date
	INNER JOIN dim_assets a ON p.ticker = a.ticker
	WHERE p.ticker != '^VIX'
		AND p.close IS NOT NULL
),
vix_regime AS (
	SELECT
		date,
		close AS vix_close,
		CASE
			WHEN close >= 20 THEN 'High Vol (VIX >= 20)'
			ELSE 'Normal Vol (VIX < 20)'
		END AS market_regime
	FROM fact_daily_prices
	WHERE ticker = '^VIX'
		AND close IS NOT NULL
)
SELECT
	ap.date,
	ap.ticker,
	ap.asset_class,
	ap.close AS close_price,
	(ap.close - ap.prev_close) / NULLIF(ap.prev_close, 0) AS daily_return,
	vr.vix_close,
	vr.market_regime
FROM aligned_prices ap
LEFT JOIN vix_regime vr ON ap.date = vr.date
WHERE ap.prev_close IS NOT NULL;
