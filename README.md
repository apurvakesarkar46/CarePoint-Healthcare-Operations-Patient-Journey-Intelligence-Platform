# CarePoint – Healthcare Operations & Patient Journey Intelligence Platform

### Day 10 | Data Engineering Hackathon Capstone

**An End-to-End Healthcare Data Engineering, Patient Journey Integration & Operational Intelligence Platform**

---

## 1. Project Overview

CarePoint is an end-to-end Healthcare Data Engineering Platform designed to integrate, process, validate, reconcile, and analyse operational data generated across multiple hospital departments, including OPD, IPD, Emergency, Laboratory, Pharmacy, and Billing.

Healthcare departments frequently maintain independent information systems and datasets, resulting in duplicate patient records, missing relationships, delayed laboratory results, prescription and dispensing mismatches, and billing inconsistencies.

CarePoint addresses these challenges by establishing a centralised and reliable healthcare data platform that combines departmental datasets into a structured relational warehouse.

The platform implements data profiling, patient identity resolution, modular ETL processing, incremental loading, automated data-quality validation, operational reconciliation, SQL-based business intelligence, and interactive management reporting.

Developed using Python, Pandas, SQL, and MySQL, CarePoint demonstrates a complete data engineering workflow with emphasis on data reliability, traceability, repeatability, and operational accuracy.

**Project Objectives**

- Integrate healthcare information from multiple hospital departments.
- Profile and clean raw healthcare datasets.
- Identify duplicate, missing, invalid, and inconsistent records.
- Establish canonical patient identity mapping.
- Develop a centralised relational healthcare warehouse.
- Implement modular and reusable Python ETL pipelines.
- Support incremental loading and idempotent execution.
- Reconcile prescriptions, pharmacy dispensing, bills, and payments.
- Implement automated data-quality rules and incident management.
- Generate SQL-based operational analytics and management dashboards.

---

## 2. Business Problem

Hospital departments generate operational information independently, making it difficult to maintain a consistent view of patient activities and hospital performance.

The major challenges addressed by CarePoint include:

| Business Challenge | CarePoint Solution |
|---|---|
| Duplicate patient records | Patient identity resolution and standardisation |
| Missing patient references | Referential integrity validation |
| Inconsistent departmental data | Standardised data-cleaning framework |
| Delayed laboratory results | Incremental processing and turnaround monitoring |
| Prescription and dispensing mismatches | Pharmacy reconciliation |
| Billing and payment inconsistencies | Financial reconciliation |
| Repeated data loads | Idempotent ETL processing |
| Pipeline execution failures | Run-control and recovery mechanisms |
| Poor operational visibility | SQL analytics and management dashboard |

---

## 3. Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python 3 |
| Data Processing | Pandas, NumPy |
| Database | MySQL 8.0, SQLite |
| Query Language | SQL |
| ETL Framework | Modular Python ETL |
| Configuration | YAML |
| Dashboard | Streamlit, HTML |
| Automated Testing | Pytest |
| Version Control | Git, GitHub |
| Input Data Formats | CSV, JSON |
| Data Modelling | Relational Database Design, ER Diagram |
| Data Engineering | Incremental Loading, CDC Simulation, SCD Type 2 |

---

## 4. System Architecture

CarePoint follows a modular data engineering architecture in which healthcare information passes through multiple processing and validation stages before becoming available for operational analytics.

### Architecture Workflow

```text
              HEALTHCARE DEPARTMENTS
                       |
          +------------+------------+
          |            |            |
         OPD          IPD       Emergency
          |            |            |
          +------------+------------+
                       |
             Laboratory / Pharmacy
                       |
                  Billing
                       |
                       v
              RAW SOURCE DATA
                CSV / JSON
                       |
                       v
             DATA PROFILING
           Discovery and Analysis
                       |
                       v
           DATA CLEANING LAYER
        Standardisation and Deduplication
                       |
                       v
          PATIENT IDENTITY RESOLUTION
                       |
                       v
           DATA QUALITY VALIDATION
             Clean / Quarantine
                       |
                       v
              PYTHON ETL ENGINE
          Extract - Transform - Load
                       |
                       v
           CENTRAL DATA WAREHOUSE
                MySQL / SQLite
                       |
             +---------+---------+
             |                   |
             v                   v
       PATIENT JOURNEY       RECONCILIATION
          ANALYTICS          AND VALIDATION
             |                   |
             +---------+---------+
                       |
                       v
                SQL ANALYTICS
                       |
                       v
             STREAMLIT DASHBOARD
                       |
                       v
             MANAGEMENT REPORTS
```

### Architecture Highlights

- Modular processing across independent data engineering layers.
- Centralised relational data storage.
- Data validation before trusted data publication.
- Incremental and repeatable ETL execution.
- Operational reconciliation and exception tracking.
- Traceability between source records and analytical outputs.

---

## 5. Healthcare Source Datasets

The platform integrates 11 synthetic healthcare source datasets.

| No. | Dataset | Description |
|---|---|---|
| 1 | patient_master.csv | Patient registration and demographic tokens |
| 2 | appointments.csv | Appointment bookings and statuses |
| 3 | visits.csv | Patient consultation and visit information |
| 4 | lab_orders.csv | Laboratory orders and result timestamps |
| 5 | prescriptions.csv | Prescription and medicine information |
| 6 | pharmacy_dispensing.csv | Medicine dispensing transactions |
| 7 | bills.csv | Consultation, laboratory, pharmacy and billing information |
| 8 | payments.csv | Patient payment transactions |
| 9 | admissions_discharge.csv | Inpatient admission and discharge records |
| 10 | department_master.csv | Hospital department information |
| 11 | Additional incident/source feeds | Simulated operational exceptions and incremental records |

All datasets use synthetic information and include deliberately introduced data-quality scenarios for testing and validation.

---

## 6. Project Modules

### Module 01 – Data Profiling and Cleaning

**Objective:** Analyse healthcare source datasets and improve data consistency before warehouse integration.

**Implementation:**
- Load source datasets using Python and Pandas.
- Generate source profiling reports.
- Analyse row counts, column types, missing values and duplicate records.
- Identify invalid identifiers and foreign-key references.
- Standardise column names, timestamps and status values.
- Implement patient identity resolution.
- Prepare cleaned, quarantined and unresolved records.
- Maintain reason codes for data-quality exceptions.

**Outcome:** Standardised and validated healthcare source datasets.

### Module 02 – MySQL Healthcare Data Warehouse

**Objective:** Design a centralised relational warehouse for integrated hospital information.

**Implementation:**
- Create relational healthcare database tables.
- Define primary and foreign keys.
- Implement unique constraints and indexes.
- Establish relationships between operational entities.
- Maintain source-system identifiers.
- Develop ER diagrams and a data dictionary.
- Implement staging and publishing mechanisms.
- Support historical tracking through SCD Type 2.

**Outcome:** A structured relational warehouse supporting consistent healthcare data integration.

### Module 03 – Modular Python ETL Pipeline

**Objective:** Build a reusable, reliable, and repeatable data processing pipeline.

**Implementation:**
- Implement Extract, Transform, and Load operations.
- Organise processing into reusable Python modules.
- Configure source paths and processing parameters using YAML.
- Support full and incremental loading.
- Maintain ETL run IDs and execution status.
- Track inserted, updated, rejected and processed records.
- Implement deterministic upsert logic.
- Add logging and exception handling.
- Support CDC simulation and controlled recovery.

**Outcome:** A traceable and repeatable healthcare ETL pipeline.

### Module 04 – Patient Journey and Reconciliation

**Objective:** Integrate patient operational activities and identify departmental inconsistencies.

**Implementation:**
- Connect patient registration and appointments.
- Link appointments with visits.
- Integrate laboratory and prescription information.
- Compare prescribed and dispensed quantities.
- Identify unmatched pharmacy transactions.
- Reconcile bill amounts against successful payments.
- Identify unpaid, partially paid, fully paid and overpaid bills.
- Calculate waiting time, consultation duration and laboratory turnaround time.
- Track admission and discharge information.

**Outcome:** Integrated patient journey information and operational reconciliation reports.

### Module 05 – Data Quality and Incident Management

**Objective:** Establish validation controls and verify the reliability of the complete platform.

**Implementation:**
- Define critical and warning-level validation rules.
- Identify missing primary keys and invalid foreign keys.
- Detect duplicate transactions.
- Validate financial values and timestamp sequences.
- Generate batch-level data-quality scorecards.
- Maintain rejected and unresolved records.
- Execute seven real-world incident scenarios.
- Develop automated tests using Pytest.
- Document testing results and recovery evidence.

**Outcome:** Improved data reliability, controlled exception handling and auditable execution.

### Module 06 – SQL Business Intelligence and Dashboard

**Objective:** Convert integrated healthcare records into meaningful management insights.

**Implementation:**
- Develop 14 SQL business intelligence queries.
- Generate daily appointment reports.
- Calculate appointment-to-visit conversion rates.
- Analyse waiting time and consultation duration.
- Monitor laboratory turnaround time.
- Analyse pharmacy dispensing.
- Generate billing and payment reports.
- Calculate inpatient operational metrics.
- Develop department-wise performance comparisons.
- Visualise management KPIs using Streamlit.

**Outcome:** Interactive management reporting and healthcare operational analytics.

---

## 7. Database Design

The relational warehouse organises healthcare information into interconnected entities.

**Core Database Entities**

- Patient
- Department
- Doctor
- Appointment
- Visit
- Lab_Order
- Prescription
- Pharmacy_Dispensing
- Admission
- Bill
- Payment

**Database Engineering Features**

- Primary key and foreign key relationships.
- Unique business identifiers.
- Appropriate database data types.
- Referential integrity constraints.
- Query performance indexes.
- Staging and publish operations.
- Historical data management using SCD Type 2.
- Source-system and source-record traceability.

**Database Technologies:** MySQL 8.0 and SQLite.

---

## 8. Data Engineering Features

| Feature | Description |
|---|---|
| Data Profiling | Analyses source datasets and identifies data-quality issues. |
| Data Cleaning | Standardises values and handles missing or duplicate records. |
| Identity Resolution | Maps source patient identifiers to canonical patient keys. |
| ETL Processing | Implements modular extraction, transformation and loading. |
| Incremental Loading | Processes new and modified records using documented watermarks. |
| Idempotency | Prevents duplicate business records during repeated execution. |
| CDC Simulation | Supports simulated insert, update and delete processing. |
| SCD Type 2 | Preserves historical changes in selected dimensional attributes. |
| Data Quality | Applies critical and warning-level validation rules. |
| Quarantine Management | Separates invalid and unresolved records for investigation. |
| Reconciliation | Compares operational and financial transactions. |
| Data Lineage | Supports tracking of source records and ETL execution. |
| Controlled Recovery | Supports selected batch reprocessing with execution tracking. |

---

## 9. Real-World Incident Scenarios

The platform implements seven incident scenarios to demonstrate operational reliability and exception management.

| Incident | Scenario | Expected Handling |
|---|---|---|
| INC-01 | Patient Identity Collision | Prevent unsafe patient merging and retain identity exceptions. |
| INC-02 | Late Laboratory Result | Process late-arriving records incrementally. |
| INC-03 | Duplicate Payment File | Prevent duplicate financial transactions. |
| INC-04 | Prescription Mismatch | Quarantine unmatched or inconsistent dispensing records. |
| INC-05 | Partial ETL Failure | Restart failed processing without duplicating successful loads. |
| INC-06 | Billing Correction | Reconcile revised billing amounts against existing payments. |
| INC-07 | Invalid Chronology | Flag invalid consultation and admission/discharge timestamps. |

Each incident is designed to demonstrate detection, validation, correction or quarantine, safe reprocessing and documented outcomes.

---

## 10. SQL Business Intelligence

The platform includes 14 SQL analytical queries covering healthcare operational activities.

Key analytical areas include:

1. Daily appointment volume by department and status.
2. Appointment-to-visit conversion rate.
3. Average patient waiting time.
4. Average consultation duration.
5. Laboratory turnaround time.
6. Pending laboratory results.
7. Prescribed versus dispensed quantities.
8. Daily billing amount and net revenue.
9. Bill-to-payment reconciliation.
10. Inpatient admission and length-of-stay analysis.
11. Patient revisit analysis.
12. Department operational scorecard.
13. Data-quality and exception analysis.
14. ETL execution and data freshness monitoring.

All analytical outputs are designed to be derived from underlying warehouse data using SQL.

---

## 11. Management Dashboard

The Streamlit dashboard provides an operational overview of integrated healthcare information.

**Dashboard Components**

- Total appointment volume.
- Completed visits.
- Appointment cancellation and no-show rates.
- Average patient waiting time.
- Pending laboratory results.
- Payment collection rate.
- Department-wise comparisons.
- Operational trend charts.
- Pharmacy reconciliation status.
- Billing and payment summaries.
- ETL execution status.
- Data-quality indicators.
- Last successful processing information.

**Dashboard Technology:** Streamlit, Python, SQL and HTML.

---

## 12. Project Execution

### Prerequisites

Install the following tools:

- Python 3
- MySQL 8.0 (if using MySQL)
- Git
- Visual Studio Code
- pip package manager

### Step 1 – Clone the Repository

```powershell
git clone https://github.com/apurvakesarkar46/CarePoint-Healthcare-Operations-Patient-Journey-Intelligence-Platform.git
```

### Step 2 – Navigate to the Project Directory

```powershell
cd CarePoint-Healthcare-Operations-Patient-Journey-Intelligence-Platform
```

### Step 3 – Create a Virtual Environment

```powershell
py -m venv venv
```

### Step 4 – Activate the Virtual Environment

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 5 – Upgrade pip

```powershell
py -m pip install --upgrade pip
```

### Step 6 – Install Dependencies

```powershell
pip install -r requirements.txt
```

### Step 7 – Configure the Database

Configure the database connection and other required settings according to the project's configuration file.

For example, a MySQL connection may use:

```text
DATABASE_URL=mysql+pymysql://username:password@localhost:3306/carepoint
```

Use your actual local database credentials and ensure the database and required tables are available.

### Step 8 – Run the Complete ETL Pipeline

```powershell
python run_pipeline.py
```

### Step 9 – Execute Automated Tests

```powershell
pytest -v
```

### Step 10 – Launch the Management Dashboard

```powershell
streamlit run dashboard/app.py
```

Open the local dashboard:

```text
http://localhost:8501
```

---

## 13. Project Results and Evaluation

The following results represent the project figures supplied in the project documentation.

| Evaluation Metric | Reported Result |
|---|---:|
| Healthcare Source Datasets | 11 |
| Raw Records Processed | 46,600 |
| Canonical Patient Records | 5,032 |
| Quarantined / Review Records | 1,245 |
| Incremental Processing | Supported |
| Idempotent Execution | Verified |
| Real-World Incident Scenarios | 7/7 |
| SQL Business Intelligence Queries | 14 |
| Automated Tests | 18/18 Passed |
| Data Quality Gate | Passed |

---

## 14. Project Directory Structure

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

---

## 15. Team Contributions

The project was collaboratively developed by five team members, with individual responsibilities distributed across the data engineering workflow.

| Team Member | Assigned Responsibility |
|---|---|
| Apurva Kesarkar | Data Profiling, Synthetic Dataset Processing, Data Cleaning and Patient Identity Resolution |
| Juved MahammadRafik Attar | MySQL Warehouse Design, Database Schema, Constraints and Data Modelling |
| Adarsh Hajgulkar | Python ETL Pipeline, Incremental Loading, Run Control and CDC |
| Anmol Janamatti | Patient Journey Integration, Reconciliation, SQL Analytics and Dashboard Development |
| Srawan Bucche | Data Quality Framework, Incident Testing, Documentation and Project Integration |

---

## 16. Privacy and Data Security

CarePoint is designed as a healthcare operations and data engineering prototype.

- Uses synthetic healthcare datasets.
- Does not require real patient medical records.
- Avoids clinical diagnosis and treatment decision-making.
- Uses tokenised identifiers in analytical processing.
- Supports controlled handling of rejected and unresolved records.
- Does not require AWS, Azure or GCP services.
- Does not depend on paid APIs or external cloud infrastructure.
- Supports local development and execution.

---

## 17. Future Enhancements

Potential improvements include:

- Implementing advanced incremental CDC processing.
- Extending data lineage and audit reporting.
- Improving warehouse query performance.
- Adding additional operational dashboard visualisations.
- Expanding automated integration and regression testing.
- Introducing role-based access control for dashboard users.
- Supporting larger synthetic healthcare datasets.

---

## 18. Conclusion

CarePoint demonstrates a complete end-to-end healthcare data engineering workflow, transforming independently maintained departmental datasets into a centralised, validated and analytically useful data platform.

By combining Python-based data processing, relational MySQL warehousing, modular ETL architecture, incremental loading, automated data-quality validation, patient journey integration, operational reconciliation and SQL business intelligence, the platform establishes a reliable foundation for healthcare operations monitoring and management reporting.

The project highlights the importance of data accuracy, referential integrity, repeatable processing, exception traceability and reliable analytics in a multi-department hospital environment.

---

## Project Information

| Field | Details |
|---|---|
| Project Name | CarePoint |
| Project Title | Healthcare Operations & Patient Journey Intelligence Platform |
| Hackathon | Day 10 – Data Engineering Hackathon Capstone |
| Team | TEAM C |
| Project Domain | Healthcare Data Engineering |
| Primary Technologies | Python, Pandas, SQL, MySQL |
| Analytics | SQL Business Intelligence and Streamlit |
| Version Control | Git and GitHub |
| Execution Environment | Local Development Environment |

**GitHub Repository:**  
https://github.com/apurvakesarkar46/CarePoint-Healthcare-Operations-Patient-Journey-Intelligence-Platform

**Repository Main Branch:**  
https://github.com/apurvakesarkar46/CarePoint-Healthcare-Operations-Patient-Journey-Intelligence-Platform/tree/main

---

*CarePoint – Transforming Disconnected Healthcare Data into Reliable Operational Intelligence.*
