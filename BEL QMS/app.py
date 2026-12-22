"""
BEL Quality Management System (QMS) — 100% Offline Flask Backend
SBU: Quality Management
Departments: New Radar Hanger, PCB Assembly, Transmitter Hanger, Fabrication

Runs on 0.0.0.0:5000 for local LAN access with zero external dependencies.
"""

from __future__ import annotations

import hmac
import os
import re
import secrets
import socket
import sqlite3
import ssl
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (
    Flask,
    Response,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.middleware.proxy_fix import ProxyFix

from export_utils import build_csv_bytes, build_xlsx_bytes
from generate_cert import CERTS_DIR, SERVER_CERT_PATH, SERVER_KEY_PATH, generate_certs
from init_db import DB_PATH, init_db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SECRET_KEY_PATH = os.path.join(BASE_DIR, ".secret_key")

SBU_NAME = "Quality Management"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

HTTP_ONLY_MODE = os.environ.get("BEL_QMS_HTTP_ONLY", "").strip().lower() in ("1", "true", "yes")
SSL_CERT_PATH = os.environ.get("BEL_QMS_SSL_CERT", SERVER_CERT_PATH)
SSL_KEY_PATH = os.environ.get("BEL_QMS_SSL_KEY", SERVER_KEY_PATH)
BEHIND_PROXY = os.environ.get("BEL_QMS_BEHIND_PROXY", "").strip().lower() in ("1", "true", "yes")
HTTPS_ACTIVE = not HTTP_ONLY_MODE


def _load_or_create_secret_key() -> str:
    env_key = os.environ.get("BEL_QMS_SECRET_KEY")
    if env_key:
        return env_key
    if os.path.exists(SECRET_KEY_PATH):
        try:
            with open(SECRET_KEY_PATH, "r", encoding="utf-8") as fh:
                key = fh.read().strip()
                if len(key) >= 32:
                    return key
        except OSError:
            pass
    key = secrets.token_hex(32)
    try:
        with open(SECRET_KEY_PATH, "w", encoding="utf-8") as fh:
            fh.write(key)
    except OSError:
        pass
    return key


app = Flask(__name__)
if BEHIND_PROXY:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

app.config.update(
    SECRET_KEY=_load_or_create_secret_key(),
    SESSION_COOKIE_NAME="bel_qms_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=HTTPS_ACTIVE,  # Cookies restricted to HTTPS when TLS is enabled
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    JSON_SORT_KEYS=False,
)


# ---------------------------------------------------------------------------
# Module definitions (strict allowlist for tables, columns, enums, and search)
# ---------------------------------------------------------------------------
MODULES = {
    "tsr": {
        "table": "tsr_records",
        "label": "Test Summary Report (TSR)",
        "date_col": "test_date",
        "order_by": "m.test_date DESC, m.id DESC",
        "search_cols": ["report_no", "product_name", "serial_or_batch", "vendor_name", "tested_by", "remarks"],
        "fields": [
            ("report_no", "str", True, None),
            ("type", "enum", True, ("Inhouse", "Subcontract")),
            ("product_name", "str", True, None),
            ("serial_or_batch", "str", False, None),
            ("test_date", "date", True, None),
            ("vendor_name", "str", False, None),
            ("result", "enum", True, ("Pass", "Fail", "Conditional Pass", "Pending")),
            ("tested_by", "str", False, None),
            ("remarks", "str", False, None),
        ],
        "export_headers": [
            "ID", "Department", "Report No", "Type", "Product Name", "Serial / Batch",
            "Test Date", "Vendor / Bay", "Result", "Tested By", "Remarks",
        ],
        "export_cols": [
            "id", "department_name", "report_no", "type", "product_name", "serial_or_batch",
            "test_date", "vendor_name", "result", "tested_by", "remarks",
        ],
    },
    "air": {
        "table": "air_records",
        "label": "Acceptance Inspection Report (AIR)",
        "date_col": "inspection_date",
        "order_by": "m.inspection_date DESC, m.id DESC",
        "search_cols": ["air_no", "item_name", "po_number", "supplier_name", "inspector_name", "remarks"],
        "fields": [
            ("air_no", "str", True, None),
            ("item_name", "str", True, None),
            ("po_number", "str", False, None),
            ("supplier_name", "str", False, None),
            ("inspection_date", "date", True, None),
            ("lot_qty", "int", True, None),
            ("accepted_qty", "int", True, None),
            ("rejected_qty", "int", True, None),
            ("status", "enum", True, ("Accepted", "Rejected", "Partially Accepted", "Pending")),
            ("inspector_name", "str", False, None),
            ("remarks", "str", False, None),
        ],
        "export_headers": [
            "ID", "Department", "AIR No", "Item Name", "PO Number", "Supplier",
            "Inspection Date", "Lot Qty", "Accepted Qty", "Rejected Qty", "Status",
            "Inspector", "Remarks",
        ],
        "export_cols": [
            "id", "department_name", "air_no", "item_name", "po_number", "supplier_name",
            "inspection_date", "lot_qty", "accepted_qty", "rejected_qty", "status",
            "inspector_name", "remarks",
        ],
    },
    "inspected": {
        "table": "inspected_items",
        "label": "No. of Inspected Items",
        "date_col": "record_date",
        "order_by": "m.record_date DESC, m.id DESC",
        "search_cols": ["item_category", "part_number", "rejection_reason", "inspector_name", "remarks"],
        "fields": [
            ("record_date", "date", True, None),
            ("item_category", "str", True, None),
            ("part_number", "str", False, None),
            ("qty_inspected", "int", True, None),
            ("qty_accepted", "int", True, None),
            ("qty_rejected", "int", True, None),
            ("rejection_reason", "str", False, None),
            ("inspector_name", "str", False, None),
            ("remarks", "str", False, None),
        ],
        "export_headers": [
            "ID", "Department", "Record Date", "Item Category", "Part Number",
            "Qty Inspected", "Qty Accepted", "Qty Rejected", "Rejection Reason",
            "Inspector", "Remarks",
        ],
        "export_cols": [
            "id", "department_name", "record_date", "item_category", "part_number",
            "qty_inspected", "qty_accepted", "qty_rejected", "rejection_reason",
            "inspector_name", "remarks",
        ],
    },
    "customer_offerings": {
        "table": "customer_offerings",
        "label": "Customer Offering",
        "date_col": "offering_date",
        "order_by": "m.offering_date DESC, m.id DESC",
        "search_cols": ["offering_no", "customer_name", "product_or_system", "representative_name", "remarks"],
        "fields": [
            ("offering_no", "str", True, None),
            ("customer_name", "str", True, None),
            ("product_or_system", "str", True, None),
            ("offering_date", "date", True, None),
            ("qty_offered", "int", True, None),
            ("qty_cleared", "int", True, None),
            ("clearance_status", "enum", True, ("Cleared", "Pending", "Observations", "Deferred")),
            ("representative_name", "str", False, None),
            ("remarks", "str", False, None),
        ],
        "export_headers": [
            "ID", "Department", "Offering No", "Customer Name", "Product / System",
            "Offering Date", "Qty Offered", "Qty Cleared", "Clearance Status",
            "Representative", "Remarks",
        ],
        "export_cols": [
            "id", "department_name", "offering_no", "customer_name", "product_or_system",
            "offering_date", "qty_offered", "qty_cleared", "clearance_status",
            "representative_name", "remarks",
        ],
    },
    "audits": {
        "table": "audits",
        "label": "Audits",
        "date_col": "audit_date",
        "order_by": "m.audit_date DESC, m.id DESC",
        "search_cols": ["audit_no", "audit_standard", "auditor_name", "findings", "action_taken"],
        "fields": [
            ("audit_no", "str", True, None),
            ("audit_type", "enum", True, ("Internal", "External")),
            ("audit_standard", "str", False, None),
            ("audit_date", "date", True, None),
            ("auditor_name", "str", True, None),
            ("findings", "str", True, None),
            ("severity", "enum", True, ("Major", "Minor", "Observation", "Compliant")),
            ("action_taken", "str", False, None),
            ("target_date", "date", False, None),
            ("status", "enum", True, ("Open", "In Progress", "Closed")),
        ],
        "export_headers": [
            "ID", "Department", "Audit No", "Audit Type", "Standard", "Audit Date",
            "Auditor", "Findings", "Severity", "Action Taken", "Target Date", "Status",
        ],
        "export_cols": [
            "id", "department_name", "audit_no", "audit_type", "audit_standard", "audit_date",
            "auditor_name", "findings", "severity", "action_taken", "target_date", "status",
        ],
    },
    "trainings": {
        "table": "trainings",
        "label": "Trainings",
        "date_col": "training_date",
        "order_by": "m.training_date DESC, m.id DESC",
        "search_cols": ["topic", "trainer", "training_type", "location", "remarks"],
        "fields": [
            ("topic", "str", True, None),
            ("trainer", "str", True, None),
            ("training_type", "enum", True, ("Technical", "Quality Standards", "Safety", "Process/SOP", "Soft Skills")),
            ("attendees_count", "int", True, None),
            ("training_date", "date", True, None),
            ("duration_hours", "float_pos", True, None),
            ("location", "str", False, None),
            ("effectiveness_status", "enum", True, ("Completed", "Scheduled", "Evaluated")),
            ("remarks", "str", False, None),
        ],
        "export_headers": [
            "ID", "Department", "Topic", "Trainer", "Category", "Attendees",
            "Training Date", "Duration (Hrs)", "Location", "Status", "Remarks",
        ],
        "export_cols": [
            "id", "department_name", "topic", "trainer", "training_type", "attendees_count",
            "training_date", "duration_hours", "location", "effectiveness_status", "remarks",
        ],
    },
}


# ---------------------------------------------------------------------------
# Database Connection & Security Headers
# ---------------------------------------------------------------------------
def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(DB_PATH, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        conn.execute("PRAGMA journal_mode = WAL;")
        g.db = conn
    return g.db


@app.teardown_appcontext
def close_db(_error=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def ensure_csrf_token() -> str:
    tok = session.get("csrf_token")
    if not tok:
        tok = secrets.token_urlsafe(24)
        session["csrf_token"] = tok
    return tok


@app.after_request
def add_security_headers(response: Response) -> Response:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.is_secure:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    # Strict offline CSP: blocks every external domain, CDN, font, or beacon
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'; "
        "form-action 'self'"
    )
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


# ---------------------------------------------------------------------------
# Auth & RBAC Helpers
# ---------------------------------------------------------------------------
def _load_current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    db = get_db()
    row = db.execute(
        """
        SELECT u.id, u.username, u.full_name, u.role, u.department_id, u.email, u.is_active,
               d.name AS department_name, d.code AS department_code, d.sbu AS sbu_name
        FROM users u
        LEFT JOIN departments d ON d.id = u.department_id
        WHERE u.id = ? AND u.is_active = 1
        """,
        (uid,),
    ).fetchone()
    if not row:
        session.clear()
        return None
    return dict(row)


def _is_api_request() -> bool:
    return request.path.startswith("/api/")


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _load_current_user()
        if not user:
            if _is_api_request():
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("login_page"))
        g.user = user
        return fn(*args, **kwargs)
    return wrapper


def hod_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if g.user["role"] != "HOD" or g.user["department_id"] is not None:
            if _is_api_request():
                return jsonify({"error": "Forbidden: HOD SBU access required."}), 403
            return render_template(
                "error.html",
                code=403,
                title="Access Restricted",
                message="You are logged in as a Department User. Only the HOD (Quality Management SBU) may view the cross-department dashboard.",
                back_url=url_for("department_dashboard"),
            ), 403
        return fn(*args, **kwargs)
    return wrapper


def dept_user_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if g.user["role"] != "DEPT_USER" or g.user["department_id"] is None:
            if _is_api_request():
                return jsonify({"error": "Forbidden: Only department users can modify department records."}), 403
            return redirect(url_for("hod_dashboard"))
        return fn(*args, **kwargs)
    return wrapper


def csrf_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        expected = session.get("csrf_token", "")
        provided = (
            request.headers.get("X-CSRF-Token")
            or (request.get_json(silent=True) or {}).get("csrf_token")
            or request.form.get("csrf_token", "")
        )
        if not expected or not provided or not hmac.compare_digest(expected, str(provided)):
            return jsonify({"error": "Invalid or missing CSRF token."}), 403
        return fn(*args, **kwargs)
    return wrapper


def _parse_date(val: str | None) -> str | None:
    if not val:
        return None
    s = str(val).strip()
    if not DATE_RE.match(s):
        return None
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return s
    except ValueError:
        return None


def _resolve_department_scope(user: dict) -> int | None:
    """
    CORE RBAC ENFORCER:
    - DEPT_USER: ALWAYS locked to user['department_id']. Any client param is IGNORED.
    - HOD: returns optional validated ?department_id= filter, or None (all 4 departments).
    """
    if user["role"] == "DEPT_USER":
        return int(user["department_id"])

    raw = request.args.get("department_id", "").strip()
    if not raw or raw.lower() == "all":
        return None
    try:
        dept_id = int(raw)
    except ValueError:
        return None
    db = get_db()
    exists = db.execute("SELECT id FROM departments WHERE id = ?", (dept_id,)).fetchone()
    return dept_id if exists else -1  # -1 yields empty result instead of leaking data


def _validate_payload(module_key: str, data: dict) -> tuple[dict | None, str | None]:
    meta = MODULES[module_key]
    cleaned: dict = {}

    for field_name, ftype, required, choices in meta["fields"]:
        raw = data.get(field_name)
        if raw is None or (isinstance(raw, str) and raw.strip() == ""):
            if required:
                return None, f"Field '{field_name.replace('_', ' ').title()}' is required."
            cleaned[field_name] = None
            continue

        if ftype == "str":
            val = str(raw).strip()
            if len(val) > 1000:
                return None, f"Field '{field_name}' exceeds maximum length (1000)."
            cleaned[field_name] = val
        elif ftype == "enum":
            val = str(raw).strip()
            if val not in choices:
                return None, f"Invalid value '{val}' for '{field_name}'. Allowed: {', '.join(choices)}."
            cleaned[field_name] = val
        elif ftype == "date":
            parsed = _parse_date(str(raw))
            if not parsed:
                return None, f"Invalid date for '{field_name}'. Use YYYY-MM-DD."
            cleaned[field_name] = parsed
        elif ftype == "int":
            try:
                val = int(raw)
            except (TypeError, ValueError):
                return None, f"Field '{field_name}' must be a whole number."
            if val < 0:
                return None, f"Field '{field_name}' cannot be negative."
            cleaned[field_name] = val
        elif ftype == "float_pos":
            try:
                val = float(raw)
            except (TypeError, ValueError):
                return None, f"Field '{field_name}' must be a number."
            if val <= 0:
                return None, f"Field '{field_name}' must be greater than zero."
            cleaned[field_name] = round(val, 2)

    # Cross-field domain checks
    if module_key == "air":
        if cleaned["accepted_qty"] + cleaned["rejected_qty"] > cleaned["lot_qty"]:
            return None, "Accepted + Rejected quantity cannot exceed Lot Qty."
    elif module_key == "inspected":
        if cleaned["qty_accepted"] + cleaned["qty_rejected"] > cleaned["qty_inspected"]:
            return None, "Qty Accepted + Qty Rejected cannot exceed Qty Inspected."
    elif module_key == "customer_offerings":
        if cleaned["qty_cleared"] > cleaned["qty_offered"]:
            return None, "Qty Cleared cannot exceed Qty Offered."

    return cleaned, None


def _build_list_query(module_key: str, user: dict) -> tuple[str, list]:
    meta = MODULES[module_key]
    table = meta["table"]
    date_col = meta["date_col"]

    where_clauses: list[str] = []
    params: list = []

    dept_scope = _resolve_department_scope(user)
    if dept_scope is not None:
        where_clauses.append("m.department_id = ?")
        params.append(dept_scope)

    date_from = _parse_date(request.args.get("date_from"))
    if date_from:
        where_clauses.append(f"m.{date_col} >= ?")
        params.append(date_from)

    date_to = _parse_date(request.args.get("date_to"))
    if date_to:
        where_clauses.append(f"m.{date_col} <= ?")
        params.append(date_to)

    # Module-specific filters
    if module_key == "tsr":
        tsr_type = request.args.get("type", "").strip()
        if tsr_type in ("Inhouse", "Subcontract"):
            where_clauses.append("m.type = ?")
            params.append(tsr_type)
        result_filter = request.args.get("result", "").strip()
        if result_filter in ("Pass", "Fail", "Conditional Pass", "Pending"):
            where_clauses.append("m.result = ?")
            params.append(result_filter)
    elif module_key == "air":
        status_filter = request.args.get("status", "").strip()
        if status_filter in ("Accepted", "Rejected", "Partially Accepted", "Pending"):
            where_clauses.append("m.status = ?")
            params.append(status_filter)
    elif module_key == "customer_offerings":
        status_filter = request.args.get("clearance_status", "").strip()
        if status_filter in ("Cleared", "Pending", "Observations", "Deferred"):
            where_clauses.append("m.clearance_status = ?")
            params.append(status_filter)
    elif module_key == "audits":
        atype = request.args.get("audit_type", "").strip()
        if atype in ("Internal", "External"):
            where_clauses.append("m.audit_type = ?")
            params.append(atype)
        status_filter = request.args.get("status", "").strip()
        if status_filter in ("Open", "In Progress", "Closed"):
            where_clauses.append("m.status = ?")
            params.append(status_filter)
    elif module_key == "trainings":
        ttype = request.args.get("training_type", "").strip()
        if ttype in ("Technical", "Quality Standards", "Safety", "Process/SOP", "Soft Skills"):
            where_clauses.append("m.training_type = ?")
            params.append(ttype)

    search = request.args.get("search", "").strip()
    if search:
        like = f"%{search}%"
        or_parts = [f"COALESCE(m.{c}, '') LIKE ?" for c in meta["search_cols"]]
        or_parts.append("d.name LIKE ?")
        where_clauses.append("(" + " OR ".join(or_parts) + ")")
        params.extend([like] * (len(meta["search_cols"]) + 1))

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    sql = (
        f"SELECT m.*, d.name AS department_name, d.code AS department_code "
        f"FROM {table} m "
        f"JOIN departments d ON d.id = m.department_id "
        f"{where_sql} "
        f"ORDER BY {meta['order_by']}"
    )
    return sql, params


def _date_clause(col: str, date_from: str | None, date_to: str | None) -> tuple[str, list]:
    clauses = []
    params = []
    if date_from:
        clauses.append(f"{col} >= ?")
        params.append(date_from)
    if date_to:
        clauses.append(f"{col} <= ?")
        params.append(date_to)
    return (" AND " + " AND ".join(clauses)) if clauses else "", params


def _compute_dept_kpis(db: sqlite3.Connection, dept_id: int, date_from: str | None, date_to: str | None) -> dict:
    tsr_dc, tsr_dp = _date_clause("test_date", date_from, date_to)
    tsr_row = db.execute(
        f"""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN type = 'Inhouse' THEN 1 ELSE 0 END) AS inhouse,
            SUM(CASE WHEN type = 'Subcontract' THEN 1 ELSE 0 END) AS subcontract,
            SUM(CASE WHEN result = 'Pass' THEN 1 ELSE 0 END) AS passed,
            SUM(CASE WHEN result = 'Fail' THEN 1 ELSE 0 END) AS failed,
            SUM(CASE WHEN result = 'Pending' THEN 1 ELSE 0 END) AS pending
        FROM tsr_records
        WHERE department_id = ?{tsr_dc}
        """,
        [dept_id, *tsr_dp],
    ).fetchone()

    air_dc, air_dp = _date_clause("inspection_date", date_from, date_to)
    air_row = db.execute(
        f"""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(lot_qty), 0) AS lot_qty,
            COALESCE(SUM(accepted_qty), 0) AS accepted_qty,
            COALESCE(SUM(rejected_qty), 0) AS rejected_qty,
            SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END) AS accepted_count,
            SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending_count
        FROM air_records
        WHERE department_id = ?{air_dc}
        """,
        [dept_id, *air_dp],
    ).fetchone()

    insp_dc, insp_dp = _date_clause("record_date", date_from, date_to)
    insp_row = db.execute(
        f"""
        SELECT
            COUNT(*) AS entries,
            COALESCE(SUM(qty_inspected), 0) AS inspected,
            COALESCE(SUM(qty_accepted), 0) AS accepted,
            COALESCE(SUM(qty_rejected), 0) AS rejected
        FROM inspected_items
        WHERE department_id = ?{insp_dc}
        """,
        [dept_id, *insp_dp],
    ).fetchone()

    cust_dc, cust_dp = _date_clause("offering_date", date_from, date_to)
    cust_row = db.execute(
        f"""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(qty_offered), 0) AS qty_offered,
            COALESCE(SUM(qty_cleared), 0) AS qty_cleared,
            SUM(CASE WHEN clearance_status = 'Cleared' THEN 1 ELSE 0 END) AS cleared,
            SUM(CASE WHEN clearance_status = 'Pending' THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN clearance_status = 'Observations' THEN 1 ELSE 0 END) AS observations,
            SUM(CASE WHEN clearance_status = 'Deferred' THEN 1 ELSE 0 END) AS deferred
        FROM customer_offerings
        WHERE department_id = ?{cust_dc}
        """,
        [dept_id, *cust_dp],
    ).fetchone()

    aud_dc, aud_dp = _date_clause("audit_date", date_from, date_to)
    aud_row = db.execute(
        f"""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN audit_type = 'Internal' THEN 1 ELSE 0 END) AS internal_count,
            SUM(CASE WHEN audit_type = 'External' THEN 1 ELSE 0 END) AS external_count,
            SUM(CASE WHEN status = 'Open' THEN 1 ELSE 0 END) AS open_count,
            SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress_count,
            SUM(CASE WHEN status = 'Closed' THEN 1 ELSE 0 END) AS closed_count
        FROM audits
        WHERE department_id = ?{aud_dc}
        """,
        [dept_id, *aud_dp],
    ).fetchone()

    trn_dc, trn_dp = _date_clause("training_date", date_from, date_to)
    trn_row = db.execute(
        f"""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(attendees_count), 0) AS attendees,
            COALESCE(SUM(duration_hours), 0) AS hours
        FROM trainings
        WHERE department_id = ?{trn_dc}
        """,
        [dept_id, *trn_dp],
    ).fetchone()

    insp_total = insp_row["inspected"] or 0
    insp_acc = insp_row["accepted"] or 0
    acceptance_rate = round((insp_acc / insp_total) * 100, 1) if insp_total > 0 else 0.0

    tsr_total = tsr_row["total"] or 0
    tsr_passed = tsr_row["passed"] or 0
    tsr_pass_rate = round((tsr_passed / tsr_total) * 100, 1) if tsr_total > 0 else 0.0

    return {
        "tsr": {
            "total": tsr_total,
            "inhouse": tsr_row["inhouse"] or 0,
            "subcontract": tsr_row["subcontract"] or 0,
            "passed": tsr_passed,
            "failed": tsr_row["failed"] or 0,
            "pending": tsr_row["pending"] or 0,
            "pass_rate": tsr_pass_rate,
        },
        "air": {
            "total": air_row["total"] or 0,
            "lot_qty": air_row["lot_qty"] or 0,
            "accepted_qty": air_row["accepted_qty"] or 0,
            "rejected_qty": air_row["rejected_qty"] or 0,
            "accepted_count": air_row["accepted_count"] or 0,
            "pending_count": air_row["pending_count"] or 0,
        },
        "inspected": {
            "entries": insp_row["entries"] or 0,
            "qty_inspected": insp_total,
            "qty_accepted": insp_acc,
            "qty_rejected": insp_row["rejected"] or 0,
            "acceptance_rate": acceptance_rate,
        },
        "customer_offerings": {
            "total": cust_row["total"] or 0,
            "qty_offered": cust_row["qty_offered"] or 0,
            "qty_cleared": cust_row["qty_cleared"] or 0,
            "cleared": cust_row["cleared"] or 0,
            "pending": cust_row["pending"] or 0,
            "observations": cust_row["observations"] or 0,
            "deferred": cust_row["deferred"] or 0,
        },
        "audits": {
            "total": aud_row["total"] or 0,
            "internal": aud_row["internal_count"] or 0,
            "external": aud_row["external_count"] or 0,
            "open": aud_row["open_count"] or 0,
            "in_progress": aud_row["in_progress_count"] or 0,
            "closed": aud_row["closed_count"] or 0,
        },
        "trainings": {
            "total": trn_row["total"] or 0,
            "attendees": trn_row["attendees"] or 0,
            "hours": round(float(trn_row["hours"] or 0), 1),
        },
    }


def _last_n_months(n: int = 6) -> list[str]:
    today = date.today()
    months = []
    for i in range(n - 1, -1, -1):
        y = today.year
        m = today.month - i
        while m <= 0:
            m += 12
            y -= 1
        months.append(f"{y:04d}-{m:02d}")
    return months


def _month_label(ym: str) -> str:
    try:
        return datetime.strptime(ym, "%Y-%m").strftime("%b %y")
    except ValueError:
        return ym


# ---------------------------------------------------------------------------
# Page Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    user = _load_current_user()
    if not user:
        return redirect(url_for("login_page"))
    if user["role"] == "HOD":
        return redirect(url_for("hod_dashboard"))
    return redirect(url_for("department_dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login_page():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user, err = _authenticate(username, password)
        if err:
            return render_template("login.html", error=err, sbu_name=SBU_NAME, csrf_token=ensure_csrf_token()), 401
        if user["role"] == "HOD":
            return redirect(url_for("hod_dashboard"))
        return redirect(url_for("department_dashboard"))

    user = _load_current_user()
    if user:
        return redirect(url_for("hod_dashboard" if user["role"] == "HOD" else "department_dashboard"))
    return render_template("login.html", sbu_name=SBU_NAME, csrf_token=ensure_csrf_token())


def _authenticate(username: str, password: str) -> tuple[dict | None, str | None]:
    if not username or not password:
        return None, "Please enter both username and password."
    db = get_db()
    row = db.execute(
        """
        SELECT u.id, u.username, u.full_name, u.password_hash, u.role, u.department_id, u.is_active,
               d.name AS department_name, d.code AS department_code
        FROM users u
        LEFT JOIN departments d ON d.id = u.department_id
        WHERE u.username = ?
        """,
        (username,),
    ).fetchone()
    if not row or not row["is_active"] or not check_password_hash(row["password_hash"], password):
        return None, "Invalid username or password."

    session.clear()
    session.permanent = True
    session["user_id"] = row["id"]
    session["role"] = row["role"]
    session["department_id"] = row["department_id"]
    ensure_csrf_token()
    return {
        "id": row["id"],
        "username": row["username"],
        "full_name": row["full_name"],
        "role": row["role"],
        "department_id": row["department_id"],
        "department_name": row["department_name"],
        "department_code": row["department_code"],
    }, None


@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    return redirect(url_for("login_page"))


@app.route("/department")
@dept_user_required
def department_dashboard():
    return render_template(
        "dept_dashboard.html",
        user=g.user,
        sbu_name=SBU_NAME,
        csrf_token=ensure_csrf_token(),
        today_iso=date.today().isoformat(),
    )


@app.route("/hod")
@hod_required
def hod_dashboard():
    db = get_db()
    departments = [
        dict(r)
        for r in db.execute("SELECT id, code, name, sbu, description FROM departments ORDER BY id").fetchall()
    ]
    return render_template(
        "hod_dashboard.html",
        user=g.user,
        departments=departments,
        sbu_name=SBU_NAME,
        csrf_token=ensure_csrf_token(),
        today_iso=date.today().isoformat(),
    )


# ---------------------------------------------------------------------------
# Auth & Account REST APIs
# ---------------------------------------------------------------------------
@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    user, err = _authenticate((data.get("username") or "").strip(), data.get("password") or "")
    if err:
        return jsonify({"error": err}), 401
    return jsonify({
        "user": user,
        "csrf_token": session["csrf_token"],
        "redirect": url_for("hod_dashboard" if user["role"] == "HOD" else "department_dashboard"),
    })


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True, "redirect": url_for("login_page")})


@app.route("/api/me", methods=["GET"])
@login_required
def api_me():
    return jsonify({"user": g.user, "sbu": SBU_NAME, "csrf_token": ensure_csrf_token()})


@app.route("/api/departments", methods=["GET"])
@login_required
def api_departments():
    db = get_db()
    if g.user["role"] == "HOD":
        rows = db.execute("SELECT id, code, name, sbu, description FROM departments ORDER BY id").fetchall()
    else:
        rows = db.execute(
            "SELECT id, code, name, sbu, description FROM departments WHERE id = ?",
            (g.user["department_id"],),
        ).fetchall()
    return jsonify({"departments": [dict(r) for r in rows]})


@app.route("/api/change-password", methods=["POST"])
@login_required
@csrf_required
def api_change_password():
    data = request.get_json(silent=True) or {}
    current_pw = data.get("current_password") or ""
    new_pw = data.get("new_password") or ""
    if len(new_pw) < 8:
        return jsonify({"error": "New password must be at least 8 characters long."}), 400
    db = get_db()
    row = db.execute("SELECT password_hash FROM users WHERE id = ?", (g.user["id"],)).fetchone()
    if not row or not check_password_hash(row["password_hash"], current_pw):
        return jsonify({"error": "Current password is incorrect."}), 400
    new_hash = generate_password_hash(new_pw, method="pbkdf2:sha256", salt_length=16)
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, g.user["id"]))
    db.commit()
    return jsonify({"ok": True, "message": "Password updated successfully."})


# ---------------------------------------------------------------------------
# Generic Strict-RBAC CRUD REST APIs for all 6 Modules
# ---------------------------------------------------------------------------
@app.route("/api/modules/<module_key>", methods=["GET"])
@login_required
def api_list_records(module_key: str):
    if module_key not in MODULES:
        return jsonify({"error": f"Unknown module '{module_key}'."}), 404
    sql, params = _build_list_query(module_key, g.user)
    db = get_db()
    rows = db.execute(sql, params).fetchall()
    return jsonify({
        "module": module_key,
        "label": MODULES[module_key]["label"],
        "count": len(rows),
        "records": [dict(r) for r in rows],
    })


@app.route("/api/modules/<module_key>/<int:record_id>", methods=["GET"])
@login_required
def api_get_record(module_key: str, record_id: int):
    if module_key not in MODULES:
        return jsonify({"error": f"Unknown module '{module_key}'."}), 404
    table = MODULES[module_key]["table"]
    db = get_db()
    if g.user["role"] == "DEPT_USER":
        row = db.execute(
            f"""
            SELECT m.*, d.name AS department_name, d.code AS department_code
            FROM {table} m
            JOIN departments d ON d.id = m.department_id
            WHERE m.id = ? AND m.department_id = ?
            """,
            (record_id, g.user["department_id"]),
        ).fetchone()
    else:
        row = db.execute(
            f"""
            SELECT m.*, d.name AS department_name, d.code AS department_code
            FROM {table} m
            JOIN departments d ON d.id = m.department_id
            WHERE m.id = ?
            """,
            (record_id,),
        ).fetchone()
    if not row:
        return jsonify({"error": "Record not found."}), 404
    return jsonify({"record": dict(row)})


@app.route("/api/modules/<module_key>", methods=["POST"])
@dept_user_required
@csrf_required
def api_create_record(module_key: str):
    if module_key not in MODULES:
        return jsonify({"error": f"Unknown module '{module_key}'."}), 404
    payload = request.get_json(silent=True) or {}
    # Server strictly assigns department_id from authenticated session; any client department_id is ignored
    cleaned, err = _validate_payload(module_key, payload)
    if err:
        return jsonify({"error": err}), 400

    table = MODULES[module_key]["table"]
    cols = ["department_id", *cleaned.keys(), "created_by"]
    placeholders = ", ".join(["?"] * len(cols))
    values = [g.user["department_id"], *cleaned.values(), g.user["id"]]

    db = get_db()
    cur = db.execute(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})",
        values,
    )
    db.commit()
    new_row = db.execute(
        f"""
        SELECT m.*, d.name AS department_name, d.code AS department_code
        FROM {table} m
        JOIN departments d ON d.id = m.department_id
        WHERE m.id = ? AND m.department_id = ?
        """,
        (cur.lastrowid, g.user["department_id"]),
    ).fetchone()
    return jsonify({"ok": True, "record": dict(new_row)}), 201


@app.route("/api/modules/<module_key>/<int:record_id>", methods=["PUT"])
@dept_user_required
@csrf_required
def api_update_record(module_key: str, record_id: int):
    if module_key not in MODULES:
        return jsonify({"error": f"Unknown module '{module_key}'."}), 404
    table = MODULES[module_key]["table"]
    db = get_db()

    # Ownership check BEFORE update
    existing = db.execute(
        f"SELECT id FROM {table} WHERE id = ? AND department_id = ?",
        (record_id, g.user["department_id"]),
    ).fetchone()
    if not existing:
        return jsonify({"error": "Record not found in your department."}), 404

    payload = request.get_json(silent=True) or {}
    cleaned, err = _validate_payload(module_key, payload)
    if err:
        return jsonify({"error": err}), 400

    set_clause = ", ".join([f"{k} = ?" for k in cleaned.keys()]) + ", updated_at = CURRENT_TIMESTAMP"
    values = [*cleaned.values(), record_id, g.user["department_id"]]
    db.execute(
        f"UPDATE {table} SET {set_clause} WHERE id = ? AND department_id = ?",
        values,
    )
    db.commit()
    updated = db.execute(
        f"""
        SELECT m.*, d.name AS department_name, d.code AS department_code
        FROM {table} m
        JOIN departments d ON d.id = m.department_id
        WHERE m.id = ? AND m.department_id = ?
        """,
        (record_id, g.user["department_id"]),
    ).fetchone()
    return jsonify({"ok": True, "record": dict(updated)})


@app.route("/api/modules/<module_key>/<int:record_id>", methods=["DELETE"])
@dept_user_required
@csrf_required
def api_delete_record(module_key: str, record_id: int):
    if module_key not in MODULES:
        return jsonify({"error": f"Unknown module '{module_key}'."}), 404
    table = MODULES[module_key]["table"]
    db = get_db()
    cur = db.execute(
        f"DELETE FROM {table} WHERE id = ? AND department_id = ?",
        (record_id, g.user["department_id"]),
    )
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "Record not found in your department."}), 404
    return jsonify({"ok": True, "deleted_id": record_id})


# ---------------------------------------------------------------------------
# Dashboard Summary & Chart APIs
# ---------------------------------------------------------------------------
@app.route("/api/dashboard/dept-summary", methods=["GET"])
@dept_user_required
def api_dept_summary():
    db = get_db()
    dept_id = int(g.user["department_id"])  # Strictly locked
    date_from = _parse_date(request.args.get("date_from"))
    date_to = _parse_date(request.args.get("date_to"))

    kpis = _compute_dept_kpis(db, dept_id, date_from, date_to)

    # Monthly inspected items trend (last 6 months or matching date window)
    months = _last_n_months(6)
    dc, dp = _date_clause("record_date", date_from, date_to)
    rows = db.execute(
        f"""
        SELECT strftime('%Y-%m', record_date) AS ym,
               COALESCE(SUM(qty_inspected), 0) AS inspected,
               COALESCE(SUM(qty_accepted), 0) AS accepted,
               COALESCE(SUM(qty_rejected), 0) AS rejected
        FROM inspected_items
        WHERE department_id = ?{dc}
        GROUP BY ym
        ORDER BY ym
        """,
        [dept_id, *dp],
    ).fetchall()
    row_map = {r["ym"]: dict(r) for r in rows}
    if date_from or date_to:
        active_months = sorted(row_map.keys())
    else:
        active_months = months

    trend = [
        {
            "ym": ym,
            "label": _month_label(ym),
            "inspected": row_map.get(ym, {}).get("inspected", 0),
            "accepted": row_map.get(ym, {}).get("accepted", 0),
            "rejected": row_map.get(ym, {}).get("rejected", 0),
        }
        for ym in active_months
    ]

    return jsonify({
        "department": {
            "id": dept_id,
            "name": g.user["department_name"],
            "code": g.user["department_code"],
            "sbu": SBU_NAME,
        },
        "kpis": kpis,
        "monthly_inspected": trend,
    })


@app.route("/api/dashboard/hod-summary", methods=["GET"])
@hod_required
def api_hod_summary():
    db = get_db()
    dept_scope = _resolve_department_scope(g.user)
    date_from = _parse_date(request.args.get("date_from"))
    date_to = _parse_date(request.args.get("date_to"))

    all_depts = [
        dict(r)
        for r in db.execute("SELECT id, code, name, sbu, description FROM departments ORDER BY id").fetchall()
    ]

    # Department KPI cards (all 4 always computed; filtered flag tells UI which is focused)
    dept_cards = []
    totals = {
        "tsr_total": 0, "tsr_inhouse": 0, "tsr_subcontract": 0, "tsr_passed": 0,
        "air_total": 0, "air_lot_qty": 0,
        "inspected": 0, "accepted": 0, "rejected": 0,
        "co_total": 0, "co_cleared": 0, "co_pending": 0, "co_observations": 0, "co_deferred": 0,
        "audits_total": 0, "audits_internal": 0, "audits_external": 0,
        "audits_open": 0, "audits_in_progress": 0, "audits_closed": 0,
        "trainings_total": 0, "trainings_attendees": 0, "trainings_hours": 0.0,
    }

    for dept in all_depts:
        kpis = _compute_dept_kpis(db, dept["id"], date_from, date_to)
        dept_cards.append({
            **dept,
            "kpis": kpis,
            "is_selected": (dept_scope is None or dept_scope == dept["id"]),
        })
        if dept_scope is None or dept_scope == dept["id"]:
            totals["tsr_total"] += kpis["tsr"]["total"]
            totals["tsr_inhouse"] += kpis["tsr"]["inhouse"]
            totals["tsr_subcontract"] += kpis["tsr"]["subcontract"]
            totals["tsr_passed"] += kpis["tsr"]["passed"]
            totals["air_total"] += kpis["air"]["total"]
            totals["air_lot_qty"] += kpis["air"]["lot_qty"]
            totals["inspected"] += kpis["inspected"]["qty_inspected"]
            totals["accepted"] += kpis["inspected"]["qty_accepted"]
            totals["rejected"] += kpis["inspected"]["qty_rejected"]
            totals["co_total"] += kpis["customer_offerings"]["total"]
            totals["co_cleared"] += kpis["customer_offerings"]["cleared"]
            totals["co_pending"] += kpis["customer_offerings"]["pending"]
            totals["co_observations"] += kpis["customer_offerings"]["observations"]
            totals["co_deferred"] += kpis["customer_offerings"]["deferred"]
            totals["audits_total"] += kpis["audits"]["total"]
            totals["audits_internal"] += kpis["audits"]["internal"]
            totals["audits_external"] += kpis["audits"]["external"]
            totals["audits_open"] += kpis["audits"]["open"]
            totals["audits_in_progress"] += kpis["audits"]["in_progress"]
            totals["audits_closed"] += kpis["audits"]["closed"]
            totals["trainings_total"] += kpis["trainings"]["total"]
            totals["trainings_attendees"] += kpis["trainings"]["attendees"]
            totals["trainings_hours"] = round(totals["trainings_hours"] + kpis["trainings"]["hours"], 1)

    totals["acceptance_rate"] = round((totals["accepted"] / totals["inspected"]) * 100, 1) if totals["inspected"] > 0 else 0.0
    totals["tsr_pass_rate"] = round((totals["tsr_passed"] / totals["tsr_total"]) * 100, 1) if totals["tsr_total"] > 0 else 0.0

    # TSR Comparison chart data (Inhouse vs Subcontract per department)
    tsr_comparison = [
        {
            "department_id": d["id"],
            "code": d["code"],
            "name": d["name"],
            "inhouse": d["kpis"]["tsr"]["inhouse"],
            "subcontract": d["kpis"]["tsr"]["subcontract"],
        }
        for d in dept_cards
        if dept_scope is None or dept_scope == d["id"]
    ]

    # Monthly Inspected Items across departments
    dc, dp = _date_clause("i.record_date", date_from, date_to)
    dept_filter_sql = " AND i.department_id = ?" if dept_scope is not None else ""
    params = [*dp, dept_scope] if dept_scope is not None else dp
    monthly_rows = db.execute(
        f"""
        SELECT strftime('%Y-%m', i.record_date) AS ym,
               d.id AS dept_id,
               d.code AS dept_code,
               d.name AS dept_name,
               COALESCE(SUM(i.qty_inspected), 0) AS inspected,
               COALESCE(SUM(i.qty_accepted), 0) AS accepted,
               COALESCE(SUM(i.qty_rejected), 0) AS rejected
        FROM inspected_items i
        JOIN departments d ON d.id = i.department_id
        WHERE 1=1{dc}{dept_filter_sql}
        GROUP BY ym, d.id
        ORDER BY ym, d.id
        """,
        params,
    ).fetchall()

    if date_from or date_to:
        month_keys = sorted({r["ym"] for r in monthly_rows})
    else:
        month_keys = _last_n_months(6)

    series_depts = [d for d in all_depts if dept_scope is None or dept_scope == d["id"]]
    lookup = {(r["ym"], r["dept_id"]): r["inspected"] for r in monthly_rows}
    acc_by_month = {}
    rej_by_month = {}
    for r in monthly_rows:
        acc_by_month[r["ym"]] = acc_by_month.get(r["ym"], 0) + (r["accepted"] or 0)
        rej_by_month[r["ym"]] = rej_by_month.get(r["ym"], 0) + (r["rejected"] or 0)

    monthly_inspected = {
        "labels": [_month_label(ym) for ym in month_keys],
        "months": month_keys,
        "series": [
            {
                "department_id": d["id"],
                "code": d["code"],
                "name": d["name"],
                "values": [lookup.get((ym, d["id"]), 0) for ym in month_keys],
            }
            for d in series_depts
        ],
        "accepted_totals": [acc_by_month.get(ym, 0) for ym in month_keys],
        "rejected_totals": [rej_by_month.get(ym, 0) for ym in month_keys],
    }

    return jsonify({
        "sbu": SBU_NAME,
        "filter_department_id": dept_scope,
        "date_from": date_from,
        "date_to": date_to,
        "totals": totals,
        "departments": dept_cards,
        "tsr_comparison": tsr_comparison,
        "monthly_inspected": monthly_inspected,
    })


# ---------------------------------------------------------------------------
# CSV / Excel (.xlsx) Export Endpoints (strict RBAC enforced)
# ---------------------------------------------------------------------------
@app.route("/api/export/<target>", methods=["GET"])
@login_required
def api_export(target: str):
    fmt = request.args.get("format", "csv").strip().lower()
    if fmt not in ("csv", "xlsx"):
        fmt = "csv"

    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    db = get_db()

    # Executive summary export (HOD only)
    if target == "summary":
        if g.user["role"] != "HOD":
            return jsonify({"error": "Forbidden: Executive summary export requires HOD role."}), 403
        dept_scope = _resolve_department_scope(g.user)
        date_from = _parse_date(request.args.get("date_from"))
        date_to = _parse_date(request.args.get("date_to"))
        all_depts = db.execute("SELECT id, code, name FROM departments ORDER BY id").fetchall()
        headers = [
            "Department Code", "Department Name",
            "TSR Total", "TSR Inhouse", "TSR Subcontract", "TSR Pass Rate (%)",
            "AIR Records", "AIR Lot Qty",
            "Items Inspected", "Items Accepted", "Items Rejected", "Acceptance Rate (%)",
            "Customer Offerings", "Offerings Cleared",
            "Audits Total", "Audits Open", "Audits In Progress", "Audits Closed",
            "Trainings", "Training Attendees", "Training Hours",
        ]
        rows = []
        for d in all_depts:
            if dept_scope is not None and d["id"] != dept_scope:
                continue
            k = _compute_dept_kpis(db, d["id"], date_from, date_to)
            rows.append([
                d["code"], d["name"],
                k["tsr"]["total"], k["tsr"]["inhouse"], k["tsr"]["subcontract"], k["tsr"]["pass_rate"],
                k["air"]["total"], k["air"]["lot_qty"],
                k["inspected"]["qty_inspected"], k["inspected"]["qty_accepted"], k["inspected"]["qty_rejected"], k["inspected"]["acceptance_rate"],
                k["customer_offerings"]["total"], k["customer_offerings"]["cleared"],
                k["audits"]["total"], k["audits"]["open"], k["audits"]["in_progress"], k["audits"]["closed"],
                k["trainings"]["total"], k["trainings"]["attendees"], k["trainings"]["hours"],
            ])

        if fmt == "xlsx":
            # Multi-sheet executive workbook including all 6 module tabs!
            sheets = [("SBU Summary", headers, rows)]
            for mk, meta in MODULES.items():
                sql, params = _build_list_query(mk, g.user)
                mrows = db.execute(sql, params).fetchall()
                sheets.append((
                    mk.replace("_", " ").title(),
                    meta["export_headers"],
                    [[r[c] for c in meta["export_cols"]] for r in mrows],
                ))
            data = build_xlsx_bytes(sheets)
            filename = f"BEL_QMS_SBU_Report_{stamp}.xlsx"
            return Response(
                data,
                mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )
        data = build_csv_bytes(headers, rows)
        filename = f"BEL_QMS_SBU_Summary_{stamp}.csv"
        return Response(
            data,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    if target not in MODULES:
        return jsonify({"error": f"Unknown export target '{target}'."}), 404

    meta = MODULES[target]
    sql, params = _build_list_query(target, g.user)
    db_rows = db.execute(sql, params).fetchall()
    rows = [[r[c] for c in meta["export_cols"]] for r in db_rows]
    headers = meta["export_headers"]

    scope_tag = g.user["department_code"] if g.user["role"] == "DEPT_USER" else "SBU"
    if fmt == "xlsx":
        data = build_xlsx_bytes([(target.replace("_", " ").title(), headers, rows)])
        filename = f"BEL_QMS_{scope_tag}_{target}_{stamp}.xlsx"
        return Response(
            data,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    data = build_csv_bytes(headers, rows)
    filename = f"BEL_QMS_{scope_tag}_{target}_{stamp}.csv"
    return Response(
        data,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# Health Check (local intranet monitoring)
# ---------------------------------------------------------------------------
@app.route("/api/health", methods=["GET"])
def api_health():
    return jsonify({"status": "ok", "sbu": SBU_NAME, "offline": True, "https": request.is_secure})


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------
@app.errorhandler(404)
def handle_404(_err):
    if _is_api_request():
        return jsonify({"error": "Endpoint not found."}), 404
    return render_template(
        "error.html",
        code=404,
        title="Page Not Found",
        message="The requested page could not be found on this BEL QMS server.",
        back_url=url_for("index"),
    ), 404


@app.errorhandler(500)
def handle_500(_err):
    if _is_api_request():
        return jsonify({"error": "Internal server error."}), 500
    return render_template(
        "error.html",
        code=500,
        title="Server Error",
        message="An unexpected error occurred while processing your request.",
        back_url=url_for("index"),
    ), 500


def _build_ssl_context() -> ssl.SSLContext:
    if not (os.path.isfile(SSL_CERT_PATH) and os.path.isfile(SSL_KEY_PATH)):
        if SSL_CERT_PATH == SERVER_CERT_PATH and SSL_KEY_PATH == SERVER_KEY_PATH:
            print("[INFO] TLS certificate not found — generating offline certificate in certs/...")
            generate_certs()
        else:
            raise FileNotFoundError(
                f"Configured TLS certificate/key not found: {SSL_CERT_PATH} / {SSL_KEY_PATH}"
            )
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(certfile=SSL_CERT_PATH, keyfile=SSL_KEY_PATH)
    return ctx


def _local_lan_ips() -> list[str]:
    ips = []
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip and not ip.startswith("127.") and ":" not in ip and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips


if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        print("[INFO] database.db not found — initializing with default seed data...")
        init_db(reset=False)

    port = int(os.environ.get("BEL_QMS_PORT", "5000"))
    if HTTPS_ACTIVE:
        ssl_ctx = _build_ssl_context()
        scheme = "https"
    else:
        ssl_ctx = None
        scheme = "http"

    print("\n" + "=" * 68)
    print("  BEL Quality Management System (QMS) — Offline Server")
    print(f"  SBU: {SBU_NAME}")
    print(f"  Mode: {scheme.upper()} {'(TLS 1.2+, Secure Cookies Enabled)' if ssl_ctx else '(HTTP-only override)'}")
    print(f"  Listening on: {scheme}://0.0.0.0:{port} (LAN Ready)")
    print(f"  Local access: {scheme}://127.0.0.1:{port}")
    for ip in _local_lan_ips():
        print(f"  LAN access  : {scheme}://{ip}:{port}")
    if ssl_ctx:
        ca_file = os.path.join(CERTS_DIR, "bel-qms-root-ca.crt")
        print(f"  Client Trust: Import {ca_file} once on LAN PCs")
    print("=" * 68 + "\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True, ssl_context=ssl_ctx)
