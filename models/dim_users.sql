-- Deduplicate: export can contain repeated user_id rows; keep latest signup_date.
CREATE OR REPLACE VIEW dim_users AS
SELECT
  CAST(user_id AS BIGINT) AS user_id,
  CAST(company_id AS BIGINT) AS company_id,
  CAST(signup_date AS DATE) AS signup_date,
  CAST(status AS VARCHAR) AS status
FROM raw_users
QUALIFY ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY signup_date DESC) = 1;
