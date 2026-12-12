
*The LIVE APP : https://car-os-intelligent-vehicle-diagnost-mu.vercel.app/vehicles *

# CAR OS – Intelligent Vehicle Diagnostics and Ownership Analytics

CAR OS helps vehicle owners and fleet managers answer three questions. **Which vehicles need attention? What does each kilometre cost? Is it time to maintain, repair, or sell?**

Each vehicle has a profile that connects its service history, diagnostic readings, fuel or charging logs, trips, drivers and expenses. CAR OS uses those records to explain health scores, estimate resale value and compare ownership costs in Indian rupees.

[Quick start](#quick-start) · [Demo](#demo) · [Features](#features) · [Core calculations](#core-calculations) · [Assistant](#assistant) · [Architecture](#architecture) · [Machine learning](#machine-learning) · [API](#api) · [Testing](#testing) · [Troubleshooting](#troubleshooting)

## Quick start

Use **Python 3.12**, Git and Windows PowerShell. One Flask process serves the web interface and API. On startup, CAR OS creates the SQLite tables and applies the included schema updates.

### First run from GitHub

```powershell
git clone https://github.com/Dyamegowda/CAR-OS-Intelligent-Vehicle-Diagnostics-and-Ownership-Analytics.git caros
Set-Location .\caros
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
.\.venv312\Scripts\python.exe run.py
```

Open **[http://127.0.0.1:5000](http://127.0.0.1:5000)**. Keep the terminal open while using the app. Press **Ctrl+C** to stop it.

### Returning to an existing installation

From the folder containing `run.py`, run the following command.

```powershell
.\.venv312\Scripts\python.exe run.py
```

To start with your own records, choose **Add Vehicle**, enter the registration number, make, model, year, fuel type and odometer reading, then open the vehicle profile. Add a service record and a fuel or charging log to start tracking costs.

## Demo

> **Data reset warning**
>
> Running `seed_data.py` or the reset script with `--confirm-destructive-cleanup` clears operational records in the selected database. Use a separate demo database. For normal startup, run only `run.py`.

Open a **new PowerShell window** in the project folder. This example creates a uniquely named demo database in `instance/`. The database override applies only to this PowerShell session.

```powershell
$demoName = "demo-$([guid]::NewGuid()).db"
$demoPath = Join-Path (Get-Location).Path "instance\$demoName"
$env:DATABASE_URL = "sqlite:///" + $demoPath.Replace('\', '/')
.\.venv312\Scripts\python.exe -X utf8 scripts/reset_demo_data.py --dry-run
```

Check that the printed target ends with the new demo filename. Continue in the same window to populate it.

```powershell
.\.venv312\Scripts\python.exe -X utf8 seed_data.py
.\.venv312\Scripts\python.exe -X utf8 scripts/seed_trip_demo_data.py
.\.venv312\Scripts\python.exe run.py
```

The baseline contains eight vehicles with service, fuel, expense and diagnostic records. The trip script adds a hybrid vehicle, bringing the demo to **9 vehicles, 20 trips and 28 trip expenses**. It identifies previously seeded trips so repeated runs skip them.

### Five-minute walkthrough

1. Open **Overview** and select a health category to see the matching vehicles.
2. Open a vehicle and choose **Explain score**. Compare the deductions with its odometer, service history and diagnostic readings.
3. Open **Maintenance** and review the date or distance behind a reminder. Log a completed service with the same category and component to update the reminder.
4. Open **Trips**, select a trip and compare fuel cost with tolls and parking. Find the linked charges in **Expenses**.
5. Under **Insights**, compare vehicle costs in **Reports**, review **Valuation**, then open **Maintain-Repair-Sell** to inspect the recommendation and its reasons.

Stop the server and close the demo terminal to return to the default database in a fresh session. To reopen the same demo, reuse its filename in `DATABASE_URL` and run `run.py`.

## Features

| Module | Main functions | Page |
| --- | --- | --- |
| Fleet overview | View vehicle count, average health, expenses, estimated resale value, recent vehicles, service reminders and six months of expense history. Open filtered lists from the dashboard. | `/` or `/dashboard` |
| Vehicle registry | Search by make, model or registration. Filter by fuel type or health. Register vehicles with catalogue suggestions, variant, transmission, service history, reported issues and optional OBD readings. Recalculate scores or update the showroom price. | `/vehicles` |
| Driver management | Add, edit and remove profiles. Assign, transfer or unassign drivers. Review the current assignment before confirming a transfer. Store an optional licence copy. | `/drivers` |
| Maintenance | Log component, category, cost, date, odometer, completion status and next service targets. Review overdue work, upcoming service and model-based budget estimates. | `/maintenance` |
| Service history import | Preview workbook sheets, map records to registered vehicles, check duplicates and optionally create linked expenses. | `/maintenance/import` |
| Fuel and energy | Log distance, quantity, date, unit price and total cost. Compare fuel economy, monthly spending and charging efficiency by powertrain. | `/fuel` |
| Trips | Record routes, odometers, optional times and purpose. Classify personal, business or rental travel. Edit trips, view history, track expenses and optionally update the vehicle odometer. | `/trips`, `/trips/history` |
| Expenses | Record insurance, tax, cleaning, parts, tyres, parking, tolls and other costs. Filter by vehicle, category and dates. Review category totals and linked expenses. | `/expenses` |
| OBD-II diagnostics | Log fault codes and parameter readings, review explanations and import telemetry CSV files with column mapping, validation, duplicate checks and rejected-row reports. | `/diagnostics`, `/diagnostics/import` |
| Vehicle health | Inspect a score out of 100, health status, deductions and available diagnostic evidence. | `/vehicles/<id>` |
| Resale valuation | Compare original showroom price, comparable asking prices and estimated resale value. Inspect depreciation, data coverage and valuation method. | `/valuation` |
| Decision support | Review a Maintain, Repair, Sell or Insufficient Data result with reasons, warnings, thresholds and confidence. | `/decisions` |
| Ownership reports | Compare maintenance, fuel, other expenses, distance, ownership cost and per-kilometre figures by vehicle and date range. | `/reports` |
| CAR OS assistant | Ask about registered vehicles, compare costs, explain a score or fault code, and open prefilled forms for review. | Floating car button on every page |

## Core calculations

### 1. Vehicle health

The [health service](services/health_service.py) starts at 100, subtracts the following penalties and limits the result to 0–100.

| Input | Deduction | Maximum |
| --- | --- | ---: |
| Vehicle age | 3 points per year | 30 |
| Odometer | 2 points per complete 10,000 km | 30 |
| Declared service history | Full 0, partial or unknown 10, none 20 | 20 |
| Reported issues | 10 points per issue | 40 |
| Latest OBD snapshot | 5 per active fault code up to 10, plus 5 each for flagged coolant temperature and low battery voltage | 15 |

**Healthy** is 80–100, **Attention** is 50–79 and **Critical** is below 50. Missing OBD data is displayed separately from a recorded scan with zero fault codes.

For example, a four-year-old vehicle with 40,000 km, full service history, one reported issue and no OBD deductions scores **70/100**. The calculation is `100 − 12 − 8 − 0 − 10 = 70`.

### 2. Maintenance reminders and budgets

The [maintenance service](services/maintenance_service.py) checks the next service date and target odometer independently. An overdue condition takes priority.

| Status | Trigger |
| --- | --- |
| Overdue | The due date has passed or the vehicle has reached its target mileage. |
| Upcoming | Service is due within 30 days or the next 1,000 km. |
| OK | Neither reminder condition applies. |

A newer completed service supersedes older reminders for the same vehicle, category and component. Cancelled records are excluded. The [budget service](services/maintenance_budget_service.py) uses historical maintenance benchmarks to estimate scheduled service costs. These reminders use recorded intervals and rules.

### 3. Fuel, charging and trips

| Powertrain | Quantity | Efficiency |
| --- | --- | --- |
| Petrol, diesel, hybrid | Litres | km/L |
| CNG | Kilograms | km/kg |
| Electric | Kilowatt-hours | km/kWh |

CAR OS keeps units separate when comparing a mixed fleet. It calculates efficiency from total distance divided by total quantity for the relevant fuel type.

- **Trip distance** = ending odometer − starting odometer.
- **Trip duration** = end time − start time when both are supplied.
- **Actual fuel** uses user-entered trip quantity or cost.
- **Estimated fuel** uses the vehicle's historical efficiency and unit price when sufficient data exists.
- **Unavailable** marks missing fuel data when an estimate cannot be calculated.
- **Trip cost** combines the available fuel cost and additional trip expenses. A per-kilometre result requires positive distance.

Example — A vehicle travelled 450 km using 30 L costing ₹3,150. Its recorded efficiency is 15 km/L and its average price is ₹105/L. A 90 km trip would use an estimated 6 L costing ₹630. With ₹120 in tolls, the trip total is **₹750**, or **₹8.33/km**.

### 4. Ownership cost and duplicate prevention

The [report service](services/report_service.py) applies the same calculation to the report page, JSON API and assistant comparisons.

| Metric | Calculation |
| --- | --- |
| Total cost of ownership (TCO) | Service costs + fuel and charging costs + eligible standalone expenses |
| Service and fuel cost/km | (Service costs + fuel and charging costs) ÷ distance from fuel logs |
| TCO/km | Total ownership cost ÷ distance from fuel logs |

A service invoice linked to an expense contributes once. Fuel, Fuel & Energy and Charging ledger categories are excluded from standalone costs because fuel records supply energy spending. Trip tolls, parking, food and other charges sync to the expense ledger. Trip fuel estimates and actual trip fuel entries stay out of fleet TCO to prevent counting the same fuel twice.

**Example** — ₹5,000 service + ₹3,150 fuel + ₹350 parking = **₹8,500 TCO**. Across 450 logged kilometres, TCO is **₹18.89/km**. The expense ledger can show a different gross total because it includes linked entries. When logged distance is zero, the report shows the per-kilometre figure as unavailable.

### 5. Valuation and ownership decisions

The [valuation service](services/valuation_service.py) separates three price concepts.

1. **Original showroom price** comes from the price catalogue or a manual entry.
2. **Market asking price** uses comparable listings when coverage permits.
3. **Estimated resale value** combines the available valuation method with vehicle condition and market evidence. Rule-based depreciation and EV-specific estimates cover unsupported cases.

The [decision service](services/decision_service.py) weighs health, issues, service records, diagnostic flags, fuel economy, depreciation and maintenance spending relative to resale value. A maintenance-to-resale ratio above 30% contributes a sell signal. Several signals determine the final recommendation. The decision thresholds are separate from the dashboard health bands.

Confidence describes the completeness of the underlying records. High confidence requires at least two maintenance records, a fuel record, a positive resale estimate and a recorded health score.

## Assistant

Click or tap the floating car icon. Drag the icon or the chat title to reposition it. Keyboard users can focus the launcher and move it with the arrow keys. The browser tab remembers the launcher position and recent conversation.

| Try asking | Expected response |
| --- | --- |
| “Which vehicles need attention?” | Matching vehicles with links to their profiles. |
| “Explain score” | Health deductions for the selected vehicle. |
| “Show overdue service” | Components, reminder reasons and actions to log service. |
| “Log 30 litres for ₹3,150” | A unit check, calculated price and a fuel form to review. |
| “Log a trip from Tumakuru to Bengaluru” | A trip form with the locations filled in. |
| “Explain P0420” | A fault-code explanation and a link to diagnostics. |
| “Compare costs last month” | A vehicle comparison with a filtered report link. |
| “Should I repair or sell?” | The selected vehicle's recommendation and reasons. |

The assistant uses local intent matching and existing application services. It needs no external AI key. Select a vehicle when prompted, complete missing fields, check the preview and confirm the save. Guided submissions use a unique receipt to prevent duplicate saves from repeated submissions.

## Architecture

```mermaid
flowchart TD
    UI["Browser · Jinja pages, JavaScript and Chart.js"] --> Routes["Flask routes"]
    UI --> Chat["Assistant requests"]
    Chat --> Services["Health, maintenance, trips, costs and decisions"]
    Routes --> Services
    Routes --> ORM["SQLAlchemy models"]
    Services --> ORM
    ORM --> DB[("SQLite")]
    Services --> Value["Resale valuation"]
    Value --> Model["Saved scikit-learn model"]
    Value --> Catalog["Price catalogues and comparable listings"]
    Imports["Excel and OBD CSV files"] --> Preview["Mapping and validation"]
    Preview --> Routes
```

### Technology stack

| Layer | Technologies and responsibilities |
| --- | --- |
| Interface | HTML, Jinja templates, CSS and JavaScript for navigation, forms and the assistant. Chart.js renders analytics. |
| Backend | Python, Flask and Werkzeug handle routes, requests, validation and file uploads. |
| Persistence | Flask-SQLAlchemy and SQLAlchemy manage SQLite records and relationships. |
| Data processing | pandas, NumPy, openpyxl and python-dateutil support data preparation and imports. pypdf supports price extraction. |
| Machine learning | scikit-learn trains the models. Joblib stores and loads the fitted pipelines. |
| Verification | Python unittest and Flask's test client exercise routes and calculations against an in-memory database. |

### Repository map

| Path | Purpose |
| --- | --- |
| [run.py](run.py), [app.py](app.py), [config.py](config.py) | Local launcher, application factory, blueprint registration, database initialization and configuration. |
| [models/vehicle_models.py](models/vehicle_models.py) | Database tables, relationships, computed trip fields and SQLite schema updates. |
| [routes/](routes/) | Vehicle, driver, maintenance, fuel, trip, analytics and assistant endpoints. |
| [services/](services/) | Calculations, decisions, imports, pricing, diagnostic references and reports. |
| [templates/](templates/) and [static/](static/) | Shared layout, module pages, stylesheets, charts and draggable chat interface. |
| [data/](data/) and [dataset/](dataset/) | Price catalogues, diagnostic references, training data, sample telemetry and analysis reports. |
| [ml/](ml/) and [ml/saved_models/](ml/saved_models/) | Training, evaluation, prediction and saved model files. |
| [scripts/](scripts/) | Demo data management, price extraction and valuation checks. |
| [tests/](tests/) | Automated tests covering feature workflows and regressions. |
| [requirements.txt](requirements.txt) | Python dependency versions. |

### Data relationships and configuration

A vehicle is the central record. It links to many service events, fuel logs, expenses, trips, manual diagnostics, OBD snapshots and valuations. A vehicle can have multiple drivers. Each driver has one current vehicle assignment or is unassigned. Each trip can have multiple additional expenses linked to ledger entries.

| Setting or path | Purpose |
| --- | --- |
| `instance/caros.db` | Default local SQLite database. |
| `DATABASE_URL` | Optional database URI override read at startup. |
| `SECRET_KEY` | Flask session key override. The bundled default is for development. |
| `instance/uploads/driver_licenses/` | Local licence uploads. Accepted formats are PNG, JPEG, WebP and PDF, up to 5 MB per file. |
| `ml/saved_models/` | Location of the bundled model artifacts. |

Keep operational databases, licence copies, secret values and virtual environments out of Git. Use synthetic records for public demonstrations.

## Machine learning

The application includes four saved models. The Indian resale model supports valuation for eligible vehicles. The other three models demonstrate supervised learning on synthetic data.

| Task | Algorithm | Data and role |
| --- | --- | --- |
| Indian resale valuation | Gradient Boosting Regressor with a logarithmic target transformation, 200 trees and maximum depth 5 | Historical CarDekho listings. Predicts a price from vehicle and ownership characteristics. |
| Health classification | Random Forest Classifier | Synthetic demonstration. The user-facing health score follows the documented penalty rules. |
| General resale regression | Gradient Boosting Regressor | Synthetic demonstration of price regression. |
| Fuel efficiency regression | Ridge Regression | Synthetic demonstration. The dashboard calculates efficiency from logged distance and quantity. |

The [Indian resale training pipeline](ml/train_indian_resale.py) cleans the data, prepares categorical and numeric inputs, and compares a baseline, Ridge and gradient boosting. See the [model report](dataset/INDIAN_RESALE_MODEL_REPORT.md) for historical evaluation results.

### Optional model commands

The saved models are included. Use these commands only when evaluating or retraining. Training can replace saved artifacts.

```powershell
.\.venv312\Scripts\python.exe -X utf8 -m ml.evaluation
.\.venv312\Scripts\python.exe -X utf8 -m ml.train_indian_resale
.\.venv312\Scripts\python.exe -X utf8 -m ml.train_models
```

### Importing records

- **Excel service history** — Open Maintenance → Import Dataset. Inspect the bundled `CAR_OS_Dataset_Service_History_VISIBLE.xlsx`, map source vehicles, preview the changes and review whether linked expenses should be created before importing.
- **OBD-II telemetry** — Open Diagnostics → Import CSV. Select the vehicle, upload a CSV, check the mapped columns and review accepted, duplicate and rejected rows. Download the error report to correct invalid entries. The importer limits files to 10 MB and 5,000 rows.

## API

All paths are relative to `http://127.0.0.1:5000`. Replace `<id>` with an existing numeric identifier.

| Method | Endpoint | Response or action |
| --- | --- | --- |
| GET | `/api/dashboard` | Fleet totals, health distribution and expense trends. |
| GET | `/api/vehicles`, `/api/vehicles/<id>` | Vehicle list or individual profile. |
| GET | `/api/vehicles/catalogue?q=Swift&limit=5` | Vehicle catalogue suggestions. |
| GET | `/api/vehicles/<id>/valuation` | Prices, comparable coverage and valuation details. |
| GET | `/api/drivers`, `/api/drivers/<id>` | Driver profiles and assignments. |
| GET | `/api/maintenance`, `/api/fuel` | Service and fuel records, optionally filtered by `vehicle_id`. |
| GET | `/api/dataset/inspect` | Workbook contents and vehicle mapping candidates. |
| POST | `/api/dataset/import` | Preview or import service history using `vehicle_mapping`, `dry_run` and `create_expense_records`. Preview is the default. |
| GET | `/api/trips`, `/api/trips/<id>` | Trip list or details and related expenses. |
| GET | `/api/trips/analytics` | Trip totals, categories and vehicle comparisons. |
| GET | `/api/reports` | Ownership totals. Optional filters are `vehicle_id`, `start` and `end` using ISO dates. |
| GET | `/api/ml/status` | Model availability, metrics and limitations. |
| GET | `/api/chat/vehicles` | Vehicle choices and fuel units. |
| POST | `/api/chat` | Interpret a message and return text, choices, actions or a table. |
| POST | `/api/chat/trip-preview` | Validate odometer inputs and preview fuel cost before saving. |

### PowerShell examples

With the server running, open another PowerShell window.

```powershell
$base = "http://127.0.0.1:5000"
Invoke-RestMethod "$base/api/dashboard"
Invoke-RestMethod "$base/api/reports?start=2026-01-01&end=2026-12-31"
$body = @{ message = "Show overdue service" } | ConvertTo-Json
Invoke-RestMethod "$base/api/chat" -Method Post -ContentType "application/json" -Body $body
```

## Testing

Run the full suite or just the assistant tests from the repository root.

```powershell
.\.venv312\Scripts\python.exe -X utf8 -m unittest discover -s tests
.\.venv312\Scripts\python.exe -X utf8 -m unittest discover -s tests -p "test_assistant.py"
```

Coverage includes driver assignments and uploads, vehicle validation, health scoring, valuation, Excel and CSV imports, trip accounting, expense deduplication, mixed energy units, report filters, demo data safeguards and repeated form submissions.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Python cannot find `run.py` | Run `Get-Location` and `Test-Path .\run.py`. Change to the repository root. |
| `py -3.12` is unavailable | Install Python 3.12 with the Windows launcher or use the full path to a Python 3.12 executable to create the environment. |
| The environment points to a missing Python installation | Create a fresh virtual environment with Python 3.12 and install the dependencies from `requirements.txt`. |
| A module is missing | Run `.\.venv312\Scripts\python.exe -m pip install -r requirements.txt` from the project root. |
| Port 5000 is occupied | Stop the previous server with Ctrl+C, or run `.\.venv312\Scripts\python.exe -m flask --app run:app run --port 5001` and open port 5001. |
| Dashboard is empty | Register a vehicle or use the isolated demo. Check which database the current terminal selects. |
| Charts are blank | Check access to the Chart.js CDN and refresh the page. |
| scikit-learn reports `InconsistentVersionWarning` | The bundled resale estimator was saved with 1.9.1 and the requirements pin 1.5.2. To use a model built with your installed version, back up the saved artifact, run `.\.venv312\Scripts\python.exe -X utf8 -m ml.train_indian_resale`, then restart the app. |
| Trip cost or cost/km is unavailable | Check the odometer difference, fuel history and actual fuel inputs. |
| Market comparisons are missing | Check the model, year and fuel type against the historical dataset's coverage. |

## Scope and limitations

- CAR OS is a local, single-user development application. It has no account login or per-user access controls.
- Trips rely on manual odometer entries. OBD data comes from manual snapshots and uploaded files. Live GPS and hardware streaming are outside the current implementation.
- CarDekho coverage ends with model year 2020. Newer vehicles and electric models may have limited or missing comparable listings. The displayed prices are estimates.
- Health scores, reminders and ownership recommendations depend on the completeness of the records. A qualified mechanic should assess reported faults before repair decisions.
- The assistant supports a defined set of local commands. Rephrase unsupported requests using the examples above.
