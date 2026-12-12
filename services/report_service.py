"""Shared vehicle totals for reports, chat and JSON clients."""
from sqlalchemy import case, func
from models import db, Vehicle, MaintenanceRecord, ExpenseRecord, FuelRecord


def vehicle_totals(vehicle_id=None, start=None, end=None):
    def grouped(day, *metrics):
        key = day.class_.vehicle_id
        query = db.session.query(key, *metrics)
        if vehicle_id:
            query = query.filter(key == vehicle_id)
        if start:
            query = query.filter(day >= start)
        if end:
            query = query.filter(day <= end)
        return {row[0]: row[1:] for row in query.group_by(key)}

    service = grouped(MaintenanceRecord.service_date, func.count(), func.sum(MaintenanceRecord.cost))
    fuel = grouped(FuelRecord.date, func.count(), func.sum(FuelRecord.cost), func.sum(FuelRecord.distance_km))
    linked = ExpenseRecord.linked_maintenance_id.isnot(None)
    energy = ExpenseRecord.category.in_(["Fuel", "Fuel & Energy", "Charging"])
    amount = ExpenseRecord.amount
    expenses = grouped(ExpenseRecord.date, func.sum(amount),
                       func.sum(case((linked, amount), else_=0)),
                       func.sum(case((linked | energy, 0), else_=amount)))
    vehicles = Vehicle.query.filter_by(id=vehicle_id) if vehicle_id else Vehicle.query
    for v in vehicles.order_by(Vehicle.registration_number):
        count, maintenance = service.get(v.id, (0, 0))
        fills, energy_cost, distance = fuel.get(v.id, (0, 0, 0))
        gross, included, other = expenses.get(v.id, (0, 0, 0))
        total = maintenance + energy_cost + other
        yield v, dict(
            vehicle_id=v.id, registration_number=v.registration_number, make=v.make, model=v.model,
            maint_count=count, total_maint_cost=maintenance, fuel_records_count=fills,
            total_fuel_cost=energy_cost, total_expenses=other, gross_expenses=gross,
            linked_maint_expenses=included, total_tco=total, total_distance_km=round(distance, 1),
            cost_per_km=round((maintenance + energy_cost) / distance, 2) if distance > 0 else None,
            tco_per_km=round(total / distance, 2) if distance > 0 else None,
        )
