import pendulum
from pathlib import Path
from airflow.sdk import dag
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.databricks.operators.databricks_sql import (
    DatabricksSqlOperator,
)

DBT = "/opt/airflow/dbt_venv/bin/dbt"
DBT_PROJECT = "/opt/airflow/dbt"
DBT_PROFILES = "/opt/airflow/.dbt"

SQL_FILE = Path(__file__).parent / "sql" / "load_raw.sql"
COPY_RAW = SQL_FILE.read_text()


@dag(
    dag_id="zomato_batch",
    description="Zomato raw ingestion and dbt core transformation",
    schedule="@daily",
    start_date=pendulum.datetime(2026, 12, 13, tz="Asia/Kolkata"),
    catchup=False,
    tags=["zomato", "dbt", "databricks"],
)
def zomato_pipeline():

    reload_raw = DatabricksSqlOperator(
        task_id="reload_raw",
        databricks_conn_id="databricks_default",
        sql=COPY_RAW,
        split_statements=True,
        autocommit=True,
    )

    dbt_build_core = BashOperator(
        task_id="dbt_build_core",
        bash_command=(
            f"{DBT} build "
            f"--exclude tag:ai "
            f"--project-dir {DBT_PROJECT} "
            f"--profiles-dir {DBT_PROFILES}"
        ),
    )
    
    enrich_reviews = BashOperator(
        task_id="enrich_reviews",
        bash_command="python /opt/airflow/ai/enrich_reviews.py",
    )

    dbt_build_ai = BashOperator(
        task_id="dbt_build_ai",
        bash_command=(
            f"{DBT} build "
            f"--select tag:ai "
            f"--project-dir {DBT_PROJECT} "
            f"--profiles-dir {DBT_PROFILES}"
        ),
    )

    # Task execution order
    reload_raw >> dbt_build_core >> enrich_reviews >> dbt_build_ai


zomato_pipeline()