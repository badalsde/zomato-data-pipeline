-- ============================================================================
-- AWS S3 <-> Databricks setup (Unity Catalog)
-- ============================================================================
-- This file creates and verifies an EXTERNAL LOCATION. A STORAGE CREDENTIAL
-- must be created in Catalog Explorer, through the Unity Catalog API, or with
-- IaC; SQL cannot create a storage credential.
--
-- Prerequisites
--   * An existing S3 bucket: badal-zomato-input-data (in the AWS account
--     and region containing role arn:aws:iam::471112559572:role/databricks-s3-role).
--   * A Unity Catalog-enabled workspace whose metastore can access S3.
--   * You are a metastore admin or have permission to create credentials and
--     external locations.
--   * `dbt_role` already exists as a Unity Catalog user, group, or service
--     principal; SQL below does not create it.
--
-- STEP 1 -- Secure and prepare the S3 bucket
--   * Use s3://badal-zomato-input-data/ as the governed root path.
--   * Enable Block Public Access. Do not add a bucket policy that allows
--     public read/write access.
--   * Prefer server-side encryption. If AWS KMS is used, the IAM role below
--     must also be allowed kms:Decrypt and kms:GenerateDataKey through that
--     key policy, in addition to the S3 permissions.
--   * If access is restricted to a VPC endpoint, verify that the Databricks
--     workspace/network path can reach that endpoint; otherwise omit endpoint
--     restrictions during initial validation.
--
-- STEP 2 -- Create the AWS IAM role and permissions
--   Create role databricks-s3-role, then attach a least-privilege policy
--   scoped to this bucket. READ/WRITE FILES needs both bucket metadata and
--   object permissions. Replace this example with your actual role ARN when
--   creating the credential if the role is created in a different account.
--
--   {
--     "Version": "2012-10-17",
--     "Statement": [
--       {
--         "Effect": "Allow",
--         "Action": [
--           "s3:GetBucketLocation",
--           "s3:ListBucket",
--           "s3:ListBucketVersions",
--           "s3:ListBucketMultipartUploads",
--           "s3:GetBucketVersioning"
--         ],
--         "Resource": "arn:aws:s3:::badal-zomato-input-data"
--       },
--       {
--         "Effect": "Allow",
--         "Action": [
--           "s3:GetObject",
--           "s3:GetObjectVersion",
--           "s3:PutObject",
--           "s3:DeleteObject",
--           "s3:DeleteObjectVersion",
--           "s3:ListMultipartUploadParts",
--           "s3:AbortMultipartUpload"
--         ],
--         "Resource": "arn:aws:s3:::badal-zomato-input-data/*"
--       }
--     ]
--   }
--
-- STEP 3 -- Establish the role trust relationship
--   In Catalog Explorer > External Data > Storage Credentials > Create,
--   choose AWS IAM Role. Databricks displays the AWS trust configuration or a
--   generated trust policy for this credential (including any required
--   Databricks identity and external ID). Copy that generated configuration
--   into the role's trust policy. Do not invent the trust account or open the
--   role to every AWS account. The role ARN is
--   arn:aws:iam::<account-id>:role/databricks-s3-role
--
-- STEP 4 -- Create the Unity Catalog storage credential
--   Catalog > External Data > Storage Credentials > Create credential
--   Name: badal_zomato_s3_credential
--   Type: AWS IAM Role
--   Role ARN: arn:aws:iam::471112559572:role/databricks-s3-role
--   Follow the generated trust setup, then validate the credential against
--   s3://badal-zomato-input-data/ if the UI offers validation.
--
--   API alternative: POST /api/2.1/unity-catalog/storage-credentials
--   The credential is deliberately not created by this SQL file.
--
-- STEP 5 -- Create and grant the external location
--   Run the statements below. The URL must end with a slash and should use
--   lowercase normalized S3 paths. Only the storage credential owner/
--   metastore admin should manage this credential; avoid broad grants on it.
--
-- STEP 6 -- Grant only required file privileges
--   * READ FILES permits reading files through the external location.
--   * WRITE FILES permits direct writes; grant it only if dbt_role needs to
--     create output files in this exact S3 prefix.
--   * External locations do not use the table/catalog USAGE privilege.
--     Separately, table-level consumers still need catalog/schema privileges
--     and table privileges to query Delta tables; file grants alone do not
--     replace USE CATALOG, USE SCHEMA, SELECT, INSERT, and so on.
--
-- STEP 7 -- Verify the setup
--   SHOW GRANTS and DESCRIBE below confirm object configuration. For an
--   end-to-end test, read one file through read_files using the S3 URL, then
--   test a write only if that workflow requires WRITE FILES. If validation
--   fails, check credential validation, IAM role trust, role permissions,
--   KMS permissions, and bucket/network policy.
-- ============================================================================

CREATE EXTERNAL LOCATION IF NOT EXISTS badal_zomato_s3_location
URL 's3://badal-zomato-input-data/'
WITH (STORAGE CREDENTIAL badal_zomato_s3_credential)
COMMENT 'External location for Badal Zomato S3 input data';

-- External locations support READ FILES and WRITE FILES, not USAGE.
GRANT READ FILES
ON EXTERNAL LOCATION badal_zomato_s3_location
TO `dbt_role`;

-- Grant WRITE FILES only if dbt_role must write directly into this S3 path.
GRANT WRITE FILES
ON EXTERNAL LOCATION badal_zomato_s3_location
TO `dbt_role`;

-- Verify the effective Unity Catalog grants.
SHOW GRANTS ON EXTERNAL LOCATION badal_zomato_s3_location;
SHOW EXTERNAL LOCATIONS;
DESCRIBE EXTERNAL LOCATION badal_zomato_s3_location;

LIST 's3://badal-zomato-input-data/raw/';