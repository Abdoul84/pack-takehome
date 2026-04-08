# Mentor analytics take-home

*Submitted for Pack.ai Senior Data Analytics Engineer take-home — April 2026.*

Local pipeline: CSV + JSON → **DuckDB** (`analytics.db`) → validations → CEO SQL → static **dashboard** (`dashboard/index.html`).

---

## How to run (macOS)

From the `pack-takehome` directory (the folder that contains `src/` and `data/`):

**Option A — single script (recommended)**

```bash
chmod +x run_all.sh
./run_all.sh
```

**Option B — manual (full control)**

```bash
cd pack-takehome
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
python3 src/ingest.py
python3 src/validate.py
```

Then open **`dashboard/index.html`** in a browser. The page reads **`dashboard/metrics.js`**, which **`ingest.py`** generates—if that file is missing, the dashboard shows setup instructions.

**Expected output (success)**

- Terminal: paths to `analytics.db`, `dashboard/metrics.json`, and `dashboard/metrics.js`; then `All validation checks passed.`
- Browser: rebooking rates by cohort (Gold vs Silver/Bronze) and session counts.

Use **`python3`** throughout: many Macs do not ship a `python` command.

---

## Data layout

| File | Role |
|------|------|
| `data/users_db_export.csv` | Users |
| `data/mentor_tiers.csv` | Mentor tier and rate |
| `data/booking_events.json` | Booking and session events |

---

## Modeling choices (ADR)

1. **DuckDB file** — Single-file OLAP with zero ops overhead for a take-home; SQL matches what we would push to a warehouse later.
2. **Session reconstruction** — `session_started` rows pair with the next `session_ended` for the same `(user_id, mentor_id)` in time order (FIFO). Unmatched starts get `session_ended = session_started + 30 minutes`. Orphan `session_ended` events with no prior start are dropped as noise.
3. **User dimension** — The export can contain duplicate `user_id` rows. `dim_users` keeps one row per user (`QUALIFY ROW_NUMBER() … ORDER BY signup_date DESC`) so joins are stable.
4. **JSON `user_id`** — Mixed string/int in JSON loads as `JSON` in DuckDB; joins cast to `BIGINT` to match `dim_users`.
5. **CEO cohort** — “Gold vs Silver/Bronze” uses the mentor **tier on the user’s first session** (by `session_started`). Silver and Bronze are combined to match the brief.

---

## Validations (`src/validate.py`)

1. `session_*` and `booking_confirmed` events reference a user in `dim_users`.
2. `fct_sessions.mentor_id` exists in `dim_mentors`.
3. `session_ended >= session_started` on every fact row.
4. `event_id` is unique in `raw_booking_events`.

Run after ingest: `python3 src/validate.py`

---

## Dashboard

`dashboard/index.html` is a **deliberate, static** view: it reads generated `metrics.js`, surfaces cohort rates and pipeline counts, and stays easy to review in a take-home—no runtime server, no extra build step. That foundation is the right place to anchor accuracy and clarity before layering on presentation.

### Planned Enhancement — Pretext Layer

In a full product pass, I would add a **Pretext-style** experience on top of this shell: dynamic copy with progressive reveals, expandable insight cards, and light motion to walk readers through the story (from definition → cohort split → takeaway). The goal is to turn the report into a **guided narrative** executives actually finish—without sacrificing the rigor of the underlying SQL and validations. The current page is the stable base; Pretext is the planned layer for **interactivity and storytelling** once the metrics contract is locked.

---

## CEO question — answer

**Metric:** Among users with at least one session, what **percentage rebook** (have a **second** session with `session_started` **within 30 days** of the **first** session’s start)? Split by first-session mentor tier: **Gold** vs **Silver/Bronze**.

**Results** (from `data/` in this repo; regenerate via `python3 src/ingest.py`):

| Cohort | Users (first session) | Rebooked within 30d | Rate |
|--------|----------------------:|--------------------:|-----:|
| Gold | 42 | 26 | **61.9%** |
| Silver / Bronze | 90 | 22 | **24.4%** |

**Business read:** First-time sessions with **Gold** mentors correlate with roughly **2.5×** the 30-day rebooking rate of **Silver/Bronze** in this slice. That pattern supports prioritizing Gold capacity, onboarding, or marketing tests—but treat it as **associative**, not causal: users who choose Gold may differ systematically (intent, company, timing). Validate with experiments or matched cohorts before large tier or pricing moves.

---

## What I learned / trade-offs

- **DuckDB here** — Zero infrastructure, one portable `analytics.db`, and SQL that ports cleanly to a warehouse; fast iteration for a bounded exercise beats standing up cloud resources.
- **vs production (Snowflake + Airflow)** — You gain scheduling, lineage, RBAC, and elastic compute; you trade away the simplicity of a single file—operational cost and coordination matter once freshness SLAs and many consumers appear.
- **If I had more time** — I’d add automated tests on session pairing edge cases and a thin `dbt`-style staging layer so dimensions and the CEO query stay declarative as the event schema evolves.

---

## Snowflake “next week” sketch

1. **Land** raw files in cloud storage (S3/GCS) with a stable prefix per batch.
2. **Snowpipe** (or Task + `COPY`) loads into `RAW_*` tables with variant JSON for events and typed CSV for dimensions.
3. **dbt** (or Snowflake tasks) builds `STG_` → `DIM_` / `FCT_` mirroring this repo; session pairing can stay in a Python UDF or move to procedural SQL if preferred.
4. **Warehouse sizing** — X-Small dev, Small for daily refresh; scale up for backfills.
5. **Governance** — Role-based access to PII; masking on `user_id` for broad analyst roles if needed.

---

## Repo map

```
pack-takehome/
├── run_all.sh               # venv + install + ingest + validate
├── data/                    # inputs
├── src/
│   ├── ingest.py
│   ├── validate.py
│   └── utils.py
├── models/
│   ├── dim_users.sql
│   ├── dim_mentors.sql
│   └── fct_sessions.sql     # schema notes; table built in ingest
├── analysis/
│   └── ceo_question.sql
├── dashboard/
│   ├── index.html
│   └── metrics.js           # generated by ingest
├── requirements.txt
└── README.md
```
