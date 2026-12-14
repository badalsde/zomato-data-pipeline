
-- Parse messy dimension data

SELECT
    TRY_CAST(id AS BIGINT) AS restaurant_id,
    name AS restaurant_name,

    TRIM(REGEXP_EXTRACT(city, '[^,]+$', 0)) AS city,

    TRY_CAST(
        NULLIF(rating, '--') AS DECIMAL(3,1)
    ) AS rating,

    TRY_CAST(
        REPLACE(
            REGEXP_EXTRACT(rating_count, '[0-9,]+', 0),
            ',',
            ''
        ) AS BIGINT
    ) AS rating_count,

    TRY_CAST(
        REGEXP_EXTRACT(cost, '[0-9]+', 0) AS BIGINT
    ) AS cost_for_two,

    cuisine,
    lic_no AS license_no

FROM {{ source('raw', 'restaurants') }}

WHERE TRY_CAST(id AS BIGINT) IS NOT NULL