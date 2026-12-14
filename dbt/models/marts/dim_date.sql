
WITH spine AS (
    SELECT
        EXPLODE(
            SEQUENCE(
                DATE '2026-01-01',
                DATE '2027-12-31',
                INTERVAL 1 DAY
            )
        ) AS date_day
)

SELECT
    date_day,
    YEAR(date_day) AS year,
    MONTH(date_day) AS month,
    DATE_FORMAT(date_day, 'MMMM') AS month_name,
    DATE_FORMAT(date_day, 'EEEE') AS day_name,

    (DAYOFWEEK(date_day) IN (1, 7)) AS is_weekend

FROM spine
