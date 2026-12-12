"""Local CAR OS assistant. All writes go through the standard form routes."""
import math
import re
from datetime import date, timedelta
from urllib.parse import urlencode

from flask import Blueprint, abort, request
from sqlalchemy.exc import IntegrityError

from models import db, Vehicle, Driver, Trip, MaintenanceRecord, DiagnosticRecord, FuelRecord
from services.decision_service import generate_decision
from services.fuel_service import FUEL_UNIT_MAP, aggregate_fuel_records
from services.health_service import calculate_health_score
from services.maintenance_service import get_upcoming_maintenance
from services.obd_service import explain_dtc
from services.report_service import vehicle_totals
from services.trip_service import calculate_trip_fuel_details

assistant_bp = Blueprint("assistant", __name__)


class FormReceipt(db.Model):
    """The existing route commits the receipt and its record in one transaction."""
    token = db.Column(db.String(36), primary_key=True)


@assistant_bp.before_app_request
def reserve_submission():
    if request.method != "POST" or request.endpoint not in {
        "vehicles.add_vehicle", "maintenance.add_maintenance", "fuel.add_fuel",
        "analytics.add_expense", "analytics.add_diagnostic", "trips.add_trip",
        "trips.add_trip_expense", "drivers.add_driver", "drivers.assign_driver",
    }:
        return
    token = request.form.get("_submission")
    if token:
        if not re.fullmatch(r"[a-f0-9-]{36}", token):
            abort(400)
        db.session.add(FormReceipt(token=token))
        try:
            db.session.flush()
        except IntegrityError:
            db.session.rollback()
            abort(409, "Already saved. Refresh the list to see the record.")


def action(label, url, **fields):
    return dict(label=label, url=url, fields=fields)


def reply(message, *actions):
    return dict(message=message, actions=list(actions))


def money(value):
    return f"₹{value:,.2f}" if value is not None else "unavailable"


def label(v):
    return f"{v.registration_number} · {v.make} {v.model}"


@assistant_bp.get("/api/chat/vehicles")
def choices():
    return [dict(id=v.id, label=label(v), unit=FUEL_UNIT_MAP.get(v.fuel_type, "L"))
            for v in Vehicle.query.order_by(Vehicle.registration_number)]


@assistant_bp.post("/api/chat/trip-preview")
def preview():
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400)
    try:
        v = db.get_or_404(Vehicle, int(data["vehicle_id"]))
        start = float(data["start_odometer"])
        end = float(data["end_odometer"])
        qty = float(data.get("actual_fuel_consumed") or 0)
        cost = float(data.get("actual_fuel_cost") or 0)
        if end < start or any(x < 0 or not math.isfinite(x) for x in (start, end, qty, cost)):
            raise ValueError
    except (KeyError, TypeError, ValueError, OverflowError):
        return {"message": "Check the vehicle, odometer readings and fuel amounts."}, 400
    distance = round(end - start, 2)
    details = calculate_trip_fuel_details(v, distance, qty or None, cost or None)
    fuel = details["actual_fuel_cost"] or details["estimated_fuel_cost"]
    source = "Actual" if cost else "Estimated" if fuel is not None else "Unavailable"
    return dict(message=f"{distance:g} km · {source} fuel cost {money(fuel)}", fuel=fuel)


def reports(query, v):
    today = date.today()
    first = today.replace(day=1)
    start = end = None
    if "last month" in query:
        end = first - timedelta(days=1)
        start = end.replace(day=1)
    elif "this month" in query:
        start, end = first, today
    elif "today" in query:
        start = end = today
    dates = re.findall(r"\b\d{4}-\d\d-\d\d\b", query)
    if dates:
        try:
            start, end = date.fromisoformat(dates[0]), date.fromisoformat(dates[-1])
            if start > end:
                raise ValueError
        except ValueError:
            return reply("Use dates in YYYY-MM-DD order, earliest first.")
    params = {"vehicle_id": v.id} if v else {}
    if start:
        params.update(start=start, end=end)
    rows = [[car.registration_number, money(row["total_tco"]), money(row["tco_per_km"])]
            for car, row in vehicle_totals(**params)]
    period = f"{start} to {end}" if start else "All dates"
    result = reply(f"{period} · Ownership cost per km uses fuel and charging log distances.",
                   action("Full report", "/reports?" + urlencode(params)))
    result["table"] = [["Vehicle", "Total", "Per km"], *rows]
    return result


def reminders(query, v):
    records = MaintenanceRecord.query
    if v:
        records = records.filter_by(vehicle_id=v.id)
    grouped = {}
    for record in records.options(db.joinedload(MaintenanceRecord.vehicle)):
        grouped.setdefault(record.vehicle, []).append(record)
    lines, actions = [], []
    for car, history in grouped.items():
        for item in get_upcoming_maintenance(car.id, history, car.odometer_km):
            if "overdue" in query and item["status"] != "Overdue":
                continue
            component = item["component"]
            lines.append(f"{car.registration_number} · {component} · {item['status']}\n" +
                         ", ".join(item["reasons"]))
            actions.append(action(f"Log {component} · {car.registration_number}", "/maintenance/add",
                                  vehicle_id=car.id, component_name=component,
                                  service_category=item["category"], status="Completed"))
    url = "/maintenance?due=1" + (f"&vehicle_id={v.id}" if v else "")
    return reply(f"{len(lines)} matching reminders\n" + "\n".join(lines[:6]),
                 *actions[:6], action("Service records", url),
                 action("Log service", "/maintenance/add", vehicle_id=v.id if v else ""))


def trip_choices(query, v, amount, category, adding):
    trips = Trip.query
    if v:
        trips = trips.filter_by(vehicle_id=v.id)
    if "today" in query:
        trips = trips.filter_by(trip_date=date.today())
    items = trips.order_by(Trip.trip_date.desc(), Trip.id.desc()).limit(8).all()
    if adding and items:
        return reply("Choose the trip to review the expense.", *[
            action(f"#{t.id} · {t.trip_date} · {t.start_location} → {t.destination}",
                   f"/trips/{t.id}", amount=amount, category=category or "Other") for t in items])
    lines = [f"#{t.id} · {t.trip_date} · {t.start_location} → {t.destination}\n"
             f"{t.distance_km:g} km · {money(t.total_trip_cost)} total · Fuel {t.fuel_data_source}"
             for t in items]
    return reply("\n".join(lines) or "No matching trips.",
                 *[action(f"Trip #{t.id}", f"/trips/{t.id}") for t in items],
                 action("Log trip", "/trips/add", vehicle_id=v.id if v else ""))


def health(v):
    info = calculate_health_score(v.manufacturing_year, v.odometer_km, v.service_history,
                                  v.reported_issues, obd_record=v.latest_obd)
    penalties = [f"{key.removesuffix('_penalty').title()} −{value:g}"
                 for key, value in info["breakdown"].items() if key.endswith("_penalty") and value]
    return reply(f"{label(v)}\n{info['score_label']} · {info['status']}\n" +
                 (", ".join(penalties) or "No deductions."),
                 action("Vehicle details", f"/vehicles/{v.id}"),
                 action("Maintenance", f"/maintenance?vehicle_id={v.id}"))


def diagnose(v, code):
    url = "/diagnostics" + (f"?vehicle_id={v.id}" if v else "")
    when = ""
    if v and not code:
        manual = v.diagnostic_records.filter(DiagnosticRecord.dtc_code != "").order_by(
            DiagnosticRecord.date.desc(), DiagnosticRecord.id.desc()).first()
        obd = v.latest_obd
        if obd and obd.dtc_list and (not manual or obd.timestamp.date() >= manual.date):
            code, when = obd.dtc_list[0], str(obd.timestamp.date())
        elif manual:
            code, when = manual.dtc_code, str(manual.date)
    return reply(f"{when} {code} · {explain_dtc(code)['explanation']}" if code else
                 "No code selected. Choose a vehicle or enter a code such as P0420.",
                 action("Diagnostics", url), action("Import CSV", "/diagnostics/import"))


@assistant_bp.post("/api/chat")
def chat():
    data = request.get_json()
    if not isinstance(data, dict) or not isinstance(data.get("message"), str):
        abort(400)
    raw = data["message"].strip()
    if not 0 < len(raw) <= 500:
        abort(400)
    q = raw.casefold()
    vehicles = Vehicle.query.order_by(Vehicle.registration_number).all()
    selected = data.get("vehicle_id")
    v = next((car for car in vehicles if str(car.id) == str(selected)), None)
    if selected and not v:
        return reply("That vehicle is unavailable. Refresh the page and choose another.")
    adding = bool(re.search(r"\b(add|record|log|register|create|enter|paid|spent|new)\b", q))
    if adding and re.search(r"\b(vehicle|car|(?:19|20)\d\d)\b", q) and not re.search(
            r"driver|service|trip|expense|fuel|diagnostic|parking|toll", q):
        fields = {}
        match = re.search(r"\b((?:19|20)\d\d)\s+(.+?)\s+(diesel|petrol|electric|hybrid|cng)\b", raw, re.I)
        if match:
            year, model, fuel = match.groups()
            fields.update(manufacturing_year=year, model=model, fuel_type=fuel.upper() if fuel.lower() == "cng" else fuel.title())
        return reply("Check the model and fill in the make, registration and odometer.",
                     action("Register vehicle", "/vehicles/add", **fields))
    if not vehicles and not ("import" in q or "driver" in q or "diagnos" in q or "obd" in q):
        return reply("Register a vehicle to get started.", action("Register vehicle", "/vehicles/add"))
    if not data.get("resolved"):
        matches = [car for car in vehicles if car.registration_number.casefold() in q]
        if not matches:
            matches = [car for car in vehicles if car.model and re.search(
                r"\b" + re.escape(car.model.casefold()) + r"\b", q)]
        if len(matches) > 1:
            return dict(message="Which vehicle?", choices=[dict(id=c.id, label=label(c)) for c in matches])
        if matches:
            v = matches[0]
    if re.search(r"\b(fleet|all vehicles|my cars)\b", q):
        v = None
    result = respond(raw, q, v, vehicles, adding)
    result["vehicle_id"] = v.id if v else ""
    return result


def respond(raw, q, v, vehicles, adding):
    vid = v.id if v else ""
    code_match = re.search(r"\b[pcbu][0-9a-f]{4}\b", q)
    code = code_match.group().upper() if code_match else ""
    if "import" in q:
        return reply("Review the file before importing.", action("OBD CSV", "/diagnostics/import"),
                     action("Service history", "/maintenance/import"))
    if re.search(r"\b(assign|transfer)\b", q):
        if not v:
            return dict(message="Choose the target vehicle.", choices=[dict(id=c.id, label=label(c)) for c in vehicles])
        url = f"/vehicles/{vid}/drivers/assign"
        drivers = [d for d in Driver.query if re.search(r"\b"+re.escape(d.name.casefold())+r"\b", q)]
        return reply(f"Review the assignment to {label(v)}.", *[
            action(f"{d.name} #{d.id} · {d.vehicle.registration_number if d.vehicle else 'Unassigned'}",
                   f"{url}?driver_id={d.id}") for d in drivers], action("Choose driver", url))
    if "driver" in q:
        drivers = v.drivers if v else Driver.query
        names = [f"{d.name} · {d.vehicle.registration_number if d.vehicle else 'Unassigned'}" for d in drivers.limit(10)]
        return reply("\n".join(names) or "No drivers found.", action("Drivers", "/drivers"),
                     action("Add driver", "/drivers/add", vehicle_id=vid))
    amount_match = re.search(r"(?:₹|rs\.?|inr|for|paid|spent)\s*(\d[\d,]*(?:\.\d+)?)", q)
    amount = amount_match[1].replace(",", "") if amount_match else ""
    category = next((c for c in ("Parking", "Toll", "Food") if c.lower() in q), "")
    if "trip" in q:
        if adding and not (category or "expense" in q):
            route = re.search(r"\bfrom (.+?) to (.+)", raw.rstrip(".!?"), re.I)
            fields = dict(start_location=route[1], destination=route[2]) if route else {}
            return reply("Enter both odometer readings to preview distance and cost.",
                         action("Log trip", "/trips/add", vehicle_id=vid, **fields))
        return trip_choices(q, v, amount, category, adding)
    if "diagnos" in q or "obd" in q or "fault" in q or code or "dtc" in q:
        if adding:
            return reply("Review the date and code.", action("Log diagnostic", "/diagnostics/add", vehicle_id=vid, dtc_code=code))
        return diagnose(v, code)
    if re.search(r"service|maintenance|overdue|what changed|due soon|what needs attention", q):
        if adding:
            return reply("Enter the component and next service interval.",
                         action("Log service", "/maintenance/add", vehicle_id=vid, cost=amount))
        return reminders(q, v)
    quantity = re.search(r"(\d+(?:\.\d+)?)\s*(litres?|liters?|l|kg|kwh)\b", q)
    if quantity or re.search(r"fuel|charg|petrol|diesel|mileage", q):
        if adding:
            if not v:
                return dict(message="Choose a vehicle to check the unit.", choices=[dict(id=c.id, label=label(c)) for c in vehicles])
            unit = FUEL_UNIT_MAP.get(v.fuel_type, "L")
            qty = quantity[1] if quantity else ""
            if quantity and not quantity[2].startswith(unit.lower()):
                return reply(f"{label(v)} uses {unit}. Check the vehicle and quantity.")
            price = round(float(amount)/float(qty), 2) if amount and qty and float(qty)>0 else None
            return reply(f"{label(v)} · {money(price)} per {unit}" if price else f"Enter the quantity in {unit}.",
                         action("Log fuel or charge", "/fuel/add", vehicle_id=vid, quantity=qty, cost=amount))
        records = v.fuel_records if v else FuelRecord.query
        stats = aggregate_fuel_records(records)
        lines = [f"{kind} · {row['total_quantity']:g} {row['quantity_unit']} · "
                 f"{money(row['total_cost'])} · {row['average_efficiency'] or 'Unavailable'} {row['unit']}"
                 for kind, row in stats["by_fuel_type"].items()]
        return reply("\n".join(lines) or "No fuel or charging records.",
                     action("Fuel and energy", f"/fuel?vehicle_id={vid}"),
                     action("Log fuel", "/fuel/add", vehicle_id=vid))
    if adding and ("expense" in q or category or amount):
        kind = "Parking & Tolls" if category in ("Parking", "Toll") else "Other"
        return reply("Check the expense category and date.", action("Add expense", "/expenses/add", vehicle_id=vid, amount=amount, category=kind))
    if re.search(r"report|compare|cost|tco|spent|expense|spending", q):
        result = reports(q, v)
        result["actions"].append(action("Expense ledger", f"/expenses?vehicle_id={vid}"))
        return result
    if re.search(r"recommend|repair|sell|maintain|decision|worth|resale|valuat|price", q):
        if not v:
            return dict(message="Choose a vehicle.", choices=[dict(id=c.id, label=label(c)) for c in vehicles])
        if re.search(r"recommend|repair|sell|maintain|decision", q):
            result = generate_decision(v, v.maintenance_records, v.expense_records, v.fuel_records)
            return reply(result["recommendation"] + "\n" + "\n".join(result["reasons"]),
                         action("Decision details", f"/decisions/{vid}"), action("Records", f"/vehicles/{vid}"))
        return reply(f"{label(v)} · {v.manufacturing_year} · {v.odometer_km:g} km · {v.health_status}\n"
                     f"Showroom {money(v.original_showroom_price)}\nMarket {money(v.current_market_price)}\n"
                     f"Estimated resale {money(v.estimated_resale_value)}", action("Valuation details", f"/vehicles/{vid}"))
    if re.search(r"health|attention|critical|score|vehicle|dashboard", q):
        if v:
            return health(v)
        cars = [c for c in vehicles if "attention" not in q or c.health_status in ("Attention", "Critical")]
        if "critical" in q:
            cars = [c for c in cars if c.health_status == "Critical"]
        return reply(f"{len(cars)} matching vehicles. Select a vehicle to explain its score.",
                     *[action(f"{label(c)} · {c.health_status} · {c.reported_issues} issues", f"/vehicles/{c.id}") for c in cars[:8]],
                     action("Vehicle registry", "/vehicles"))
    return reply("Try “Show overdue service”, “Compare cost per km last month” or “Log a trip from Tumakuru to Bengaluru”.",
                 action("Register vehicle", "/vehicles/add"), action("Dashboard", "/"))
