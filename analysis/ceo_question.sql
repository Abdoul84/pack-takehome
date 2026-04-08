-- Rebooking rate: share of users whose *second* session starts within 30 days of the *first*.
-- Cohort = mentor tier (Gold vs Silver/Bronze) on the user's first session.
WITH sess AS (
  SELECT
    f.user_id,
    f.mentor_id,
    f.session_started,
    f.session_ended,
    ROW_NUMBER() OVER (
      PARTITION BY f.user_id
      ORDER BY f.session_started, f.session_id
    ) AS rn
  FROM fct_sessions f
  INNER JOIN dim_users u ON u.user_id = f.user_id
),
first_sess AS (
  SELECT user_id, mentor_id, session_started AS first_start
  FROM sess
  WHERE rn = 1
),
cohort AS (
  SELECT
    f.user_id,
    CASE WHEN m.tier = 'Gold' THEN 'Gold' ELSE 'Silver / Bronze' END AS cohort,
    f.first_start,
    s2.session_started AS second_start
  FROM first_sess f
  INNER JOIN dim_mentors m ON f.mentor_id = m.mentor_id
  LEFT JOIN sess s2 ON s2.user_id = f.user_id AND s2.rn = 2
)
SELECT
  cohort,
  COUNT(*) AS users_with_first_session,
  SUM(
    CASE
      WHEN second_start IS NOT NULL
        AND second_start > first_start
        AND second_start <= first_start + INTERVAL '30 days'
      THEN 1
      ELSE 0
    END
  ) AS users_rebooked_within_30d,
  ROUND(
    100.0 * SUM(
      CASE
        WHEN second_start IS NOT NULL
          AND second_start > first_start
          AND second_start <= first_start + INTERVAL '30 days'
        THEN 1
        ELSE 0
      END
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS rebooking_rate_pct
FROM cohort
GROUP BY cohort
ORDER BY cohort;
