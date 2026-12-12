import unittest
from datetime import date, timedelta
from uuid import uuid4

from app import create_app
from models import db, Vehicle, Driver, MaintenanceRecord, FuelRecord


class AssistantTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.client = self.app.test_client()
        with self.app.app_context():
            for number, fuel in enumerate(["Petrol", "Electric", "CNG"], 1):
                db.session.add(Vehicle(make="Test", model="Swift", fuel_type=fuel,
                                       manufacturing_year=2022, odometer_km=100,
                                       registration_number=f"KA01AB000{number}"))
            db.session.commit()

    def ask(self, message, vehicle_id=1):
        result = self.client.post("/api/chat", json=dict(message=message, vehicle_id=vehicle_id))
        self.assertEqual(result.status_code, 200)
        return result.json

    def test_ambiguity_and_units(self):
        self.assertEqual(len(self.ask("Swift score")["choices"]), 3)
        self.assertIn("105.00", self.ask("Log 30 litres for ₹3,150")["message"])
        for vid, unit in [(2, "kWh"), (3, "kg")]:
            answer = self.ask("Log 20 litres", vid)
            self.assertIn(unit, answer["message"])
            self.assertFalse(answer["actions"])
        with self.app.app_context():
            for _ in range(2):
                db.session.add(Driver(name="Ravi", age=25, gender="Male", address="City"))
            db.session.commit()
        self.assertEqual(len(self.ask("Assign Ravi")["actions"]), 3)

    def test_complete_service_and_retry(self):
        today = date.today()
        with self.app.app_context():
            db.session.add(MaintenanceRecord(vehicle_id=1, service_date=today-timedelta(days=30),
                                             next_service_date=today-timedelta(days=1),
                                             component_name="Pads", service_category="Brakes"))
            db.session.commit()
        draft = self.ask("Overdue service")["actions"][0]
        fields = dict(draft["fields"], service_date=today.isoformat(), cost="550", _submission=str(uuid4()))
        self.assertEqual(self.client.post(draft["url"], data=fields).status_code, 302)
        self.assertEqual(self.client.post(draft["url"], data=fields).status_code, 409)
        self.assertIn("0 matching", self.ask("What changed?")["message"])
        self.assertEqual(self.client.get("/api/reports?vehicle_id=1").json[0]["total_tco"], 550)
        self.assertIn("550.00", self.ask("Compare costs today")["table"][1][1])

    def test_trip_preview_and_report(self):
        url = "/api/chat/trip-preview"
        values = dict(vehicle_id=1, start_odometer=100, end_odometer=120)
        self.assertIsNone(self.client.post(url, json=values).json["fuel"])
        with self.app.app_context():
            db.session.add(FuelRecord(vehicle_id=1, fuel_type="Petrol", date=date(2025, 1, 1),
                                      quantity=10, distance_km=100, cost=1000))
            db.session.commit()
        self.assertEqual(self.client.post(url, json=values).json["fuel"], 200)
        values["end_odometer"] = 50
        self.assertEqual(self.client.post(url, json=values).status_code, 400)
        self.assertEqual(self.client.get("/api/reports?start=2025-02-01").json[0]["total_tco"], 0)
        self.assertIn("10.00", self.ask("Compare costs 2025-01-01 to 2025-01-31")["table"][1][2])

    def test_fuel_links_and_fleet_units(self):
        for vid, unit in enumerate(["L", "kWh", "kg"], 1):
            draft = self.ask(f"Log 10 {unit} for ₹500", vid)["actions"][0]
            fields = dict(draft["fields"], date="2025-01-01", distance_km="120", _submission=str(uuid4()))
            response = self.client.post(draft["url"], data=fields)
            self.assertEqual(response.status_code, 302)
            self.assertIn("#record-", response.location)
            page, anchor = response.location.split("#")
            self.assertIn(f'id="{anchor}"', self.client.get(page).get_data(as_text=True))
        summary = self.ask("Fleet fuel logs")["message"]
        for unit in ["km/L", "km/kWh", "km/kg"]:
            self.assertIn(unit, summary)

    def test_pages_and_prompts(self):
        for path in ["/", "/reports", "/maintenance?due=1", "/trips/add", "/fuel/add", "/vehicles/1"]:
            self.assertIn(b'id="car-chat"', self.client.get(path).data)
        for text in ["Explain score", "Show maintenance", "Resale", "Explain recommendation",
                     "P0420", "Add driver", "Add expense", "Add diagnostic", "Log trip",
                     "Import CSV", "Fuel logs", "Add a 2021 Swift Diesel", "Overdue service"]:
            with self.subTest(text=text):
                self.assertTrue(self.ask(text)["actions"])
