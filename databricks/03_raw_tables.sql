USE CATALOG ZOMATO;
USE SCHEMA RAW;

CREATE OR REPLACE TABLE restaurants(
    _idx STRING,
    id STRING,
    name STRING,
    city STRING,
    rating STRING,
    rating_count STRING,
    cost STRING,
    cuisine STRING,
    lic_no STRING,
    link STRING,
    address STRING,
    menu STRING
)
USING DELTA;


CREATE OR REPLACE TABLE users (
    _idx STRING,
    user_id STRING,
    name STRING,
    email STRING,
    password STRING,
    age STRING,
    gender STRING,
    marital_status STRING,
    occupation STRING,
    monthly_income STRING,
    education STRING,
    family_size STRING
)
USING DELTA;


CREATE OR REPLACE TABLE food (
    _idx STRING,
    f_id STRING,
    item STRING,
    veg_or_non_veg STRING
)
USING DELTA;


CREATE OR REPLACE TABLE menu (
    _idx STRING,
    menu_id STRING,
    r_id STRING,
    f_id STRING,
    cuisine STRING,
    price STRING
)
USING DELTA;


CREATE OR REPLACE TABLE orders (
    order_id BIGINT,
    order_timestamp TIMESTAMP_NTZ,
    order_date DATE,
    user_id BIGINT,
    r_id BIGINT,
    restaurant_city STRING,
    cuisine STRING,
    items_count INT,
    sales_qty INT,
    subtotal DECIMAL(18,2),
    discount DECIMAL(18,2),
    delivery_fee DECIMAL(18,2),
    gst DECIMAL(18,2),
    sales_amount DECIMAL(18,2),
    currency STRING,
    payment_method STRING,
    order_status STRING,
    customer_rating DECIMAL(3,2),
    delivery_time_min INT
)
USING DELTA;


CREATE OR REPLACE TABLE order_items (
    order_item_id BIGINT,
    order_id BIGINT,
    r_id BIGINT,
    f_id STRING,
    price DECIMAL(18,2),
    quantity INT,
    line_amount DECIMAL(18,2)
)
USING DELTA;


CREATE OR REPLACE TABLE reviews (
    review_id BIGINT,
    order_id BIGINT,
    user_id BIGINT,
    restaurant_id BIGINT,
    rating DECIMAL(3,2),
    comment STRING,
    review_date DATE
)
USING DELTA;