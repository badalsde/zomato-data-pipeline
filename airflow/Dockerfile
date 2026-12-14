# Airflow 3.4.0 + Databricks provider + FAB auth + dbt venv + Gemini

FROM apache/airflow:3.4.0

RUN pip install --no-cache-dir \
    apache-airflow-providers-databricks \
    apache-airflow-providers-fab \
    google-genai

RUN python -m venv /opt/airflow/dbt_venv && \
    /opt/airflow/dbt_venv/bin/pip install --no-cache-dir \
    "dbt-databricks"