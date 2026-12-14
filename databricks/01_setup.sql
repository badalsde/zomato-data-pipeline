-- =====================================================================
-- Phase 1 · Step 1 — Unity Catalog, schemas, and dbt permissions
-- Setup guide: complete every numbered step below before running dbt.
-- =====================================================================

-- STEP 1 — Sign in as an administrator.
--   Run this script from Databricks SQL as a metastore admin and
--   workspace admin. This is required to create the catalog and grant
--   privileges.

-- STEP 2 — Prepare a SQL warehouse.
--   Option A: use the existing warehouse named Serverless Starter Warehouse.
--   Option B: create a new warehouse named ZOMATO_WH.
--   Record the warehouse name used for dbt/Airflow later. Confirm that the
--   warehouse is running and that the account/user has permission to use it.

-- STEP 3 — Prepare the dbt identity.
--   3a. In the Databricks UI or through the admin API, create the account
--       group named dbt_role. [COMPLETED]
--   3b. Add your own user to dbt_role. [COMPLETED]
--   3c. If dbt runs under a service principal, either add that principal to
--       dbt_role or grant it equivalent permissions separately. Also confirm
--       that Airflow can access the same warehouse.

-- STEP 4 — Run this script exactly once.
--   It creates the ZOMATO catalog, six schemas, and dbt_role permissions.

-- Unity Catalog replaces Snowflake databases with catalogs.
CREATE CATALOG IF NOT EXISTS ZOMATO;
USE CATALOG ZOMATO;

-- Medallion schemas.
CREATE SCHEMA IF NOT EXISTS ZOMATO.BRONZE;    -- Iceberg tables Spark wrote (dbt sources)
CREATE SCHEMA IF NOT EXISTS ZOMATO.RAW;       -- raw files / COPY fallback path
CREATE SCHEMA IF NOT EXISTS ZOMATO.STAGING;   -- cleaned / conformed (dbt)
CREATE SCHEMA IF NOT EXISTS ZOMATO.MARTS;     -- Gold, Iceberg (dbt)
CREATE SCHEMA IF NOT EXISTS ZOMATO.SNAPSHOTS; -- SCD2 history (dbt)
CREATE SCHEMA IF NOT EXISTS ZOMATO.AI;        -- LLM-enriched tables (OpenAI jobs)

-- The account group used by dbt/Airflow must exist before these grants run.
GRANT USE CATALOG ON CATALOG ZOMATO TO `dbt_role`;
GRANT ALL PRIVILEGES ON CATALOG ZOMATO TO `dbt_role`;
-- Catalog privileges are inherited by all current and future schemas,
-- tables, and views; Databricks SQL has no per-object-type ALL/FUTURE grants.

-- STEP 5 — Verify access.
--   Confirm that dbt_role members can select from objects in ZOMATO schemas.
--   Because ALL PRIVILEGES ON CATALOG was granted, permissions flow down to
--   current and future schemas, tables, and views.

-- STEP 6 — Configure dbt/Airflow.
--   Use the warehouse chosen in STEP 2 (Serverless Starter Warehouse or
--   ZOMATO) in the dbt Databricks profile. Set catalog to ZOMATO and use
--   BRONZE for dbt sources, STAGING for intermediate models, MARTS for
--   final models, and SNAPSHOTS for snapshot history.

-- STEP 7 — Run dbt and resolve any remaining access errors.
--   Test dbt debug, then dbt build. If dbt reports warehouse access errors,
--   review the service principal's workspace access and warehouse permissions.

SELECT 'setup complete' AS status;