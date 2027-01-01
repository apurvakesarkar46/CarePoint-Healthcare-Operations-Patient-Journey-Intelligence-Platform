# CarePoint – Healthcare Operations & Patient Journey Intelligence Platform

**Day 10 – Data Engineering Hackathon Capstone**

CarePoint is an end-to-end Healthcare Data Engineering Platform developed to integrate, process, validate, and analyse operational data from multiple hospital departments, including OPD, IPD, Emergency, Laboratory, Pharmacy, and Billing.

The platform brings independently maintained hospital datasets into a centralized relational data warehouse, enabling consistent patient journey tracking, operational reconciliation, data quality monitoring, and management reporting.

Built using Python, Pandas, SQL, and MySQL, the solution focuses on reliable ETL processing, patient identity resolution, incremental data loading, automated validation, and traceable healthcare analytics.

---

## Project Overview

Hospital departments often maintain separate datasets, resulting in duplicate patient records, missing references, delayed laboratory results, prescription and dispensing mismatches, and billing inconsistencies.

CarePoint addresses these challenges through a structured data engineering workflow that:

- Integrates data from 11 synthetic healthcare datasets.
- Profiles and cleans raw departmental records.
- Resolves patient identities using standardized matching rules.
- Validates relationships between operational datasets.
- Stores integrated data in a centralized relational warehouse.
- Implements modular and repeatable Python ETL pipelines.
- Supports incremental processing and idempotent execution.
- Reconciles prescriptions, pharmacy dispensing, bills, and payments.
- Identifies data quality issues and maintains quarantine records.
- Generates SQL-based business intelligence and management dashboards.

## Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python 3 |
| Data Processing | Pandas, NumPy |
| Database | MySQL 8.0, SQLite |
| Query Language | SQL |
| ETL | Python-based Modular ETL |
| Data Configuration | YAML |
| Dashboard | Streamlit, HTML |
| Testing | Pytest |
| Version Control | Git, GitHub |
| Data Formats | CSV, JSON |

## System Architecture

The platform follows a modular data engineering architecture, moving data through ingestion, profiling, cleaning, validation, warehouse loading, reconciliation, and analytics.

**Architecture Workflow:**

```text
        Healthcare Department Data
                    |
                    v
          Raw CSV / JSON Files
                    |
                    v
          Data Profiling & Discovery
                    |
                    v
       Cleaning & Identity Resolution
                    |
                    v
        Data Validation & Quarantine
                    |
                    v
           Python ETL Pipeline
                    |
                    v
        Centralized Data Warehouse
               MySQL / SQLite
                    |
                    v
       Patient Journey & Reconciliation
                    |
                    v
           SQL Business Analytics
                    |
                    v
        Management Dashboard & Reports
```

## Project Modules

### 1. Data Profiling and Cleaning
- Profiles healthcare source datasets.
- Identifies missing values, duplicate records, invalid references, and inconsistent formats.
- Standardizes identifiers, timestamps, and status values.
- Maintains cleaned and quarantined datasets.
- Implements patient identity resolution without relying on name-only matching.

### 2. Healthcare Data Warehouse
- Designs a normalized relational database.
- Implements primary keys, foreign keys, unique constraints, and indexes.
- Maintains relationships between patients, appointments, visits, laboratory orders, prescriptions, pharmacy dispensing, admissions, bills, and payments.
- Includes an ER diagram and data dictionary.
- Supports historical tracking through Slowly Changing Dimension Type 2.

### 3. Python ETL Pipeline
- Implements reusable Extract, Transform, and Load modules.
- Supports full and incremental data loading.
- Maintains ETL execution logs and run-control records.
- Uses deterministic upsert logic for reliable processing.
- Prevents duplicate records during repeated execution.
- Includes CDC simulation and controlled recovery.

### 4. Patient Journey and Reconciliation
- Connects patient registration, appointments, visits, laboratory orders, prescriptions, and billing activities.
- Identifies missing and unmatched operational records.
- Compares prescribed and dispensed medicine quantities.
- Reconciles billing amounts against successful payments.
- Calculates operational metrics such as waiting time, consultation duration, and laboratory turnaround time.

### 5. Data Quality and Incident Management
- Implements critical and warning-level validation rules.
- Generates batch-level data quality scorecards.
- Maintains rejected and unresolved records with reason codes.
- Controls publication of trusted management data.
- Simulates all seven prescribed real-world incident scenarios.

### 6. SQL Analytics and Dashboard
- Executes 14 SQL business intelligence queries.
- Generates department-wise operational reports.
- Analyses appointments, visits, laboratory performance, pharmacy operations, billing, and payments.
- Provides management KPIs and trend visualizations.
- Displays ETL execution status, data freshness, and quality indicators.

## Project Execution

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the Complete ETL Pipeline

```bash
python run_pipeline.py
```

### 3. Execute Automated Tests

```bash
pytest -v
```

### 4. Launch the Interactive Dashboard

```bash
streamlit run dashboard/app.py
```

## Project Results

| Metric | Result |
|---|---:|
| Healthcare Source Datasets | 11 |
| Raw Records Processed | 46,600 |
| Canonical Patient Records | 5,032 |
| Quarantined / Review Records | 1,245 |
| Incremental Processing | Supported |
| Idempotent Execution | Verified |
| Real-World Incident Scenarios | 7/7 |
| SQL BI Queries | 14 |
| Automated Tests | 18/18 Passed |
| Data Quality Gate | Passed |

## Project Structure

```text
carepoint-healthcare-platform/
│
├── config/
│   └── pipeline_config.yaml
│
├── data/
│   ├── raw/
│   └── incident_feeds/
│
├── src/
│   ├── data_gen/
│   ├── profiling/
│   ├── cleaning/
│   ├── warehouse/
│   ├── etl/
│   ├── analytics/
│   ├── quality/
│   ├── incidents/
│   └── lineage/
│
├── sql/
│   ├── 01_mysql_schema.sql
│   ├── 02_mysql_staging_and_publish.sql
│   ├── 03_scd_type2.sql
│   ├── 04_indexes_and_performance.sql
│   ├── 05_bi_analytics_queries.sql
│   ├── 06_patient_journey_views.sql
│   └── sqlite_schema.sql
│
├── dashboard/
│   └── app.py
│
├── docs/
│   ├── architecture_diagram.png
│   ├── er_diagram.png
│   ├── data_dictionary.md
│   ├── source_to_target_mapping.md
│   ├── Project_Report.pdf
│   ├── Testing_Report.pdf
│   └── screenshots/
│
├── outputs/
│
├── tests/
│
├── requirements.txt
├── run_pipeline.py
└── README.md
```

## Team Contributions

The project was developed collaboratively by five team members, with clearly defined responsibilities across the data engineering workflow.

| Team Member | Responsibility |
|---|---|
| Apurva | Data profiling, synthetic datasets, data cleaning, and patient identity resolution |
| Zaid | MySQL warehouse design, database schema, constraints, and data modelling |
| Adarsh | Python ETL pipeline, incremental loading, run-control, and CDC |
| Anmol | Patient journey integration, reconciliation, SQL analytics, and dashboard |
| Srawan | Data quality framework, incident testing, documentation, and project integration |

## Privacy and Data Security

- Uses 100% synthetic healthcare datasets.
- Does not contain real patient records or clinical diagnosis information.
- Uses tokenized patient identifiers.
- Does not depend on AWS, Azure, GCP, paid APIs, or external cloud services.
- Designed for local execution and auditable data processing.

## Conclusion

CarePoint demonstrates an end-to-end healthcare data engineering workflow by integrating multiple departmental datasets into a centralized data warehouse. Through modular ETL processing, data quality validation, patient journey integration, operational reconciliation, and SQL-based analytics, the platform provides a reliable foundation for hospital operations monitoring and management reporting.

**Project:** Day 10 – Healthcare Data Engineering Capstone  
**Platform:** CarePoint – Healthcare Operations & Patient Journey Intelligence Platform
