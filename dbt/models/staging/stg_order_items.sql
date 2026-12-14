
SELECT
    order_item_id,
    order_id,
    TRY_CAST(r_id AS BIGINT) AS restaurant_id,
    f_id,
    TRY_CAST(price AS DECIMAL(10, 2)) AS price,
    TRY_CAST(quantity AS BIGINT) AS quantity,
    TRY_CAST(line_amount AS DECIMAL(10, 2)) AS line_amount

FROM {{ source('raw', 'order_items') }}
