SELECT
    menu_id,
    TRY_CAST(r_id AS BIGINT) AS restaurant_id,
    f_id,
    cuisine,
    TRY_CAST(price AS DECIMAL(10, 2)) AS price
FROM {{source('raw', 'menu')}}
WHERE menu_id IS NOT NULL AND TRY_CAST(price AS DECIMAL(10, 2)) > 0