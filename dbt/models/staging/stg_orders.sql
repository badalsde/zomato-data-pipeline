
SELECT
    order_id,
    order_timestamp,
    order_date,
    TRY_CAST(user_id AS BIGINT) AS customer_id,
    TRY_CAST(r_id AS BIGINT) AS restaurant_id,

    TRIM(
        REGEXP_EXTRACT(restaurant_city, '[^,]+$', 0)
    ) AS city,

    cuisine,
    TRY_CAST(items_count AS INT) AS items_count,
    TRY_CAST(sales_qty AS INT) AS sales_qty,

    TRY_CAST(subtotal AS DECIMAL(12,2)) AS subtotal,
    TRY_CAST(discount AS DECIMAL(12,2)) AS discount,
    TRY_CAST(delivery_fee AS DECIMAL(12,2)) AS delivery_fee,
    TRY_CAST(gst AS DECIMAL(12,2)) AS gst,
    TRY_CAST(sales_amount AS DECIMAL(12,2)) AS sales_amount,

    currency,
    payment_method,
    order_status,

    (order_status = 'Delivered') AS is_delivered,

    TRY_CAST(customer_rating AS DECIMAL(3,1)) AS customer_rating,
    TRY_CAST(delivery_time_min AS INT) AS delivery_time_min

FROM {{ source('raw', 'orders') }}
