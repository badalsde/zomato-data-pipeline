
SELECT
    r.review_id,
    r.order_id,
    TRY_CAST(r.user_id AS BIGINT) AS customer_id,
    CAST(r.restaurant_id AS STRING) AS restaurant_id,
    TRY_CAST(r.rating AS INT) AS rating,
    CAST(r.comment AS STRING) AS comment,
    TRY_CAST(r.review_date AS DATE) AS review_date,
    res.city AS city

FROM {{ source('raw', 'reviews') }} r

LEFT JOIN {{ ref('stg_restaurants') }} res
    ON TRY_CAST(r.restaurant_id AS BIGINT) = res.restaurant_id

WHERE r.comment IS NOT NULL