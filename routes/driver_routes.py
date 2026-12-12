"""
Driver Details routes: CRUD operations and secure license copy upload/viewing.
"""
import os
import uuid
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename
from models import Driver, Vehicle, db

driver_bp = Blueprint("drivers", __name__)

GENDER_OPTIONS = ["Male", "Female", "Other"]
ALLOWED_LICENSE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "pdf"}
DEFAULT_MAX_LICENSE_BYTES = 5 * 1024 * 1024  # 5 MB


def _get_upload_dir() -> str:
    """Return and ensure the configured directory for storing driver license copies."""
    upload_dir = current_app.config.get("DRIVER_LICENSE_UPLOAD_FOLDER") or os.path.join(
        current_app.instance_path, "uploads", "driver_licenses"
    )
    os.makedirs(upload_dir, exist_ok=True)
    return upload_dir


def _safe_upload_path(upload_dir: str, filename: str):
    """Resolve a stored filename strictly inside upload_dir to prevent traversal."""
    if not filename:
        return None
    base_dir = os.path.realpath(upload_dir)
    candidate = os.path.realpath(os.path.join(base_dir, os.path.basename(filename)))
    if not candidate.startswith(base_dir + os.sep):
        return None
    return candidate


def _delete_license_file(filename: str) -> None:
    """Safely remove an existing license copy file from disk if it exists."""
    if not filename:
        return
    upload_dir = _get_upload_dir()
    path = _safe_upload_path(upload_dir, filename)
    if path and os.path.isfile(path):
        try:
            os.remove(path)
        except OSError:
            pass


def _detect_license_mime(ext: str, header: bytes):
    """Validate file magic bytes match an allowed image or PDF extension."""
    if ext == "png" and header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if ext in {"jpg", "jpeg"} and header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if ext == "webp" and len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp"
    if ext == "pdf" and header.lstrip().startswith(b"%PDF-"):
        return "application/pdf"
    return None


def _validate_and_read_license(file_storage):
    """
    Validate an uploaded license copy file.
    Returns (file_bytes, ext, original_name, mime_type, error_message).
    """
    if not file_storage or not file_storage.filename or not file_storage.filename.strip():
        return None, None, None, None, None

    raw_name = file_storage.filename.strip()
    safe_original = secure_filename(raw_name) or "license"
    if "." not in safe_original:
        return None, None, None, None, "License copy must have a valid file extension (.png, .jpg, .jpeg, .webp, or .pdf)."

    ext = safe_original.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_LICENSE_EXTENSIONS:
        return None, None, None, None, "Unsupported license copy format. Allowed formats: PNG, JPG, JPEG, WEBP, PDF."

    max_bytes = current_app.config.get("MAX_DRIVER_LICENSE_BYTES", DEFAULT_MAX_LICENSE_BYTES)
    stream = file_storage.stream
    try:
        stream.seek(0)
    except (OSError, AttributeError):
        pass

    data = stream.read(max_bytes + 1)
    if not data:
        return None, None, None, None, "Uploaded license copy file is empty."
    if len(data) > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024), 1)
        return None, None, None, None, f"License copy exceeds maximum allowed size of {max_mb:g} MB."

    mime_type = _detect_license_mime(ext, data[:32])
    if not mime_type:
        return None, None, None, None, "License copy content does not match its file extension. Upload a valid PNG, JPG, WEBP, or PDF."

    return data, ext, safe_original, mime_type, None


def _save_license_bytes(data: bytes, ext: str) -> str:
    """Persist validated license bytes under a unique UUID filename and return the filename."""
    upload_dir = _get_upload_dir()
    stored_filename = f"lic_{uuid.uuid4().hex}.{ext}"
    target_path = _safe_upload_path(upload_dir, stored_filename)
    if not target_path:
        raise ValueError("Invalid target path for license upload.")
    with open(target_path, "wb") as f:
        f.write(data)
    return stored_filename


def _parse_driver_form(form_data):
    """Validate and normalize driver profile form inputs."""
    errors = []
    name = (form_data.get("name") or "").strip()
    age_str = (form_data.get("age") or "").strip()
    address = (form_data.get("address") or "").strip()
    gender = (form_data.get("gender") or "").strip()
    vehicle_id_str = (form_data.get("vehicle_id") or "").strip()

    if not name:
        errors.append("Driver name is required.")
    elif len(name) > 150:
        errors.append("Driver name must be 150 characters or fewer.")

    age = None
    if not age_str:
        errors.append("Driver age is required.")
    else:
        try:
            age = int(age_str)
            if age < 18 or age > 100:
                errors.append("Driver age must be between 18 and 100.")
        except ValueError:
            errors.append("Driver age must be a valid whole number.")

    if gender not in GENDER_OPTIONS:
        errors.append("Please select a valid gender (Male, Female, or Other).")

    if not address:
        errors.append("Driver address is required.")
    elif len(address) > 1000:
        errors.append("Driver address must be 1,000 characters or fewer.")

    vehicle_id = None
    if vehicle_id_str:
        try:
            vid = int(vehicle_id_str)
            if not db.session.get(Vehicle, vid):
                errors.append("Selected assigned vehicle was not found.")
            else:
                vehicle_id = vid
        except ValueError:
            errors.append("Invalid assigned vehicle selection.")

    cleaned = {
        "name": name,
        "age": age,
        "address": address,
        "gender": gender,
        "vehicle_id": vehicle_id,
    }
    return cleaned, errors


# ── Page routes ─────────────────────────────────────────────────────────────

@driver_bp.route("/drivers")
def list_drivers():
    search = request.args.get("search", "").strip()
    gender_filter = request.args.get("gender", "").strip()
    license_filter = request.args.get("license_status", "").strip()

    query = Driver.query
    if search:
        like = f"%{search}%"
        query = query.filter(
            db.or_(
                Driver.name.ilike(like),
                Driver.address.ilike(like),
            )
        )
    if gender_filter and gender_filter in GENDER_OPTIONS:
        query = query.filter(Driver.gender == gender_filter)
    if license_filter == "uploaded":
        query = query.filter(Driver.license_copy_filename.isnot(None), Driver.license_copy_filename != "")
    elif license_filter == "missing":
        query = query.filter(db.or_(Driver.license_copy_filename.is_(None), Driver.license_copy_filename == ""))

    drivers = query.order_by(Driver.created_at.desc()).all()

    all_drivers = Driver.query.all()
    total_drivers = len(all_drivers)
    with_license = sum(1 for d in all_drivers if d.has_license_copy)
    missing_license = total_drivers - with_license
    assigned_count = sum(1 for d in all_drivers if d.vehicle_id is not None)

    return render_template(
        "drivers.html",
        drivers=drivers,
        search=search,
        gender_filter=gender_filter,
        license_filter=license_filter,
        gender_options=GENDER_OPTIONS,
        total_drivers=total_drivers,
        with_license=with_license,
        missing_license=missing_license,
        assigned_count=assigned_count,
    )


@driver_bp.route("/drivers/add", methods=["GET", "POST"])
def add_driver():
    vehicles = Vehicle.query.order_by(Vehicle.make, Vehicle.model).all()
    preselected_vehicle_id = request.args.get("vehicle_id", type=int)

    if request.method == "POST":
        cleaned, errors = _parse_driver_form(request.form)
        file_storage = request.files.get("license_copy")
        file_bytes, ext, original_name, mime_type, file_err = _validate_and_read_license(file_storage)
        if file_err:
            errors.append(file_err)

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template(
                "add_driver.html",
                gender_options=GENDER_OPTIONS,
                vehicles=vehicles,
                form_data=request.form,
                return_vehicle_id=preselected_vehicle_id,
            )

        stored_filename = None
        if file_bytes is not None:
            stored_filename = _save_license_bytes(file_bytes, ext)

        driver = Driver(
            name=cleaned["name"],
            age=cleaned["age"],
            address=cleaned["address"],
            gender=cleaned["gender"],
            vehicle_id=cleaned["vehicle_id"],
            license_copy_filename=stored_filename,
            license_copy_original_name=original_name,
            license_copy_mime=mime_type,
        )
        db.session.add(driver)
        try:
            db.session.commit()
            flash(f"Driver '{driver.name}' added successfully!", "success")
            if preselected_vehicle_id is not None and preselected_vehicle_id == driver.vehicle_id:
                return redirect(url_for("vehicles.vehicle_detail", vehicle_id=driver.vehicle_id))
            return redirect(url_for("drivers.driver_detail", driver_id=driver.id))
        except Exception as e:
            db.session.rollback()
            if stored_filename:
                _delete_license_file(stored_filename)
            flash(f"Database error: {str(e)}", "error")

    return render_template(
        "add_driver.html",
        gender_options=GENDER_OPTIONS,
        vehicles=vehicles,
        form_data=request.form if request.method == "POST" else {"vehicle_id": str(preselected_vehicle_id or "")},
        return_vehicle_id=preselected_vehicle_id,
    )


@driver_bp.route("/vehicles/<int:vehicle_id>/drivers/assign", methods=["GET", "POST"])
def assign_driver(vehicle_id):
    vehicle = db.get_or_404(Vehicle, vehicle_id)
    selection = request.form if request.method == "POST" else request.args
    selected_id = selection.get("driver_id", type=int)
    driver = db.get_or_404(Driver, selected_id) if selected_id is not None else None
    if request.method == "POST":
        if driver is None or "previous_vehicle_id" not in request.form:
            abort(400)
        previous_id = request.form.get("previous_vehicle_id", type=int)
        updated = Driver.query.filter_by(id=driver.id, vehicle_id=previous_id).update(
            {Driver.vehicle_id: vehicle.id}
        )
        if not updated:
            db.session.rollback()
            flash("The driver's assignment changed. Review it before continuing.", "error")
            return redirect(url_for("drivers.assign_driver", vehicle_id=vehicle.id, driver_id=driver.id))
        db.session.commit()
        flash(f"{driver.name} assigned to {vehicle.registration_number}.", "success")
        return redirect(url_for("vehicles.vehicle_detail", vehicle_id=vehicle.id))

    candidates = Driver.query.filter(
        db.or_(Driver.vehicle_id.is_(None), Driver.vehicle_id != vehicle.id)
    ).order_by(Driver.name, Driver.id).all()
    return render_template("assign_driver.html", vehicle=vehicle, candidates=candidates, driver=driver)


@driver_bp.post("/vehicles/<int:vehicle_id>/drivers/<int:driver_id>/unassign")
def unassign_driver(vehicle_id, driver_id):
    vehicle = db.get_or_404(Vehicle, vehicle_id)
    updated = Driver.query.filter_by(id=driver_id, vehicle_id=vehicle.id).update({Driver.vehicle_id: None})
    if updated:
        db.session.commit()
        flash("Driver unassigned. Their profile is still available in Driver Details.", "success")
    else:
        flash("That driver is no longer assigned to this car.", "error")
    return redirect(url_for("vehicles.vehicle_detail", vehicle_id=vehicle.id))


@driver_bp.route("/drivers/<int:driver_id>")
def driver_detail(driver_id):
    driver = db.session.get(Driver, driver_id)
    if not driver:
        abort(404)
    return render_template("driver_detail.html", driver=driver)


@driver_bp.route("/drivers/<int:driver_id>/edit", methods=["GET", "POST"])
def edit_driver(driver_id):
    driver = db.session.get(Driver, driver_id)
    if not driver:
        abort(404)
    vehicles = Vehicle.query.order_by(Vehicle.make, Vehicle.model).all()

    if request.method == "POST":
        cleaned, errors = _parse_driver_form(request.form)
        file_storage = request.files.get("license_copy")
        file_bytes, ext, original_name, mime_type, file_err = _validate_and_read_license(file_storage)
        if file_err:
            errors.append(file_err)

        remove_license = request.form.get("remove_license") in ["on", "true", "1"]

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template(
                "edit_driver.html",
                driver=driver,
                gender_options=GENDER_OPTIONS,
                vehicles=vehicles,
                form_data=request.form,
            )

        old_filename = driver.license_copy_filename
        new_filename = None

        if file_bytes is not None:
            new_filename = _save_license_bytes(file_bytes, ext)
            driver.license_copy_filename = new_filename
            driver.license_copy_original_name = original_name
            driver.license_copy_mime = mime_type
        elif remove_license:
            driver.license_copy_filename = None
            driver.license_copy_original_name = None
            driver.license_copy_mime = None

        driver.name = cleaned["name"]
        driver.age = cleaned["age"]
        driver.address = cleaned["address"]
        driver.gender = cleaned["gender"]
        driver.vehicle_id = cleaned["vehicle_id"]

        try:
            db.session.commit()
            if (new_filename or remove_license) and old_filename and old_filename != new_filename:
                _delete_license_file(old_filename)
            flash(f"Driver '{driver.name}' updated successfully!", "success")
            return redirect(url_for("drivers.driver_detail", driver_id=driver.id))
        except Exception as e:
            db.session.rollback()
            if new_filename:
                _delete_license_file(new_filename)
            flash(f"Database error: {str(e)}", "error")

    return render_template(
        "edit_driver.html",
        driver=driver,
        gender_options=GENDER_OPTIONS,
        vehicles=vehicles,
        form_data={},
    )


@driver_bp.route("/drivers/<int:driver_id>/delete", methods=["POST"])
def delete_driver(driver_id):
    driver = db.session.get(Driver, driver_id)
    if not driver:
        abort(404)
    name = driver.name
    old_filename = driver.license_copy_filename
    try:
        db.session.delete(driver)
        db.session.commit()
        if old_filename:
            _delete_license_file(old_filename)
        flash(f"Driver '{name}' deleted successfully.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error deleting driver: {str(e)}", "error")
    return redirect(url_for("drivers.list_drivers"))


@driver_bp.route("/drivers/<int:driver_id>/license")
def view_license(driver_id):
    driver = db.session.get(Driver, driver_id)
    if not driver or not driver.license_copy_filename:
        abort(404)

    upload_dir = _get_upload_dir()
    safe_name = os.path.basename(driver.license_copy_filename)
    full_path = _safe_upload_path(upload_dir, safe_name)
    if not full_path or not os.path.isfile(full_path):
        abort(404)

    as_attachment = request.args.get("download") == "1"
    response = make_response(
        send_from_directory(
            upload_dir,
            safe_name,
            mimetype=driver.license_copy_mime or "application/octet-stream",
            as_attachment=as_attachment,
            download_name=driver.license_copy_original_name or safe_name,
        )
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# ── API routes ──────────────────────────────────────────────────────────────

@driver_bp.route("/api/drivers")
def api_list_drivers():
    drivers = Driver.query.order_by(Driver.created_at.desc()).all()
    return jsonify([d.to_dict() for d in drivers])


@driver_bp.route("/api/drivers/<int:driver_id>")
def api_get_driver(driver_id):
    driver = db.session.get(Driver, driver_id)
    if not driver:
        abort(404)
    return jsonify(driver.to_dict())
