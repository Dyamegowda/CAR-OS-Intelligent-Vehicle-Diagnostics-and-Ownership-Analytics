# CAR OS: INTELLIGENT VEHICLE SYSTEM AND COST MANAGEMENT PLATFORM

[![Python](https://img.shields.io/badge/Python-3.10%2B%20(Verified%203.14)-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0.3-black.svg)](https://flask.palletsprojects.com/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0.36-red.svg)](https://www.sqlalchemy.org/)
[![SQLite](https://img.shields.io/badge/Database-SQLite%203-lightgrey.svg)](https://www.sqlite.org/)
[![Scikit-Learn](https://img.shields.io/badge/ML-Scikit--Learn%201.5.2%2B-orange.svg)](https://scikit-learn.org/)
[![Chart.js](https://img.shields.io/badge/Charts-Chart.js%204.4.4-ff6384.svg)](https://www.chartjs.org/)
[![License](https://img.shields.io/badge/License-Academic%20Mini--Project-green.svg)]()

> **Academic College Mini-Project**: A full-stack vehicle management, telemetry diagnostics, trip accounting, and ownership cost analysis platform built with Flask, SQLAlchemy, SQLite, Chart.js, and companion Scikit-Learn models.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Current Modules](#2-current-modules)
3. [Manual Odometer-Based Trip Management](#3-manual-odometer-based-trip-management)
4. [Architecture and Design Decisions](#4-architecture-and-design-decisions)
5. [Folder Structure](#5-folder-structure)
6. [Installation and Setup (Windows PowerShell)](#6-installation-and-setup-windows-powershell)
7. [Demonstration Data Instructions](#7-demonstration-data-instructions)
8. [Machine Learning and Decision Architecture](#8-machine-learning-and-decision-architecture)
9. [REST API Documentation](#9-rest-api-documentation)
10. [Testing](#10-testing)
11. [Important Project Limitations](#11-important-project-limitations)

---

## 1. Project Overview

**CAR OS** centralizes vehicle lifecycle tracking, operating expenditures, fuel and EV charging energy metrics, manual odometer-based trip logs, diagnostic trouble codes (DTCs), tri-tier vehicle valuation, and transparent **Maintain–Repair–Sell** recommendations in a unified web platform.

It is designed to support:
- **Personal vehicle owners** tracking servicing intervals, fuel economy, trip costs, and resale equity.
- **Fleet operators** monitoring multi-vehicle health status, scheduled service budgets, and fleet-wide Total Cost of Ownership (TCO).
- **Cab operators** tracking per-kilometre running costs, tolls, parking, and high-mileage wear across Petrol, Diesel, CNG, Hybrid, and Electric vehicles.
- **Rental vehicle owners** categorizing **Personal**, **Business**, and **Rental** trips and comparing vehicle utilization without double-counting expenses.

---

## 2. Current Modules

| # | Module | Route(s) | Core Capabilities |
| :-: | :--- | :--- | :--- |
| 1 | **Dashboard** | `/`, `/dashboard` | Fleet KPI summary (vehicles, average health, Healthy/Attention/Critical breakdown, resale total, Fleet TCO, upcoming maintenance), plus Chart.js charts for health distribution, 6-month expenses, and maintenance categories. |
| 2 | **Vehicle Registry** | `/vehicles`, `/vehicles/add`, `/vehicles/<id>` | Full CRUD with local vehicle-catalogue autocomplete (`/api/vehicles/catalogue`), powertrain classification (`Petrol`, `Diesel`, `CNG`, `Hybrid`, `Electric`), optional OBD snapshot on add, manual showroom-price override, and automatic score/valuation recalculation. |
| 3 | **Maintenance Management** | `/maintenance`, `/maintenance/add`, `/maintenance/import` | Component-level service logs, rule-based overdue/upcoming reminders (`date` and `odometer` thresholds), empirical scheduled service cost budgets, and Excel service-history ingestion (`CAR_OS_Dataset_Service_History_VISIBLE.xlsx`). |
| 4 | **Fuel & EV Charging Management** | `/fuel`, `/fuel/add` | Fill-up and charging logs with date/vehicle filters, bidirectional `quantity × unit_price` calculation, monthly expense/distance chart, and strict unit segregation (`km/L` for Petrol/Diesel/Hybrid, `km/kg` for CNG, `km/kWh` for EV). |
| 5 | **Expense Management** | `/expenses`, `/expenses/add` | Categorized operational expenditures (`Fuel`, `Maintenance/Repair`, `Insurance`, `Registration/Tax`, `Cleaning`, `Parts`, `Tyres`, `Parking & Tolls`, `Other`), modal + AJAX quick entry, category breakdown, and linked-record deduplication. |
| 6 | **OBD-II Diagnostics** | `/diagnostics`, `/diagnostics/add`, `/diagnostics/import` | Manual DTC logging (e.g., `P0420`, `P0300`), powertrain-aware parameter checks (e.g., excluding ICE coolant/RPM for EVs), and 3-step CSV telemetry import wizard with duplicate detection and rejection error CSV download. |
| 7 | **Vehicle Health Assessment** | Integrated in Vehicles & `health_service.py` | Deterministic `0–100` scoring formula deducting capped points for vehicle age, odometer mileage, service history completeness, reported issues, and optional OBD-II DTC/coolant/12V battery advisories. |
| 8 | **Resale Valuation** | `/valuation` | Tri-tier valuation displaying **Original Showroom Price** (variant/year-matched catalog or user-entered), **Current Market Asking Price** (CarDekho 2020 comparable listings with strict powertrain and ±3-year filters), and **Estimated Resale Value** (CarDekho ML + EV/condition calibration). |
| 9 | **Maintain–Repair–Sell Decision Support** | `/decisions`, `/decisions/<id>` | Explainable rule-based recommender evaluating health score, reported issues, cumulative maintenance cost vs. resale ratio, service history, OBD DTCs, fuel economy, and depreciation. |
| 10 | **Fleet Analytics & TCO** | `/reports`, `/api/reports`, `/api/dashboard` | Vehicle-wise TCO combining maintenance, fuel/energy, and deduplicated standalone expenses (`cost_per_km`, `tco_per_km`) without double-counting linked maintenance, fuel, or trip expenses. |
| 11 | **Manual Odometer-Based Trip Management** | `/trips`, `/trips/add`, `/trips/history`, `/trips/<id>` | Manual odometer trip logging, start/end time duration calculation, `Actual` vs. `Estimated` vs. `Unavailable` fuel accounting, `Toll`/`Parking`/`Food`/`Other` trip expenses synced to `ExpenseRecord`, and monthly/vehicle analytics. |

---

## 3. Manual Odometer-Based Trip Management

CAR OS Trip Management is **strictly manual odometer-based**. It does not use GPS tracking, browser geolocation, or external route-mapping APIs.

### Manual Trip Entry (`/trips/add` & `/trips/<id>/edit`)
- **Vehicle selection** (validates registered vehicle exists)
- **Trip date** (defaults to current date)
- **Starting location** and **Destination**
- **Starting odometer** and **Ending odometer** (server enforces `Ending Odometer >= Starting Odometer` and non-negative values; optional checkbox to sync the vehicle's main odometer when higher)
- **Start time** and **End time** (optional `HH:MM`; server validates `End Time >= Start Time`)
- **Trip category**: `Personal`, `Business`, or `Rental`
- **Purpose** and **Notes**
- **Optional actual fuel/energy consumed & cost**, plus **optional other trip expenses**

### Automatic Calculations
```text
Distance (km)      = Ending Odometer − Starting Odometer
Duration           = End Time − Start Time
Total Trip Cost    = Effective Fuel Cost + Other Trip Expenses
Cost per KM (₹/km) = Total Trip Cost / Distance
```
- Returns `Unavailable` (`None`) for Total Trip Cost and Cost per KM when neither fuel cost nor other trip expenses exist (or when distance is `0`).

### Fuel and Energy Accounting
- **Strict unit segregation**:
  - **Petrol / Diesel / Hybrid**: Litres (`L`, `km/L`)
  - **CNG**: Kilograms (`kg`, `km/kg`)
  - **Electric (EV)**: Kilowatt-hours (`kWh`, `km/kWh`)
- **Three explicit data states** (`fuel_data_source` in [`models/vehicle_models.py`](models/vehicle_models.py) and `calculate_trip_fuel_details()` in [`services/trip_service.py`](services/trip_service.py)):
  1. **Actual**: User explicitly enters actual fuel/energy consumed and/or actual trip fuel cost (`is_fuel_estimated = False`).
  2. **Estimated**: Derived pro-rata from the vehicle's existing `FuelRecord` entries (`Avg Economy = sum(distance_km) / sum(quantity)`, `Est. Consumed = Distance / Avg Economy`, `Est. Cost = Est. Consumed × Avg Unit Price`). Never assumes an entire tank fill-up was consumed during one trip.
  3. **Unavailable**: If the vehicle has insufficient `FuelRecord` history (or `Distance = 0`), values remain `None` and the UI displays **Unavailable** instead of fabricating fuel numbers.

### Trip Expenses & Fleet TCO Double-Counting Prevention
- **Categories**: `Toll`, `Parking`, `Food`, `Other` (`TripExpense`).
- **Ledger synchronization**: Creating, editing, or deleting a `TripExpense` automatically creates, updates, or deletes a matching `ExpenseRecord` linked via `ExpenseRecord.linked_trip_expense_id` (`Toll`/`Parking` → `Parking & Tolls`; `Food`/`Other` → `Other`). Deleting that linked expense from `/expenses` also removes the corresponding `TripExpense`.
- **Anti-double-counting guarantee**:
  - Fleet TCO (`analytics_routes.py`) sums `MaintenanceRecord.cost + FuelRecord.cost + non_maint_expenses` (from `ExpenseRecord`, excluding `linked_maintenance_id` and `Fuel` categories).
  - Because trip tolls/parking/food/other expenses live in `ExpenseRecord` with `linked_trip_expense_id`, they appear in `/expenses` and Fleet TCO **exactly once**.
  - Estimated or actual per-trip fuel cost stored on `Trip` is **never** added on top of `FuelRecord.cost` in Fleet TCO.

### Trip Analytics & History
- **Dashboard (`/trips`)**: Total trips, total distance travelled, total trip expenses (`Fuel + Other`), average trip cost per km, most-used vehicle, unit-segregated fuel/energy summary, **Monthly Distance & Trip Count** chart, **Monthly Trip Expenses (Fuel vs. Other)** stacked bar chart, **Vehicle-Wise Distance Comparison** horizontal bar chart, **Personal vs. Business vs. Rental** doughnut & breakdown table, monthly statistics table, and recent trips.
- **Trip History (`/trips/history`)**: Filterable by **Vehicle**, **Date range** (`date_from`–`date_to`), and **Trip category** (`Personal`, `Business`, `Rental`), with links to view details, edit, or delete trips.

---

## 4. Architecture and Design Decisions

CAR OS follows a layered Flask architecture separating HTTP routing, business logic, persistence, and presentation:

```text
Browser (Jinja2 + CSS3 + Vanilla JS + Chart.js 4.4.4)
   │
   ▼
Flask Blueprints (routes/) ──► Request validation, HTML rendering & JSON APIs
   │
   ▼
Domain Services (services/) ──► Deterministic formulas, ML inference, CSV/Excel ingestion, TCO sync
   │
   ▼
SQLAlchemy 2.0 ORM (models/) ──► Relational schema, cascades, indexes & SQLite migrations
   │
   ▼
SQLite Database (instance/caros.db)
```

- **Application Factory & Blueprints**: [`app.py`](app.py) implements `create_app(config_name)` using [`config.py`](config.py) (`DevelopmentConfig`, `TestingConfig`, `ProductionConfig`) and registers 5 Blueprints: `vehicle_bp`, `maintenance_bp`, `fuel_bp`, `analytics_bp`, and `trip_bp`.
- **Database Schema & Non-Destructive Migrations**: [`models/vehicle_models.py`](models/vehicle_models.py) defines 9 ORM tables (`Vehicle`, `MaintenanceRecord`, `FuelRecord`, `ExpenseRecord`, `DiagnosticRecord`, `OBDRecord`, `ValuationRecord`, `Trip`, `TripExpense`) with foreign keys, cascade delete-orphans, and compound indexes. On startup, `create_app()` calls `apply_sqlite_migrations(db.engine)` followed by `db.create_all()` to inspect existing SQLite tables and safely add new columns without dropping existing user data.
- **Frontend & Visualizations**: Jinja2 templates inherit from [`templates/base.html`](templates/base.html), styled with custom CSS variables in [`static/css/style.css`](static/css/style.css), interactive modals/DOM helpers in [`static/js/app.js`](static/js/app.js), and **Chart.js 4.4.4** helpers in [`static/js/charts.js`](static/js/charts.js) (passing server JSON via `<script type="application/json">` blocks).

---

## 5. Folder Structure

```text
car_os/
├── app.py                                      # Flask application factory & Jinja filters
├── config.py                                   # Development, Testing & Production configs
├── run.py                                      # Web server launcher (127.0.0.1:5000)
├── seed_data.py                                # Wrapper delegating to scripts/reset_demo_data.py
├── requirements.txt                            # Python dependencies
├── README.md                                   # Project documentation
├── CAR_OS_Dataset_Service_History_VISIBLE.xlsx # Sample service history workbook for import
├── toyota_car_os_dataset.csv                   # Auxiliary evaluation dataset
├── train_set.csv                               # Auxiliary evaluation split
├── test_set.csv                                # Auxiliary evaluation split
│
├── models/
│   ├── __init__.py                             # Exports db and all ORM models
│   └── vehicle_models.py                       # ORM models, indexes & apply_sqlite_migrations()
│
├── routes/
│   ├── __init__.py
│   ├── vehicle_routes.py                       # Vehicle CRUD, catalogue autocomplete & showroom override
│   ├── maintenance_routes.py                   # Maintenance CRUD, reminders & Excel dataset import
│   ├── fuel_routes.py                          # Fuel/EV logging & date-filtered summaries
│   ├── analytics_routes.py                     # Dashboard, expenses, valuation, decisions, OBD & reports
│   └── trip_routes.py                          # Manual odometer trips, trip expenses & trip analytics
│
├── services/
│   ├── __init__.py
│   ├── health_service.py                       # Deterministic 0–100 health score & OBD penalty rules
│   ├── valuation_service.py                    # Tri-tier valuation (Showroom, Market, Resale)
│   ├── showroom_price_service.py               # Variant/year catalog matching & starting price lookup
│   ├── market_pricing_service.py               # CarDekho 2020 comparable listing filter & IQR cleaning
│   ├── fuel_service.py                         # Powertrain-segregated km/L, km/kg, km/kWh analytics
│   ├── maintenance_service.py                  # Calendar & odometer service reminder classification
│   ├── maintenance_budget_service.py           # Scheduled periodic service cost estimates
│   ├── decision_service.py                     # Explainable Maintain–Repair–Sell rule engine
│   ├── obd_service.py                          # DTC validation, knowledge base & parameter checks
│   ├── obd_reference_service.py                # Powertrain OBD PID applicability rules
│   ├── obd_import_service.py                   # 3-step OBD CSV preview, mapping & ingestion
│   ├── dataset_service.py                      # Excel service history inspection & idempotent import
│   ├── vehicle_catalogue_service.py            # Local make/model autocomplete index
│   └── trip_service.py                         # Odometer distance, time duration, fuel/expense sync & analytics
│
├── ml/
│   ├── __init__.py
│   ├── train_models.py                         # Synthetic baseline training (RF, GBR, Ridge)
│   ├── train_indian_resale.py                  # CarDekho Indian resale GBR training pipeline
│   ├── predict.py                              # Model loaders & /api/ml/status provider
│   ├── evaluation.py                           # CLI audit report for saved ML artifacts
│   └── saved_models/                           # Serialized .pkl artifacts (plus pre-integration backup)
│
├── data/
│   ├── README.md                               # Provenance notes for reference datasets
│   ├── indian_showroom_prices.csv              # Historical variant-level ex-showroom prices
│   ├── indian_starting_prices_top5.csv         # Top 5 Indian OEM starting ex-showroom prices
│   ├── indian_starting_prices_top5.json        # JSON mirror of starting price reference
│   └── obd_reference_parameters.json           # Powertrain OBD parameter ranges & applicability
│
├── dataset/                                    # Raw CarDekho CSV, EV CSV, OBD drive/idle/live CSVs & docs
│
├── experiments/
│   └── new_datasets_eval/                      # Offline benchmark scripts & summary JSON
│
├── scripts/
│   ├── reset_demo_data.py                      # Dry-run & operational fleet reset/seeder
│   ├── seed_trip_demo_data.py                  # Idempotent manual trip & trip-expense demo seeder
│   ├── extract_top5_prices.py                  # PDF-to-CSV/JSON price extraction helper
│   └── smoke_all_valuations.py                 # CLI smoke check for /api/vehicles/<id>/valuation
│
├── templates/                                  # Jinja2 HTML templates
│   ├── base.html                               # Sidebar layout, flash alerts & delete modal
│   ├── index.html                              # Fleet Overview dashboard
│   ├── vehicles.html                           # Fleet directory & filters
│   ├── add_vehicle.html                        # Vehicle registration with autocomplete & OBD fields
│   ├── vehicle_detail.html                   # Tri-tier valuation, OBD, maintenance & audit view
│   ├── maintenance.html                        # Maintenance history, reminders & budgets
│   ├── add_maintenance.html                    # Service record entry form
│   ├── import_dataset.html                     # Excel service history import UI
│   ├── fuel.html                               # Fuel & EV energy dashboard & segregated breakdown
│   ├── add_fuel.html                           # Fuel/charging entry form
│   ├── expenses.html                           # Expense ledger, category cards & quick-add modal
│   ├── add_expense.html                        # Standalone expense entry form
│   ├── diagnostics.html                        # OBD-II & manual diagnostic logs
│   ├── add_diagnostic.html                     # Manual diagnostic entry form
│   ├── import_obd.html                         # 3-step OBD CSV import wizard
│   ├── valuation.html                          # Fleet tri-tier valuation comparison
│   ├── decisions.html                          # Fleet Maintain–Repair–Sell overview
│   ├── decision_detail.html                    # Single-vehicle decision rationale breakdown
│   ├── reports.html                            # Fleet TCO & cost/km reports
│   ├── trips.html                              # Trip Management dashboard & monthly/vehicle charts
│   ├── add_trip.html                           # Manual odometer trip entry form
│   ├── edit_trip.html                          # Edit manual trip form
│   ├── trip_history.html                       # Filterable trip history table
│   └── trip_detail.html                        # Trip details, fuel breakdown & trip expenses
│
├── static/
│   ├── css/style.css                           # Dark navy & teal dashboard theme
│   └── js/
│       ├── app.js                              # Flash dismissal, delete modal & nav highlighting
│       └── charts.js                           # Chart.js renderers (fleet, fuel & trip charts)
│
├── tests/                                      # Automated unittest test suites
│   ├── test_api.py
│   ├── test_autocomplete_and_obd_import.py
│   ├── test_calculations.py
│   ├── test_dataset_and_lifecycle.py
│   ├── test_demo_data_reset.py
│   ├── test_expenses.py
│   ├── test_fuel_and_valuation_fixes.py
│   ├── test_indian_datasets_integration.py
│   ├── test_obd.py
│   ├── test_trips.py
│   ├── test_ui_and_calculation_improvements.py
│   ├── test_valuation_system.py
│   └── test_vehicles.py
│
└── instance/
    └── .gitkeep                                # SQLite DB (caros.db) created at runtime
```

---

## 6. Installation and Setup (Windows PowerShell)

### Prerequisites
- Python 3.10 or newer (verified on Python 3.14.6)
- Git

### Step-by-Step Setup

1. **Clone the repository and enter the project directory:**
```powershell
git clone https://github.com/suhasbs19/car_os.git
cd car_os
```

2. **Create and activate a virtual environment:**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```
*(If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.)*

3. **Install dependencies:**
```powershell
pip install -r requirements.txt
```

4. **Initialize or migrate the SQLite database:**
```powershell
python -c "from app import create_app; create_app('development')"
```
This creates `instance\caros.db` (if missing) and executes `apply_sqlite_migrations()` + `db.create_all()` non-destructively.

5. **Seed demonstration data (optional — see [Section 7](#7-demonstration-data-instructions)):**
```powershell
python seed_data.py
python scripts/seed_trip_demo_data.py
```

6. **Run the application:**
```powershell
python run.py
```
Open **[http://127.0.0.1:5000](http://127.0.0.1:5000)** in your browser.

---

## 7. Demonstration Data Instructions

CAR OS provides separate scripts for **fleet baseline data** and **trip demonstration data**:

### A. Initial Demo Fleet & Operational Records
- **`scripts/reset_demo_data.py`** (also invoked by **`seed_data.py`**):
  - **Dry-run preview (safe, makes no DB changes):**
    ```powershell
    python scripts/reset_demo_data.py --dry-run
    ```
  - **Apply fleet reset & seeding (replaces operational tables with 8 demo vehicles, 15 maintenance records, 26 fuel/EV/CNG records, 25 expenses, 7 OBD records, and 7 manual diagnostics):**
    ```powershell
    python scripts/reset_demo_data.py --confirm-destructive-cleanup
    ```
    Or via the wrapper:
    ```powershell
    python seed_data.py
    ```
  > **Warning:** `seed_data.py` and `--confirm-destructive-cleanup` clear existing operational rows in FK-safe order before inserting the 8 baseline demo vehicles. Do not run them if you want to keep custom operational data.

### B. Trip Management Demo Data (`scripts/seed_trip_demo_data.py`)
- **Preview without modifying the database:**
  ```powershell
  python scripts/seed_trip_demo_data.py --dry-run
  ```
- **Insert realistic demo trips & expenses safely (idempotent — safe to run multiple times):**
  ```powershell
  python scripts/seed_trip_demo_data.py
  ```
  Inserts 20 manual odometer trips across 4 calendar months (`Business`, `Personal`, `Rental`), 28 synchronized `TripExpense` items (`Toll`, `Parking`, `Food`, `Other`), and demonstrates all three fuel states (`Actual`, `Estimated`, `Unavailable`) using the existing 8 vehicles plus one non-duplicate Hybrid vehicle (`DEMO-KA-009`). Demo records carry `[DEMO_TRIP_SEED:...]` markers so re-runs skip existing entries instead of duplicating them.
- **Remove only the seeded trip demo data (preserving user records and existing fleet):**
  ```powershell
  python scripts/seed_trip_demo_data.py --remove
  ```

---

## 8. Machine Learning and Decision Architecture

CAR OS explicitly separates **empirical/synthetic ML models** from **deterministic rule-based calculations** and **heuristic decision support**.

### Implemented ML Models (`ml/`)

| Artifact (`ml/saved_models/`) | Script | Algorithm | Input Features | Target | Training Dataset | Live Usage |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `resale_regressor_cardekho_v1.pkl` | `ml/train_indian_resale.py` | `TransformedTargetRegressor` (`log1p`/`expm1`) + `GradientBoostingRegressor` (200 trees, `max_depth=5`) | `make`, `model_family`, `year`, `vehicle_age`, `km_driven`, `fuel`, `seller_type`, `transmission`, `owner` | `selling_price` (INR ₹) | `dataset/CAR DETAILS FROM CAR DEKHO.csv` (3,577 deduplicated rows up to 2020; 2,861 train / 716 test) | **Used in live valuation** (`services/valuation_service.py` when `engine="auto"` or `"cardekho_ml"` for known ICE makes), calibrated with comparable market prices and vehicle condition multipliers. |
| `health_classifier.pkl` | `ml/train_models.py` | `RandomForestClassifier` (100 trees, balanced weights) | `age`, `odometer`, `reported_issues`, `service_history`, `fuel_type` | `health_status` (`Healthy`, `Attention`, `Critical`) | 800 synthetic generated vehicles | **Analytical/demo only** (`ml.predict.predict_health_ml()`, `/api/ml/status`). Live vehicle health uses deterministic rules. |
| `resale_regressor.pkl` | `ml/train_models.py` | `GradientBoostingRegressor` (100 trees) | `age`, `odometer`, `reported_issues`, `health_score`, `service_history`, `fuel_type` | `resale_value` (INR ₹) | 800 synthetic generated vehicles | **Analytical/demo only** (`/api/ml/status`). |
| `fuel_efficiency_regressor.pkl` | `ml/train_models.py` | `Ridge` (`alpha=1.0`) | `age`, `odometer`, `reported_issues`, `health_score`, `fuel_type` | `fuel_efficiency` (`km/L` or `km/kWh`) | 800 synthetic generated vehicles | **Analytical/demo only** (synthetic R² ≈ 0.018; live fuel economy uses deterministic arithmetic). |

### Rule-Based Calculations vs. Heuristic Decision Support vs. ML
- **Deterministic Rule-Based Calculations**:
  - **Health Score** (`services/health_service.py`): Starts at `100` and subtracts capped penalties for age (`min(age*3, 30)`), mileage (`min((odometer//10000)*2, 30)`), service history (`0/10/20`), reported issues (`min(issues*10, 40)`), and optional OBD penalties (up to `15`).
  - **Fuel & Trip Cost Arithmetic** (`services/fuel_service.py`, `services/trip_service.py`): Exact `distance / quantity`, `End - Start` odometer/time calculations, and unit-segregated aggregation.
  - **Maintenance Reminders** (`services/maintenance_service.py`): Date and odometer threshold checks (`Overdue` / `Upcoming` / `OK`).
- **Heuristic Decision Support** (`services/decision_service.py`): Evaluates configurable thresholds across health score, reported issues, maintenance-cost-to-resale ratio (`> 30%`), service history, OBD DTCs, fuel economy, and cumulative depreciation to output **Maintain**, **Repair**, **Sell**, or **Insufficient Data** with transparent reasons and confidence levels (`High`, `Medium`, `Low`).
- **ML Retraining & Evaluation Commands**:
  ```powershell
  python ml/train_indian_resale.py   # Retrain CarDekho Indian resale model
  python ml/train_models.py          # Retrain all 3 synthetic demo models + CarDekho model
  python ml/evaluation.py            # Print formal ML audit & predictive-maintenance feasibility report
  ```

---

## 9. REST API Documentation

All endpoints are verified directly against the registered Flask routes:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/dashboard` | Fleet KPIs, health counts, Fleet TCO, non-maintenance expenses, 6-month expense trend, and maintenance category breakdown. |
| `GET` | `/api/vehicles` | List all registered vehicles with health scores and tri-tier valuation fields. |
| `GET` | `/api/vehicles/<int:vehicle_id>` | Detailed JSON representation of a single vehicle. |
| `GET` | `/api/vehicles/catalogue` | Autocomplete make/model suggestions from local vehicle catalog (`?q=&limit=`). |
| `GET` | `/api/vehicles/<int:vehicle_id>/valuation` | Tri-tier valuation JSON (Original Showroom Price, Current Market Price, Estimated Resale Value, depreciation & confidence). |
| `GET` | `/api/maintenance` | List maintenance records (`?vehicle_id=`). |
| `GET` | `/api/dataset/inspect` | Inspect sheets, row counts, and vehicle mapping candidates in `CAR_OS_Dataset_Service_History_VISIBLE.xlsx`. |
| `POST` | `/api/dataset/import` | Execute dry-run preview or live idempotent ingestion of Excel service history records. |
| `GET` | `/api/fuel` | List fuel and EV charging records (`?vehicle_id=`). |
| `GET` | `/api/trips` | List manual odometer trips (`?vehicle_id=&category=`). |
| `GET` | `/api/trips/<int:trip_id>` | Full JSON payload for a single trip including fuel details and `trip_expenses`. |
| `GET` | `/api/trips/analytics` | Trip totals, monthly stats, segregated fuel summary, vehicle-wise comparison, and category comparison (`?vehicle_id=`). |
| `GET` | `/api/ml/status` | Availability, training data type, metrics, and limitations for all ML artifacts. |
| `GET` | `/api/reports` | Vehicle-wise maintenance, fuel, deduplicated expense, TCO, and cost-per-km summaries. |

*(Web UI form endpoints also support `POST` actions for vehicle deletion, recalculation, showroom price updates, maintenance/fuel/expense/trip CRUD, and 3-step OBD CSV import.)*

---

## 10. Testing

Run the complete automated test suite using Python's built-in `unittest` runner (all tests execute against isolated in-memory SQLite databases via `TestingConfig` without modifying `instance/caros.db`):

```powershell
python -m unittest discover -s tests
```

Run individual module suites:
```powershell
python -m unittest tests\test_trips.py
python -m unittest tests\test_expenses.py
python -m unittest tests\test_fuel_and_valuation_fixes.py
python -m unittest tests\test_valuation_system.py
```

**Test coverage across the 13 test files (`tests/`)**:
- **Vehicles & Calculations**: CRUD validation, health score boundaries, and valuation bounds (`test_vehicles.py`, `test_calculations.py`).
- **Trips & Expenses**: Manual odometer/duration validation, `Actual`/`Estimated`/`Unavailable` fuel handling across Petrol/Diesel/CNG/EV/Hybrid, `TripExpense` sync, and TCO anti-double-counting (`test_trips.py`, `test_expenses.py`).
- **Fuel & Valuation Fixes**: Variant-exact showroom lookup, CarDekho powertrain/±3-year filtering, mixed-fleet unit segregation, and `quantity × unit_price` checks (`test_fuel_and_valuation_fixes.py`, `test_valuation_system.py`).
- **OBD, Ingestion & APIs**: Autocomplete, OBD DTC validation, 3-step CSV import idempotency, Excel service history ingestion, demo data reset safety, and JSON API contracts (`test_obd.py`, `test_autocomplete_and_obd_import.py`, `test_dataset_and_lifecycle.py`, `test_demo_data_reset.py`, `test_indian_datasets_integration.py`, `test_ui_and_calculation_improvements.py`, `test_api.py`).

**Last verified run**: `python -m unittest discover -s tests` → **247 tests passed (`OK`)**.

---

## 11. Important Project Limitations

- **No Live OBD-II Hardware / Dongle Interface**: CAR OS does not connect directly to physical ELM327/Bluetooth/CAN adapters; diagnostics rely on manual entry or CSV telemetry uploads, and DTC alerts are advisory only (not a substitute for mechanical inspection).
- **Fuel Estimates Depend on Logged `FuelRecord` History**: Per-trip estimated consumption requires prior `FuelRecord` entries for that vehicle. Without sufficient history, estimates remain `Unavailable`.
- **Resale Valuation Dataset Coverage & Cutoff**: The CarDekho secondary-market dataset (`CAR DETAILS FROM CAR DEKHO.csv`) stops at year **2020** and lacks Electric vehicles and many newer CNG trims. Vehicles outside the ±3-year dataset window or unsupported powertrains return unavailable market comparables and rely on rule-based/EV depreciation benchmarks, while exact showroom pricing is limited to variants present in `data/indian_showroom_prices.csv` unless entered manually by the user.
- **Synthetic Demonstration ML Models**: `health_classifier.pkl`, `resale_regressor.pkl`, and `fuel_efficiency_regressor.pkl` are trained on 800 synthetic vehicles (`ml/train_models.py`) and are exposed solely for ML pipeline demonstration (`R² = 0.018` on the synthetic fuel model).
- **Rule-Based Health & Decision Heuristics**: The `0–100` health score and **Maintain–Repair–Sell** recommendations are transparent heuristic aids using configurable thresholds, not certified mechanical inspections or financial advice.
- **Manual Odometer Trip Scope & Single-User Local Deployment**: Trip Management requires manual odometer and time entry (no GPS route recording), and the application ships without user authentication/multi-tenant access control (intended for local academic/demonstration use via Flask development server).
#   z e r o t o o n e  
 #   C A R - O S - I n t e l l i g e n t - V e h i c l e - D i a g n o s t i c s - a n d - O w n e r s h i p - A n a l y t i c s  
 