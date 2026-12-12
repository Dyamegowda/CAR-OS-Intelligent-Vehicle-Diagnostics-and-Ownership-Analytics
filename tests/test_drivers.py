"""
Tests for Driver Details CRUD, validation, license copy uploads, and Main sidebar integration.
Uses in-memory SQLite test database and temporary upload directory.
"""
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from models import Driver, Vehicle, db

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 32
PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


class TestDriverDetails(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.app = create_app("testing")
        self.app.config["DRIVER_LICENSE_UPLOAD_FOLDER"] = self.temp_dir.name
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()
            v = Vehicle(
                make="Hyundai",
                model="Creta",
                registration_number="KA01DR1001",
                manufacturing_year=2022,
                odometer_km=18000.0,
                fuel_type="Petrol",
                service_history="Full",
                reported_issues=0,
            )
            db.session.add(v)
            db.session.commit()
            self.vehicle_id = v.id

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
        self.temp_dir.cleanup()

    def test_sidebar_main_has_driver_details_link(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        main_idx = html.find('<div class="nav-section-label">Main</div>')
        intel_idx = html.find('<div class="nav-section-label">Intelligence</div>')
        self.assertNotEqual(main_idx, -1)
        self.assertNotEqual(intel_idx, -1)
        main_section = html[main_idx:intel_idx]
        self.assertIn('href="/drivers"', main_section)
        self.assertIn("Driver Details", main_section)

    def test_add_driver_with_png_license_copy(self):
        resp = self.client.post(
            "/drivers/add",
            data={
                "name": "Rajesh Kumar",
                "age": "34",
                "gender": "Male",
                "address": "42 MG Road, Bengaluru 560001",
                "vehicle_id": str(self.vehicle_id),
                "license_copy": (io.BytesIO(PNG_BYTES), "dl_front.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Rajesh Kumar", resp.data)
        self.assertIn(b"42 MG Road, Bengaluru 560001", resp.data)
        self.assertIn(b"dl_front.png", resp.data)

        with self.app.app_context():
            drv = Driver.query.filter_by(name="Rajesh Kumar").first()
            self.assertIsNotNone(drv)
            self.assertEqual(drv.age, 34)
            self.assertEqual(drv.gender, "Male")
            self.assertEqual(drv.vehicle_id, self.vehicle_id)
            self.assertTrue(drv.has_license_copy)
            self.assertTrue(drv.is_license_image)
            self.assertEqual(drv.license_copy_mime, "image/png")
            stored_path = os.path.join(self.temp_dir.name, drv.license_copy_filename)
            self.assertTrue(os.path.isfile(stored_path))
            drv_id = drv.id

        # Inline preview & download
        resp_inline = self.client.get(f"/drivers/{drv_id}/license")
        self.assertEqual(resp_inline.status_code, 200)
        self.assertEqual(resp_inline.data, PNG_BYTES)
        self.assertEqual(resp_inline.headers.get("X-Content-Type-Options"), "nosniff")
        resp_inline.close()

        resp_dl = self.client.get(f"/drivers/{drv_id}/license?download=1")
        self.assertEqual(resp_dl.status_code, 200)
        self.assertIn("attachment", resp_dl.headers.get("Content-Disposition", ""))
        resp_dl.close()

    def test_add_driver_with_pdf_license_and_without_vehicle(self):
        resp = self.client.post(
            "/drivers/add",
            data={
                "name": "Anita Sharma",
                "age": "29",
                "gender": "Female",
                "address": "15 Park Street, Kolkata",
                "vehicle_id": "",
                "license_copy": (io.BytesIO(PDF_BYTES), "anita_license.pdf"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        with self.app.app_context():
            drv = Driver.query.filter_by(name="Anita Sharma").first()
            self.assertIsNotNone(drv)
            self.assertIsNone(drv.vehicle_id)
            self.assertTrue(drv.is_license_pdf)
            self.assertEqual(drv.license_copy_mime, "application/pdf")

    def test_validation_rejects_invalid_inputs_and_spoofed_files(self):
        # Underage + invalid gender + empty address
        resp = self.client.post(
            "/drivers/add",
            data={
                "name": "",
                "age": "16",
                "gender": "Unknown",
                "address": "",
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Driver name is required", resp.data)
        self.assertIn(b"between 18 and 100", resp.data)
        self.assertIn(b"valid gender", resp.data)
        self.assertIn(b"Driver address is required", resp.data)

        # Unsupported extension
        resp_ext = self.client.post(
            "/drivers/add",
            data={
                "name": "Vikram",
                "age": "30",
                "gender": "Male",
                "address": "Delhi",
                "license_copy": (io.BytesIO(b"hello"), "payload.exe"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertIn(b"Unsupported license copy format", resp_ext.data)

        # Spoofed PNG magic bytes
        resp_spoof = self.client.post(
            "/drivers/add",
            data={
                "name": "Vikram",
                "age": "30",
                "gender": "Male",
                "address": "Delhi",
                "license_copy": (io.BytesIO(b"<script>alert(1)</script>"), "fake.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertIn(b"does not match its file extension", resp_spoof.data)

        # Oversized file
        self.app.config["MAX_DRIVER_LICENSE_BYTES"] = 64
        resp_big = self.client.post(
            "/drivers/add",
            data={
                "name": "Vikram",
                "age": "30",
                "gender": "Male",
                "address": "Delhi",
                "license_copy": (io.BytesIO(PNG_BYTES + b"\x00" * 100), "big.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertIn(b"exceeds maximum allowed size", resp_big.data)

        with self.app.app_context():
            self.assertEqual(Driver.query.count(), 0)

    def test_edit_replace_remove_license_and_delete_driver_cleans_files(self):
        self.client.post(
            "/drivers/add",
            data={
                "name": "Suresh Nair",
                "age": "41",
                "gender": "Male",
                "address": "Kochi, Kerala",
                "license_copy": (io.BytesIO(PNG_BYTES), "old.png"),
            },
            content_type="multipart/form-data",
        )
        with self.app.app_context():
            drv = Driver.query.first()
            drv_id = drv.id
            old_file = os.path.join(self.temp_dir.name, drv.license_copy_filename)
            self.assertTrue(os.path.isfile(old_file))

        # Replace with JPEG
        resp = self.client.post(
            f"/drivers/{drv_id}/edit",
            data={
                "name": "Suresh Nair Updated",
                "age": "42",
                "gender": "Male",
                "address": "Ernakulam, Kerala",
                "license_copy": (io.BytesIO(JPEG_BYTES), "new.jpg"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Suresh Nair Updated", resp.data)
        self.assertFalse(os.path.exists(old_file))

        with self.app.app_context():
            drv = db.session.get(Driver, drv_id)
            self.assertEqual(drv.license_copy_mime, "image/jpeg")
            new_file = os.path.join(self.temp_dir.name, drv.license_copy_filename)
            self.assertTrue(os.path.isfile(new_file))

        # Remove license copy
        self.client.post(
            f"/drivers/{drv_id}/edit",
            data={
                "name": "Suresh Nair Updated",
                "age": "42",
                "gender": "Male",
                "address": "Ernakulam, Kerala",
                "remove_license": "on",
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertFalse(os.path.exists(new_file))
        with self.app.app_context():
            drv = db.session.get(Driver, drv_id)
            self.assertFalse(drv.has_license_copy)

        # Re-upload and then delete driver -> file removed
        self.client.post(
            f"/drivers/{drv_id}/edit",
            data={
                "name": "Suresh Nair Updated",
                "age": "42",
                "gender": "Male",
                "address": "Ernakulam, Kerala",
                "license_copy": (io.BytesIO(PDF_BYTES), "final.pdf"),
            },
            content_type="multipart/form-data",
        )
        with self.app.app_context():
            drv = db.session.get(Driver, drv_id)
            final_file = os.path.join(self.temp_dir.name, drv.license_copy_filename)
            self.assertTrue(os.path.isfile(final_file))

        resp_del = self.client.post(f"/drivers/{drv_id}/delete", follow_redirects=True)
        self.assertEqual(resp_del.status_code, 200)
        self.assertFalse(os.path.exists(final_file))
        with self.app.app_context():
            self.assertEqual(Driver.query.count(), 0)

    def test_search_filter_vehicle_unlink_and_api(self):
        self.client.post(
            "/drivers/add",
            data={
                "name": "Meera Iyer",
                "age": "28",
                "gender": "Female",
                "address": "Chennai, TN",
                "vehicle_id": str(self.vehicle_id),
                "license_copy": (io.BytesIO(PNG_BYTES), "meera.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.client.post(
            "/drivers/add",
            data={
                "name": "Arjun Das",
                "age": "36",
                "gender": "Male",
                "address": "Pune, MH",
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        # Search & filters
        resp_search = self.client.get("/drivers?search=Chennai")
        self.assertIn(b"Meera Iyer", resp_search.data)
        self.assertNotIn(b"Arjun Das", resp_search.data)

        resp_gender = self.client.get("/drivers?gender=Male")
        self.assertIn(b"Arjun Das", resp_gender.data)
        self.assertNotIn(b"Meera Iyer", resp_gender.data)

        resp_missing = self.client.get("/drivers?license_status=missing")
        self.assertIn(b"Arjun Das", resp_missing.data)
        self.assertNotIn(b"Meera Iyer", resp_missing.data)

        # Vehicle detail shows assigned driver
        resp_veh = self.client.get(f"/vehicles/{self.vehicle_id}")
        self.assertIn(b"Meera Iyer", resp_veh.data)

        # API endpoints
        api_list = self.client.get("/api/drivers").get_json()
        self.assertEqual(len(api_list), 2)
        meera_id = next(d["id"] for d in api_list if d["name"] == "Meera Iyer")
        api_one = self.client.get(f"/api/drivers/{meera_id}").get_json()
        self.assertEqual(api_one["name"], "Meera Iyer")
        self.assertTrue(api_one["has_license_copy"])

        # Deleting vehicle preserves driver and clears vehicle_id
        self.client.post(f"/vehicles/{self.vehicle_id}/delete", follow_redirects=True)
        with self.app.app_context():
            meera = db.session.get(Driver, meera_id)
            self.assertIsNotNone(meera)
            self.assertIsNone(meera.vehicle_id)


if __name__ == "__main__":
    unittest.main(verbosity=2)
