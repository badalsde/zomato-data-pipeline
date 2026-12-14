
import os
import json
import pandas as pd
import streamlit as st
import sqlglot
from sqlglot import exp

from databricks import sql
from google import genai
from dotenv import load_dotenv


# ==================================================
# 1. CONFIGURATION
# ==================================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY not found in environment")

client = genai.Client(api_key=GEMINI_API_KEY)

CHAT_MODEL = "gemini-2.5-flash"

DATABRICKS_CATALOG = "zomato"
DATABRICKS_SCHEMA = "staging"

MAX_ROWS = 100


# ==================================================
# 2. EXAMPLE QUESTIONS
# ==================================================

EXAMPLE_QUESTIONS = [
    "Top 10 cities by GMV",
    "Which cuisine has the most orders?",
    "Average delivery time by city, worst first",
    "Cancel rate by payment method",
    "Top 5 restaurants by revenue in Bangalore",
    "Which customer age segment places the most orders?"
]


# ==================================================
# 3. DATABASE SCHEMA
# ==================================================

SCHEMA = """
You are working with a Zomato analytics database
in Databricks SQL.

IMPORTANT DATABASE INFORMATION:

Catalog: zomato
Schema: staging

All approved tables are located in:
zomato.staging

Always use fully qualified table names.
Never use bare table names.

AVAILABLE TABLES:

1. FACT_ORDERS

Fully qualified name:
zomato.staging.fact_orders

Grain: One record per order.

Columns:
order_id, order_timestamp, order_date, customer_id,
restaurant_id, city, cuisine, payment_method,
order_status, is_delivered, items_count, sales_qty,
subtotal, discount, delivery_fee, gst, sales_amount,
customer_rating, delivery_time_min

Description:
Contains detailed order-level transactional data,
including order status, sales, discounts, delivery
charges, customer ratings, and delivery duration.

2. DIM_RESTAURANT

Fully qualified name:
zomato.staging.dim_restaurant

Grain: One record per restaurant.

Columns:
restaurant_id, restaurant_name, city, cuisine,
rating, rating_count, cost_for_two

Description:
Contains restaurant attributes, location, cuisine,
ratings, review counts, and average cost for two.

3. DIM_CUSTOMER

Fully qualified name:
zomato.staging.dim_customer

Grain: One record per customer.

Columns:
customer_id, customer_name, email, age, age_segment,
gender, marital_status, occupation, income_band,
education, family_size

Description:
Contains customer demographic and socioeconomic
attributes.

4. MART_DAILY_CITY_REVENUE

Fully qualified name:
zomato.staging.mart_daily_city_revenue

Grain: One record per city per day.

Columns:
order_date, city, orders, delivered_orders,
cancel_rate, gmv, aov

Description:
Contains daily city-level order and revenue metrics.

5. MART_RESTAURANT_PERFORMANCE

Fully qualified name:
zomato.staging.mart_restaurant_performance

Grain: One record per restaurant.

Columns:
restaurant_id, restaurant_name, city, cuisine,
orders, revenue, avg_customer_rating, avg_delivery_min

Description:
Contains aggregated restaurant performance metrics.

6. MART_DELIVERY_SLA

Fully qualified name:
zomato.staging.mart_delivery_sla

Grain: One record per city per order hour.

Columns:
city, order_hour, delivered_orders, p50, p90

Description:
Contains delivery-time percentiles by city and order hour.

BUSINESS RULES:

1. REVENUE

- GMV represents revenue from delivered orders only.
- Prefer MART_DAILY_CITY_REVENUE.gmv for daily city revenue.
- Use MART_RESTAURANT_PERFORMANCE.revenue for restaurant revenue.
- Do not assume sales_amount and gmv are interchangeable.

2. ORDER METRICS

- Use MART_DAILY_CITY_REVENUE for daily city-level metrics.
- Use FACT_ORDERS for detailed order-level analysis.
- Distinguish total orders from delivered orders.

3. RESTAURANT ANALYSIS

- Prefer MART_RESTAURANT_PERFORMANCE for restaurant rankings,
  revenue, ratings, and delivery performance.
- Use DIM_RESTAURANT for additional restaurant attributes.

4. DELIVERY PERFORMANCE

- Prefer MART_DELIVERY_SLA for delivery percentile analysis.
- p50 represents median delivery time.
- p90 represents the 90th-percentile delivery time.

5. CUSTOMER ANALYSIS

- Use DIM_CUSTOMER for customer demographics.
- Join DIM_CUSTOMER to FACT_ORDERS using customer_id.

6. JOIN RULES

- FACT_ORDERS.restaurant_id joins to DIM_RESTAURANT.restaurant_id.
- FACT_ORDERS.customer_id joins to DIM_CUSTOMER.customer_id.
- Avoid unnecessary joins.
- Use explicit JOIN conditions.

7. QUERY PRIORITY

City revenue and daily order trends:
zomato.staging.mart_daily_city_revenue

Restaurant performance and rankings:
zomato.staging.mart_restaurant_performance

Delivery performance:
zomato.staging.mart_delivery_sla

Customer demographics:
zomato.staging.dim_customer

Detailed transactional analysis:
zomato.staging.fact_orders

Restaurant attributes:
zomato.staging.dim_restaurant

8. SQL RULES

- Generate read-only SELECT queries only.
- CTEs using WITH are permitted.
- Never generate INSERT, UPDATE, DELETE, DROP,
  ALTER, TRUNCATE, CREATE, MERGE, or other
  data-modifying statements.
- Use Databricks SQL syntax.
- Avoid SELECT *.
- Use GROUP BY for aggregations.
- Use ORDER BY for rankings.
- Use LIMIT 100 or less unless the user asks
  for a single aggregate result.
- Use appropriate date filters when specified.
- Never assume a date range if none is specified.

IMPORTANT:
Only use the six tables listed above.
Always qualify them with zomato.staging.
Do not reference STG_REVIEWS or any other table.
"""


# ==================================================
# 4. GEMINI SYSTEM PROMPT
# ==================================================

SYSTEM_PROMPT = f"""
You are an expert Databricks SQL analyst.

Convert the user's natural-language question into
one valid Databricks SQL query.

STRICT INSTRUCTIONS:

1. Generate exactly one read-only SQL query.
2. Only SELECT statements and SELECT queries using
   CTEs are allowed.
3. Use only approved tables and columns.
4. Always use fully qualified table names.
5. Every physical table must use the
   zomato.staging schema.
6. Use correct Databricks SQL syntax.
7. Never invent columns or table relationships.
8. Prefer MART tables whenever appropriate.
9. Use meaningful column aliases.
10. Add LIMIT 100 or less unless the question
    requests a single aggregate.
11. Do not include Markdown code fences.
12. Do not include explanations outside JSON.

RESPONSE FORMAT:

Return valid JSON in exactly this structure:

{{
    "sql": "SELECT ..."
}}

DATABASE SCHEMA AND BUSINESS RULES:

{SCHEMA}
"""


# ==================================================
# 5. DATABRICKS CONNECTION
# ==================================================

def get_connection():

    required_vars = [
        "DATABRICKS_HOST",
        "DATABRICKS_HTTP_PATH",
        "DATABRICKS_TOKEN"
    ]

    missing = [
        var for var in required_vars
        if not os.getenv(var)
    ]

    if missing:
        raise ValueError(
            f"Missing Databricks variables: {missing}"
        )

    return sql.connect(
        server_hostname=os.getenv("DATABRICKS_HOST"),
        http_path=os.getenv("DATABRICKS_HTTP_PATH"),
        access_token=os.getenv("DATABRICKS_TOKEN")
    )


# ==================================================
# 6. GENERATE SQL USING GEMINI
# ==================================================

def generate_sql(question):

    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=f"""
        {SYSTEM_PROMPT}

        USER QUESTION:
        {question}
        """,
        config={
            "temperature": 0,
            "response_mime_type": "application/json"
        }
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response.")

    try:
        result = json.loads(response.text)

    except json.JSONDecodeError:
        raise ValueError(
            "Gemini did not return valid JSON."
        )

    sql_query = result.get("sql")

    if not isinstance(sql_query, str) or not sql_query.strip():
        raise ValueError(
            "Gemini did not return a valid SQL query."
        )

    return sql_query.strip().rstrip(";")


# ==================================================
# 7. VALIDATE GENERATED SQL
# ==================================================

ALLOWED_TABLES = {
    "FACT_ORDERS",
    "DIM_RESTAURANT",
    "DIM_CUSTOMER",
    "MART_DAILY_CITY_REVENUE",
    "MART_RESTAURANT_PERFORMANCE",
    "MART_DELIVERY_SLA"
}


def is_safe(sql_query):

    try:

        # Parse SQL using Databricks dialect
        statements = sqlglot.parse(
            sql_query,
            read="databricks"
        )

        # Exactly one statement
        if len(statements) != 1:
            return False, "Only one SQL statement is allowed."

        parsed = statements[0]

        # Allow only read-only query structures
        allowed_types = (
            exp.Select,
            exp.Union,
            exp.Intersect,
            exp.Except
        )

        if not isinstance(parsed, allowed_types):
            return False, "Only SELECT queries are permitted."

        # Identify CTE names
        cte_names = {
            cte.alias_or_name.upper()
            for cte in parsed.find_all(exp.CTE)
        }

        # Validate referenced tables
        for table in parsed.find_all(exp.Table):

            table_name = table.name.upper()

            # CTE references are allowed
            if table_name in cte_names:
                continue

            # Check table allowlist
            if table_name not in ALLOWED_TABLES:
                return False, (
                    f"Table not approved: {table_name}"
                )

            # Check catalog and schema
            catalog = (table.catalog or "").lower()
            schema = (table.db or "").lower()

            if catalog != DATABRICKS_CATALOG:
                return False, (
                    "Only the zomato catalog is allowed."
                )

            if schema != DATABRICKS_SCHEMA:
                return False, (
                    "Only the staging schema is allowed."
                )

        return True, "SQL validation successful."

    except Exception as e:

        return False, f"SQL validation failed: {str(e)}"


# ==================================================
# 8. EXECUTE QUERY IN DATABRICKS
# ==================================================

def run_query(sql_query):

    conn = get_connection()
    cursor = conn.cursor()

    try:

        cursor.execute(sql_query)

        rows = cursor.fetchall()

        columns = [
            description[0]
            for description in cursor.description
        ]

        df = pd.DataFrame(
            rows,
            columns=columns
        )

        return df

    finally:

        cursor.close()
        conn.close()


# ==================================================
# 9. STREAMLIT CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Zomato NL2SQL",
    page_icon="🍽️",
    layout="wide"
)

st.title("🍽️ Chat with your Zomato Data")

st.caption(
    f"Ask questions in English. "
    f"{CHAT_MODEL} generates SQL and Databricks executes it."
)


# ==================================================
# 10. SIDEBAR
# ==================================================

with st.sidebar:

    st.header("Example Questions")

    for i, example in enumerate(EXAMPLE_QUESTIONS):

        if st.button(
            example,
            key=f"example_{i}",
            use_container_width=True
        ):

            st.session_state["user_question"] = example


# ==================================================
# 11. USER INPUT
# ==================================================

question = st.text_input(
    "Enter your question:",
    key="user_question",
    placeholder="e.g. Top 10 restaurants by revenue in Bangalore"
)


# ==================================================
# 12. GENERATE AND EXECUTE SQL
# ==================================================

if question:

    try:

        # Generate SQL
        with st.spinner("Gemini is generating SQL..."):

            sql_query = generate_sql(question)

        st.subheader("Generated SQL")

        st.code(
            sql_query,
            language="sql"
        )

        # Validate SQL
        safe, validation_message = is_safe(sql_query)

        if not safe:

            st.error(
                f"Query rejected: {validation_message}"
            )

            st.stop()

        # Execute SQL
        with st.spinner("Executing query in Databricks..."):

            result_df = run_query(sql_query)

        # Display results
        st.success(
            f"Query executed successfully. "
            f"{len(result_df)} rows returned."
        )

        if result_df.empty:

            st.info("No records found for your question.")

        else:

            st.subheader("Query Results")

            st.dataframe(
                result_df,
                use_container_width=True,
                hide_index=True
            )

            # Display chart for two-column results
            numeric_columns = result_df.select_dtypes(
                include="number"
            ).columns.tolist()

            if (
                len(result_df.columns) == 2
                and len(numeric_columns) == 1
            ):

                st.subheader("Visualization")

                st.bar_chart(
                    result_df,
                    x=result_df.columns[0],
                    y=numeric_columns[0]
                )

    except Exception as e:

        st.error(f"Error: {str(e)}")
