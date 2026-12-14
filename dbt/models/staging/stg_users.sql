
SELECT
    TRY_CAST(user_id AS BIGINT) AS customer_id,
    name AS customer_name,
    LOWER(email) AS email,
    TRY_CAST(age AS INT) AS age,
    gender,
    marital_status,
    occupation,
    monthly_income AS income_band,
    education,
    TRY_CAST(family_size AS INT) AS family_size

FROM {{ source('raw', 'users') }}

WHERE TRY_CAST(user_id AS BIGINT) IS NOT NULL
