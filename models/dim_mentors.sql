CREATE OR REPLACE VIEW dim_mentors AS
SELECT
  CAST(mentor_id AS VARCHAR) AS mentor_id,
  CAST(tier AS VARCHAR) AS tier,
  CAST(hourly_rate AS DOUBLE) AS hourly_rate
FROM raw_mentors;
