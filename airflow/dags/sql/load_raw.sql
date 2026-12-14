COPY INTO zomato.raw.restaurants
FROM 's3://badal-zomato-input-data/raw/restaurants/'
FILEFORMAT = CSV
FORMAT_OPTIONS (
    'header' = 'true',
    'delimiter' = ',',
    'quote' = '"',
    'inferSchema' = 'true'
);


COPY INTO zomato.raw.users
FROM (
    SELECT CAST(NULL AS STRING) AS _idx,
           CAST(user_id AS STRING) AS user_id,
           name,
           email,
           password,
           CAST(`Age` AS STRING) AS age,
           `Gender` AS gender,
           `Marital Status` AS marital_status,
           `Occupation` AS occupation,
           `Monthly Income` AS monthly_income,
           `Educational Qualifications` AS education,
           CAST(`Family size` AS STRING) AS family_size
    FROM 's3://badal-zomato-input-data/raw/users/'
)
FILEFORMAT = CSV
FORMAT_OPTIONS(
    'header'='true',
    'delimiter'=',',
    'quote'='"',
    'inferSchema'='true'
);


COPY INTO zomato.raw.food
FROM 's3://badal-zomato-input-data/raw/food/'
FILEFORMAT = CSV
FORMAT_OPTIONS(
    'header'='true',
    'delimiter'=',',
    'quote'='"',
    'inferSchema'='true'
);

COPY INTO zomato.raw.menu
FROM (
    SELECT CAST(NULL AS STRING) AS _idx,
           menu_id,
           CAST(r_id AS STRING) AS r_id,
           f_id,
           cuisine,
           price
    FROM 's3://badal-zomato-input-data/raw/menu/'
)
FILEFORMAT = CSV
FORMAT_OPTIONS(
    'header'='true',
    'delimiter'=',',
    'quote'='"',
    'inferSchema'='true'
);


COPY INTO zomato.raw.orders
FROM (
    SELECT CAST(order_id AS BIGINT) AS order_id,
           CAST(order_timestamp AS TIMESTAMP_NTZ) AS order_timestamp,
           CAST(order_date AS DATE) AS order_date,
           CAST(user_id AS BIGINT) AS user_id,
           CAST(r_id AS BIGINT) AS r_id,
           restaurant_city,
           cuisine,
           CAST(items_count AS INT) AS items_count,
           CAST(sales_qty AS INT) AS sales_qty,
           CAST(subtotal AS DECIMAL(18,2)) AS subtotal,
           CAST(discount AS DECIMAL(18,2)) AS discount,
           CAST(delivery_fee AS DECIMAL(18,2)) AS delivery_fee,
           CAST(gst AS DECIMAL(18,2)) AS gst,
           CAST(sales_amount AS DECIMAL(18,2)) AS sales_amount,
           currency,
           payment_method,
           order_status,
           CAST(customer_rating AS DECIMAL(3,2)) AS customer_rating,
           CAST(delivery_time_min AS INT) AS delivery_time_min
    FROM 's3://badal-zomato-input-data/raw/orders/'
)
FILEFORMAT = CSV
FORMAT_OPTIONS(
    'header'='true',
    'delimiter'=',',
    'quote'='"',
    'inferSchema'='true'
);

COPY INTO zomato.raw.order_items
FROM (
    SELECT CAST(order_item_id AS BIGINT) AS order_item_id,
           CAST(order_id AS BIGINT) AS order_id,
           CAST(r_id AS BIGINT) AS r_id,
           f_id,
           CAST(price AS DECIMAL(18,2)) AS price,
           CAST(quantity AS INT) AS quantity,
           CAST(line_amount AS DECIMAL(18,2)) AS line_amount
    FROM 's3://badal-zomato-input-data/raw/order_items/'
)
FILEFORMAT = CSV
FORMAT_OPTIONS(
    'header'='true',
    'delimiter'=',',
    'quote'='"',
    'inferSchema'='true'
);

COPY INTO zomato.raw.reviews
FROM (
    SELECT CAST(review_id AS BIGINT) AS review_id,
           CAST(order_id AS BIGINT) AS order_id,
           CAST(user_id AS BIGINT) AS user_id,
           CAST(restaurant_id AS BIGINT) AS restaurant_id,
           CAST(rating AS DECIMAL(3,2)) AS rating,
           comment,
           CAST(review_date AS DATE) AS review_date
    FROM 's3://badal-zomato-input-data/raw/reviews/'
)
FILEFORMAT = CSV
FORMAT_OPTIONS(
    'header'='true',
    'delimiter'=',',
    'quote'='"',
    'inferSchema'='true'
);
