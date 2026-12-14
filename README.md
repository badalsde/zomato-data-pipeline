# zomato-data-pipeline
# Reusable Airflow + Docker + dbt + Databricks Setup Guide

**Reference implementation:** Zomato Data Pipeline  
**Airflow version:** 3.4.0  
**dbt Core:** 1.12.7  
**dbt Databricks adapter:** 1.13.1  
**Databricks provider:** 7.26.0  
**Execution environment:** Docker Compose  
**Purpose:** Reuse this setup for future data engineering projects.

---

# 1. Understand the architecture

Before starting, understand how the components communicate.

```text
Developer Machine
│
├── Project Repository
│   ├── airflow/
│   │   ├── Dockerfile
│   │   ├── docker-compose.yaml
│   │   ├── .env
│   │   ├── config/
│   │   │   └── dbt/
│   │   │       └── profiles.yml
│   │   └── dags/
│   │       ├── project_pipeline.py
│   │       └── sql/
│   │           └── load_raw.sql
│   │
│   └── dbt_project/
│       ├── dbt_project.yml
│       ├── models/
│       ├── macros/
│       └── tests/
│
└── Docker Compose
    │
    ├── Airflow Scheduler
    ├── Airflow API Server
    ├── Airflow Worker
    └── Other Airflow services
         │
         ├── Databricks SQL Warehouse
         │      └── Raw tables
         │
         └── dbt virtual environment
                └── dbt build
                     └── Staging / Core models
```

### Responsibility of each component

| Component | Responsibility |
|---|---|
| Docker | Provides a consistent execution environment |
| Airflow | Orchestrates and schedules pipeline tasks |
| Scheduler | Determines when DAGs should run |
| Worker | Executes tasks |
| Databricks | Stores and processes data |
| Databricks SQL Warehouse | Executes SQL statements |
| dbt | Performs data transformations |
| Airflow Databricks provider | Connects Airflow to Databricks |
| BashOperator | Executes dbt CLI commands |

**Important design decision:** We do not install dbt directly into Airflow's main Python environment. We create a separate virtual environment inside the Docker image.

This helps prevent Python dependency conflicts between Airflow and dbt.

---

# 2. Create the project directory

For a new project, start with a structure similar to this:

```bash
mkdir my-data-pipeline
cd my-data-pipeline

mkdir -p airflow/dags/sql
mkdir -p airflow/config/dbt
mkdir -p dbt_project
```

Recommended structure:

```text
my-data-pipeline/
│
├── airflow/
│   ├── Dockerfile
│   ├── docker-compose.yaml
│   ├── .env
│   │
│   ├── config/
│   │   └── dbt/
│   │       └── profiles.yml
│   │
│   └── dags/
│       ├── project_pipeline.py
│       │
│       └── sql/
│           └── load_raw.sql
│
├── dbt_project/
│   ├── dbt_project.yml
│   ├── models/
│   │   ├── staging/
│   │   └── core/
│   ├── macros/
│   └── tests/
│
├── src/
├── pyproject.toml
├── uv.lock
└── README.md
```

The `dbt_project/` folder can be an existing dbt project. You do not need to recreate it if the project already exists.

---

# 3. Set up the local Python environment

This environment is for local development, testing, and working with the project.

From the project root:

```bash
uv init
uv venv
source .venv/bin/activate
```

Install the dependencies required by the project.

For example:

```bash
uv add dbt-core dbt-databricks
```

If your project also uses Google Gemini:

```bash
uv add google-genai
```

Check the installed dependencies:

```bash
uv pip list
```

**Note:** This local virtual environment is separate from the dbt environment that will run inside the Airflow Docker containers.

---

# 4. Configure Airflow using Docker Compose

Use the official Apache Airflow Docker Compose configuration as the starting point.

Reference:

https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html

For this implementation, we use Airflow 3.4.0.

The Docker Compose configuration should provide the required Airflow services, including:

- API server
- Scheduler
- Worker
- DAG processor, where configured by the selected Airflow Compose setup
- Triggerer
- Metadata database
- Supporting initialization service

Do not build a completely new Compose configuration unnecessarily. Start with the official version and customize it for your project.

## 4.1 Add a custom Docker image

Inside `airflow/`, create:

`Dockerfile`

```dockerfile
FROM apache/airflow:3.4.0

USER airflow

# Install the Databricks Airflow provider
RUN pip install --no-cache-dir \
    apache-airflow-providers-databricks==7.26.0

# Create an isolated Python environment for dbt
RUN python -m venv /opt/airflow/dbt_venv

# Install dbt Databricks adapter in the isolated environment
RUN /opt/airflow/dbt_venv/bin/pip install --no-cache-dir \
    dbt-databricks==1.13.1
```

This image provides:

1. Airflow 3.4.0.
2. Databricks provider 7.26.0.
3. A separate dbt virtual environment.
4. dbt-databricks 1.13.1 and its compatible dependencies.

**Production note:** Pin all dependencies and build against the matching Airflow constraints file. When changing Airflow versions, verify provider compatibility and rebuild the image. Do not casually upgrade Airflow's dependencies inside an existing running container.

## 4.2 Configure Docker Compose

In `airflow/docker-compose.yaml`, customize the common Airflow service configuration to build your Dockerfile.

The relevant configuration should look like this:

```yaml
x-airflow-common:
  &airflow-common

  build:
    context: .
    dockerfile: Dockerfile

  image: ${AIRFLOW_IMAGE_NAME:-my-airflow:3.4.0}

  env_file:
    - .env

  volumes:
    - ./dags:/opt/airflow/dags
    - ../dbt_project:/opt/airflow/dbt
    - ./config/dbt:/opt/airflow/.dbt
```

Apply the common configuration to the scheduler and worker, and any other Airflow services that need the custom image.

Keep the remaining official Compose configuration, including database, health checks, dependencies, and Airflow service settings.

### Understand the volume mappings

| Local path | Container path | Purpose |
|---|---|---|
| `airflow/dags` | `/opt/airflow/dags` | Airflow DAG files |
| `dbt_project` | `/opt/airflow/dbt` | dbt project |
| `airflow/config/dbt` | `/opt/airflow/.dbt` | dbt profiles |

The paths on the left are local machine paths. The paths on the right are paths inside Docker.

This distinction is important when writing DAGs.

---

# 5. Build and start Airflow

From the `airflow/` directory:

```bash
docker compose build
```

Initialize Airflow using the initialization service in your Compose configuration:

```bash
docker compose up airflow-init
```

Then start the services:

```bash
docker compose up -d
```

Check the running containers:

```bash
docker compose ps
```

Check logs if a service is not healthy:

```bash
docker compose logs airflow-scheduler
```

Check the Airflow version:

```bash
docker compose exec airflow-scheduler airflow version
```

Expected:

```text
3.4.0
```

Open the Airflow UI at the address configured in your Compose file. The standard development setup commonly uses:

```text
http://localhost:8080
```

Use the credentials configured by your Airflow initialization setup.

---

# 6. Verify the Databricks provider inside Airflow

The Databricks provider must be installed in the custom Airflow image.

Run:

```bash
docker compose exec airflow-worker \
  python -m pip show apache-airflow-providers-databricks
```

Verify the SQL operator import:

```bash
docker compose exec airflow-worker python -c \
"from airflow.providers.databricks.operators.databricks_sql import DatabricksSqlOperator; print('Databricks SQL operator imported successfully')"
```

Expected:

```text
Databricks SQL operator imported successfully
```

If the import fails, check the Dockerfile and rebuild the image.

```bash
docker compose build --no-cache
docker compose up -d
```

---

# 7. Configure Databricks credentials

We use a Databricks SQL Warehouse for SQL execution and dbt transformations.

You need three values:

1. Databricks workspace hostname.
2. SQL Warehouse HTTP Path.
3. Personal Access Token (PAT).

Get these values from your Databricks workspace.

For example:

```text
Workspace hostname:
dbc-example.cloud.databricks.com

HTTP Path:
/sql/1.0/warehouses/examplewarehouseid
```

Create a PAT through your workspace's supported authentication settings.

Never commit a PAT to GitHub or expose it in logs.

## 7.1 Configure the `.env` file

Create or update:

`airflow/.env`

```env
DATABRICKS_HOST=dbc-example.cloud.databricks.com

DATABRICKS_HTTP_PATH=/sql/1.0/warehouses/examplewarehouseid

DATABRICKS_TOKEN=your_databricks_token
```

Important:

- Do not include `https://` in `DATABRICKS_HOST`.
- Do not add quotes unless required by your environment parser.
- Do not commit `.env` to Git.
- Do not print the token while debugging.

Add `.env` to `.gitignore`:

```gitignore
.env
```

## 7.2 Test Databricks authentication

Run this from the Airflow directory:

```bash
docker compose exec -T airflow-worker python - <<'PY'
import os
import requests

host = os.environ["DATABRICKS_HOST"].rstrip("/")
token = os.environ["DATABRICKS_TOKEN"]

response = requests.get(
    f"https://{host}/api/2.0/clusters/list",
    headers={"Authorization": f"Bearer {token}"},
    timeout=20,
)

print("HTTP status:", response.status_code)
print("Authentication successful:", response.status_code == 200)
PY
```

Expected:

```text
HTTP status: 200
Authentication successful: True
```

The response body may be empty or contain no clusters. That does not necessarily indicate an authentication problem.

This tests workspace API authentication, not SQL Warehouse connectivity.

---

# 8. Create an Airflow Databricks connection

Airflow needs a connection object to communicate with Databricks.

Open the Airflow UI.

Navigate to:

**Admin → Connections → Add Connection**

Configure the connection:

| Field | Value |
|---|---|
| Connection ID | `databricks_default` |
| Connection Type | `Databricks` |
| Host | `dbc-example.cloud.databricks.com` |
| Password | Your Databricks PAT |
| Extra | `{"http_path": "/sql/1.0/warehouses/examplewarehouseid"}` |

Save the connection.

The connection ID is important because the DAG references it:

```python
databricks_conn_id="databricks_default"
```

### Important distinction

We use two authentication configurations:

- Airflow Databricks connection: Used by `DatabricksSqlOperator`.
- Environment variables: Used by dbt through `profiles.yml`.

Both must contain valid credentials.

Do not print the connection details or expose the password in terminal output.

---

# 9. Configure dbt inside Airflow

We have already installed dbt in:

```text
/opt/airflow/dbt_venv
```

The dbt executable is:

```text
/opt/airflow/dbt_venv/bin/dbt
```

The dbt project is mounted at:

```text
/opt/airflow/dbt
```

The dbt profile directory is mounted at:

```text
/opt/airflow/.dbt
```

## 9.1 Create profiles.yml

Create:

`airflow/config/dbt/profiles.yml`

```yaml
my_dbt_project:
  target: dev

  outputs:
    dev:
      type: databricks

      host: "{{ env_var('DATABRICKS_HOST') }}"

      http_path: "{{ env_var('DATABRICKS_HTTP_PATH') }}"

      token: "{{ env_var('DATABRICKS_TOKEN') }}"

      catalog: my_catalog

      schema: staging

      threads: 8
```

Replace:

- `my_dbt_project` with the profile name used in `dbt_project.yml`.
- `my_catalog` with your Databricks catalog.
- `staging` with the appropriate schema.

The profile name and `profile:` field in `dbt_project.yml` must match.

## 9.2 Configure dbt_project.yml

Inside the dbt project, check:

`dbt_project.yml`

Example:

```yaml
name: my_dbt_project

version: '1.0.0'

config-version: 2

profile: my_dbt_project

model-paths:
  - models

target-path: target

clean-targets:
  - target
  - dbt_packages

models:
  my_dbt_project:
    staging:
      +materialized: view

    core:
      +materialized: table
```

Adjust the model configuration according to your project.

## 9.3 Test dbt inside the worker

Check dbt version:

```bash
docker compose exec airflow-worker \
  /opt/airflow/dbt_venv/bin/dbt --version
```

Check project discovery and configuration:

```bash
docker compose exec airflow-worker \
  /opt/airflow/dbt_venv/bin/dbt debug \
  --project-dir /opt/airflow/dbt \
  --profiles-dir /opt/airflow/.dbt
```

Expected:

```text
Connection test: [OK connection ok]

All checks passed!
```

This confirms that:

- dbt is installed.
- The project is discoverable.
- The profile is discoverable.
- The Databricks connection works.

Do not proceed to DAG execution until dbt debug succeeds.

---

# 10. Create the raw ingestion SQL file

Instead of putting large SQL statements directly into the DAG, keep them in separate SQL files.

Create:

`airflow/dags/sql/load_raw.sql`

Example:

```sql
COPY INTO my_catalog.raw.restaurants
FROM 's3://my-input-bucket/raw/restaurants/'
FILEFORMAT = CSV
FORMAT_OPTIONS (
    'header' = 'true',
    'inferSchema' = 'false'
);

COPY INTO my_catalog.raw.users
FROM 's3://my-input-bucket/raw/users/'
FILEFORMAT = CSV
FORMAT_OPTIONS (
    'header' = 'true',
    'inferSchema' = 'false'
);
```

Replace the sample S3 paths and table names with the actual project values.

You can add additional `COPY INTO` statements for other datasets.

For example:

```sql
COPY INTO my_catalog.raw.orders
FROM 's3://my-input-bucket/raw/orders/'
FILEFORMAT = CSV
FORMAT_OPTIONS (
    'header' = 'true',
    'inferSchema' = 'false'
);
```

### Important considerations

1. Create the target catalog, schema, and tables before ingestion.
2. Ensure target table columns and data types match the incoming data.
3. Use the appropriate CSV options for your files.
4. For dirty input data, consider `TRY_CAST` in a transformation query.
5. `COPY INTO` tracks previously loaded files. Re-running it does not automatically truncate and reload the target table.
6. If you need a full refresh, implement an explicit and safe refresh strategy.
7. Validate row counts after ingestion.

For more complex ingestion, Databricks SQL supports transformed source queries in `COPY INTO` where appropriate. Validate the syntax against the target Databricks runtime and file format.

---

# 11. Create the Airflow DAG

Create:

`airflow/dags/project_pipeline.py`

Use the following example:

```python
import pendulum

from pathlib import Path

from airflow.sdk import dag

from airflow.providers.standard.operators.bash import BashOperator

from airflow.providers.databricks.operators.databricks_sql import (
    DatabricksSqlOperator,
)


# dbt configuration
DBT = "/opt/airflow/dbt_venv/bin/dbt"

DBT_PROJECT = "/opt/airflow/dbt"

DBT_PROFILES = "/opt/airflow/.dbt"


# External SQL file
SQL_FILE = Path(__file__).parent / "sql" / "load_raw.sql"

COPY_RAW = SQL_FILE.read_text()


@dag(
    dag_id="my_project_pipeline",

    description="Raw ingestion and dbt transformations",

    schedule="@daily",

    start_date=pendulum.datetime(
        2026, 1, 1, tz="Asia/Kolkata"
    ),

    catchup=False,

    tags=["project", "databricks", "dbt"],
)

def my_project_pipeline():

    # Task 1: Load raw data into Databricks
    reload_raw = DatabricksSqlOperator(
        task_id="reload_raw",

        databricks_conn_id="databricks_default",

        sql=COPY_RAW,

        split_statements=True,

        autocommit=True,
    )


    # Task 2: Run dbt transformations
    dbt_build_core = BashOperator(
        task_id="dbt_build_core",

        bash_command=(
            f"{DBT} build "
            f"--exclude tag:ai "
            f"--project-dir {DBT_PROJECT} "
            f"--profiles-dir {DBT_PROFILES}"
        ),
    )


    # Define task dependency
    reload_raw >> dbt_build_core


my_project_pipeline()
```

### Understand the DAG

The DAG contains two tasks.

**Task 1: reload_raw**

- Uses `DatabricksSqlOperator`.
- Connects through `databricks_default`.
- Reads the SQL statements from `load_raw.sql`.
- Executes the ingestion statements in Databricks.

**Task 2: dbt_build_core**

- Uses `BashOperator`.
- Executes the dbt CLI.
- Uses the isolated dbt virtual environment.
- Builds dbt models while excluding models tagged `ai`.

The dependency:

```python
reload_raw >> dbt_build_core
```

means that dbt starts only after raw ingestion succeeds.

### Important: Change the dbt selection

The example uses:

```bash
--exclude tag:ai
```

This is project-specific.

If your project does not use AI-tagged models, remove the exclusion:

```python
bash_command=(
    f"{DBT} build "
    f"--project-dir {DBT_PROJECT} "
    f"--profiles-dir {DBT_PROFILES}"
)
```

If you want to build only a particular dbt model selection, use the appropriate dbt selector.

---

# 12. Validate the DAG before execution

Always validate the DAG before triggering it.

From the `airflow/` directory:

## 12.1 Check for import errors

```bash
docker compose exec airflow-scheduler \
  airflow dags list-import-errors
```

Expected:

```text
No data found
```

This means Airflow has not found any DAG import errors.

## 12.2 Check whether Airflow recognizes the DAG

```bash
docker compose exec airflow-scheduler \
  airflow dags list
```

Find:

```text
my_project_pipeline
```

## 12.3 List DAG tasks

```bash
docker compose exec airflow-scheduler \
  airflow tasks list my_project_pipeline
```

Expected:

```text
dbt_build_core
reload_raw
```

If all these checks pass, Airflow has successfully discovered your DAG and its tasks.

---

# 13. Trigger the DAG manually

To execute the pipeline immediately:

```bash
docker compose exec airflow-scheduler \
  airflow dags trigger my_project_pipeline
```

Airflow creates a DAG run.

You can monitor the execution in the Airflow UI.

Navigate to:

**DAGs → my_project_pipeline → Grid**

You should see:

```text
reload_raw
    |
    v
dbt_build_core
```

Expected task states:

| Task | Expected state |
|---|---|
| reload_raw | success |
| dbt_build_core | success |

If a task fails, open that task's log in the Airflow UI.

Do not assume that a successful DAG trigger means the pipeline completed successfully. A trigger only creates the run.

---

# 14. Verify the data in Databricks

After successful execution, validate the data.

For example:

```sql
SELECT COUNT(*)
FROM my_catalog.raw.restaurants;
```

Check a sample:

```sql
SELECT *
FROM my_catalog.raw.restaurants
LIMIT 10;
```

Verify the transformed dbt models:

```sql
SELECT COUNT(*)
FROM my_catalog.staging.some_model;
```

Also verify:

- Expected number of records.
- Null values in important columns.
- Duplicate records.
- Data types.
- Model relationships.
- dbt test results.

A successful Airflow run is not a substitute for data quality validation.

---

# 15. Common errors and troubleshooting

## Error 1: DAG import errors

Command:

```bash
docker compose exec airflow-scheduler \
  airflow dags list-import-errors
```

Possible causes:

- Incorrect Python imports.
- Missing provider packages.
- Syntax errors.
- Incorrect SQL file paths.
- Missing DAG dependencies.

Fix the error, then recheck the import errors.

## Error 2: Databricks connection not found

Example:

```text
AirflowNotFoundException:
The conn_id databricks_default isn't defined
```

Cause:

The connection was not created in Airflow, or the connection ID does not match the DAG.

Solution:

Create the connection under:

**Admin → Connections**

Use:

```text
databricks_default
```

Or update the DAG to reference the connection ID you actually created.

## Error 3: Incorrect Databricks SQL operator

A generic SQL operator may resolve to a Databricks hook that does not accept SQL Warehouse-specific parameters.

For SQL Warehouse execution, use:

```python
from airflow.providers.databricks.operators.databricks_sql import (
    DatabricksSqlOperator,
)
```

Do not substitute a generic SQL operator without checking the hook and provider compatibility.

## Error 4: Databricks authentication failure

Possible causes:

- Expired PAT.
- Revoked PAT.
- Incorrect hostname.
- Incorrect token.
- Incorrect connection configuration.

Check that:

```env
DATABRICKS_HOST=dbc-example.cloud.databricks.com
```

Do not include the protocol in this environment variable.

If a token has been exposed, revoke it and create a new one.

## Error 5: dbt profile not found

Example:

```text
Could not find profile
```

Check:

```text
/opt/airflow/.dbt/profiles.yml
```

Then run:

```bash
docker compose exec airflow-worker \
  /opt/airflow/dbt_venv/bin/dbt debug \
  --project-dir /opt/airflow/dbt \
  --profiles-dir /opt/airflow/.dbt
```

Also confirm that the `profile:` in `dbt_project.yml` matches the top-level key in `profiles.yml`.

## Error 6: dbt executable not found

Check:

```text
/opt/airflow/dbt_venv/bin/dbt
```

Use the full executable path in the DAG.

## Error 7: SQL file not found

The expected structure is:

```text
airflow/
└── dags/
    ├── project_pipeline.py
    └── sql/
        └── load_raw.sql
```

The DAG uses:

```python
SQL_FILE = Path(__file__).parent / "sql" / "load_raw.sql"
```

If you move the SQL file, update this path.

## Error 8: dbt transformation fails

Run dbt manually inside the worker:

```bash
docker compose exec airflow-worker \
  /opt/airflow/dbt_venv/bin/dbt build \
  --project-dir /opt/airflow/dbt \
  --profiles-dir /opt/airflow/.dbt
```

Check:

- Model SQL.
- Source definitions.
- Catalog and schema.
- Databricks permissions.
- Dependencies between models.
- dbt tests.
- Warehouse availability.

## Error 9: Docker changes are not reflected

If you modify the Dockerfile or installed Python dependencies:

```bash
docker compose build --no-cache
docker compose up -d
```

If you only modify a mounted DAG or SQL file, rebuilding the image is generally unnecessary.

---

# 16. Useful Docker and Airflow commands

Run these commands from the `airflow/` directory.

| Purpose | Command |
|---|---|
| Build image | `docker compose build` |
| Start services | `docker compose up -d` |
| Stop services | `docker compose down` |
| View containers | `docker compose ps` |
| Scheduler logs | `docker compose logs airflow-scheduler` |
| Worker logs | `docker compose logs airflow-worker` |
| Airflow version | `docker compose exec airflow-scheduler airflow version` |
| List DAGs | `docker compose exec airflow-scheduler airflow dags list` |
| Import errors | `docker compose exec airflow-scheduler airflow dags list-import-errors` |
| List DAG tasks | `docker compose exec airflow-scheduler airflow tasks list my_project_pipeline` |
| Trigger DAG | `docker compose exec airflow-scheduler airflow dags trigger my_project_pipeline` |
| Open worker shell | `docker compose exec airflow-worker bash` |
| Check dbt version | `docker compose exec airflow-worker /opt/airflow/dbt_venv/bin/dbt --version` |
| Check dbt connection | `docker compose exec airflow-worker /opt/airflow/dbt_venv/bin/dbt debug --project-dir /opt/airflow/dbt --profiles-dir /opt/airflow/.dbt` |

---

# 17. Git and security practices

Before sharing the project with another developer, check the following.

## Files that should be committed

```text
Dockerfile
docker-compose.yaml
dags/
config/dbt/profiles.yml
dbt_project/
pyproject.toml
uv.lock
README.md
```

## Files that should not be committed

```text
.env
.venv/
__pycache__/
dbt_project/target/
dbt_project/logs/
```

Add the relevant entries to `.gitignore`.

Example:

```gitignore
# Secrets
.env
*.pem
*.key

# Python
.venv/
__pycache__/
*.pyc

# dbt
target/
dbt_packages/
logs/

# IDE
.vscode/
.idea/
```

Keep secrets outside Git. For production, use an appropriate secrets backend or managed Airflow connection rather than relying on a developer's local `.env` file.

---

# 18. New developer onboarding checklist

When another developer joins the project, they should follow this sequence.

- [ ] Clone the Git repository.
- [ ] Install Docker and Docker Compose.
- [ ] Install Python and uv if local Python development is required.
- [ ] Create the local virtual environment.
- [ ] Configure the project `.env` file.
- [ ] Obtain their own authorized Databricks credentials.
- [ ] Check the Databricks workspace hostname.
- [ ] Check the SQL Warehouse HTTP Path.
- [ ] Configure the Airflow Databricks connection.
- [ ] Check `profiles.yml`.
- [ ] Build the custom Airflow Docker image.
- [ ] Initialize Airflow.
- [ ] Start Docker Compose.
- [ ] Verify Airflow services are running.
- [ ] Verify the Databricks provider import.
- [ ] Run `dbt debug`.
- [ ] Check DAG import errors.
- [ ] Check that Airflow recognizes the DAG.
- [ ] Trigger a test DAG run.
- [ ] Verify task success.
- [ ] Verify data in Databricks.

---

# 19. Reusing this setup for a different project

The infrastructure does not need to be recreated for every project.

The following items are generally reusable:

| Item | Reuse? |
|---|---|
| Docker setup | Yes |
| Airflow services | Yes |
| Custom Dockerfile | Yes, with dependency updates as required |
| dbt virtual environment approach | Yes |
| Databricks provider | Yes, if compatible |
| Databricks connection approach | Yes, with new credentials |
| dbt profiles structure | Yes, with new project settings |
| DAG structure | Yes, after updating tasks and dependencies |
| SQL ingestion scripts | No, project-specific |
| dbt models | No, project-specific |
| Catalog and schema | Project-specific |

For another project, developers generally need to change:

1. Project directory and image naming.
2. dbt project folder and profile name.
3. Databricks catalog and schema.
4. Databricks credentials and SQL Warehouse configuration.
5. Raw ingestion SQL.
6. DAG ID and task names.
7. dbt model selection.
8. Schedule and timezone.

The core architecture can remain the same.

---

# 20. Final execution sequence

This is the short version developers can use after completing the initial configuration.

```bash
# 1. Navigate to the Airflow directory
cd my-data-pipeline/airflow

# 2. Build the custom Airflow image
docker compose build

# 3. Initialize Airflow
docker compose up airflow-init

# 4. Start Airflow
docker compose up -d

# 5. Check running containers
docker compose ps

# 6. Check Airflow version
docker compose exec airflow-scheduler airflow version

# 7. Check DAG import errors
docker compose exec airflow-scheduler \
  airflow dags list-import-errors

# 8. List available DAGs
docker compose exec airflow-scheduler \
  airflow dags list

# 9. List tasks in the DAG
docker compose exec airflow-scheduler \
  airflow tasks list my_project_pipeline

# 10. Verify dbt connection
docker compose exec airflow-worker \
  /opt/airflow/dbt_venv/bin/dbt debug \
  --project-dir /opt/airflow/dbt \
  --profiles-dir /opt/airflow/.dbt

# 11. Trigger the pipeline
docker compose exec airflow-scheduler \
  airflow dags trigger my_project_pipeline

# 12. Check execution in the Airflow UI
```

---

# Conclusion

This implementation establishes a reusable orchestration pattern:

**Docker → Airflow → Databricks SQL ingestion → dbt transformations → Databricks tables.**

For the Zomato project, the two implemented pipeline tasks are:

1. `reload_raw`: Ingest raw data into Databricks.
2. `dbt_build_core`: Execute core dbt transformations.

The architecture keeps orchestration, SQL ingestion, and transformation logic separate. This makes the project easier to maintain, debug, extend, and reproduce across development environments.

**Recommendation:** Keep this document in the repository as `README_AIRFLOW_SETUP.md`. Update the dependency versions, project-specific paths, connection requirements, and troubleshooting notes whenever the infrastructure changes. That way, it becomes the team's maintained onboarding and operational reference rather than a one-time setup document.
