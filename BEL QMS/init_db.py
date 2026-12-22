"""
Database initialization and realistic seed script for BEL QMS (Offline Edition).
SBU: Quality Management
Departments: New Radar Hanger, PCB Assembly, Transmitter Hanger, Fabrication

Usage:
    python init_db.py          # Creates tables and seeds only if empty
    python init_db.py --reset  # Drops and recreates database with fresh seed data
"""

import argparse
import os
import sqlite3
import sys
from datetime import date, timedelta
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS departments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT UNIQUE NOT NULL,
    name        TEXT UNIQUE NOT NULL,
    sbu         TEXT NOT NULL DEFAULT 'Quality Management',
    description TEXT,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT UNIQUE NOT NULL,
    full_name     TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('HOD', 'DEPT_USER')),
    department_id INTEGER NULL REFERENCES departments(id) ON DELETE RESTRICT,
    email         TEXT,
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        (role = 'HOD' AND department_id IS NULL) OR
        (role = 'DEPT_USER' AND department_id IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS tsr_records (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id   INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    report_no       TEXT NOT NULL,
    type            TEXT NOT NULL CHECK (type IN ('Inhouse', 'Subcontract')),
    product_name    TEXT NOT NULL,
    serial_or_batch TEXT,
    test_date       DATE NOT NULL,
    vendor_name     TEXT,
    result          TEXT NOT NULL CHECK (result IN ('Pass', 'Fail', 'Conditional Pass', 'Pending')),
    tested_by       TEXT,
    remarks         TEXT,
    created_by      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS air_records (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id   INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    air_no          TEXT NOT NULL,
    item_name       TEXT NOT NULL,
    po_number       TEXT,
    supplier_name   TEXT,
    inspection_date DATE NOT NULL,
    lot_qty         INTEGER NOT NULL DEFAULT 0 CHECK (lot_qty >= 0),
    accepted_qty    INTEGER NOT NULL DEFAULT 0 CHECK (accepted_qty >= 0),
    rejected_qty    INTEGER NOT NULL DEFAULT 0 CHECK (rejected_qty >= 0),
    status          TEXT NOT NULL CHECK (status IN ('Accepted', 'Rejected', 'Partially Accepted', 'Pending')),
    inspector_name  TEXT,
    remarks         TEXT,
    created_by      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS inspected_items (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id    INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    record_date      DATE NOT NULL,
    item_category    TEXT NOT NULL,
    part_number      TEXT,
    qty_inspected    INTEGER NOT NULL DEFAULT 0 CHECK (qty_inspected >= 0),
    qty_accepted     INTEGER NOT NULL DEFAULT 0 CHECK (qty_accepted >= 0),
    qty_rejected     INTEGER NOT NULL DEFAULT 0 CHECK (qty_rejected >= 0),
    rejection_reason TEXT,
    inspector_name   TEXT,
    remarks          TEXT,
    created_by       INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS customer_offerings (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id       INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    offering_no         TEXT NOT NULL,
    customer_name       TEXT NOT NULL,
    product_or_system   TEXT NOT NULL,
    offering_date       DATE NOT NULL,
    qty_offered         INTEGER NOT NULL DEFAULT 1 CHECK (qty_offered >= 0),
    qty_cleared         INTEGER NOT NULL DEFAULT 0 CHECK (qty_cleared >= 0),
    clearance_status    TEXT NOT NULL CHECK (clearance_status IN ('Cleared', 'Pending', 'Observations', 'Deferred')),
    representative_name TEXT,
    remarks             TEXT,
    created_by          INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audits (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id  INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    audit_no       TEXT NOT NULL,
    audit_type     TEXT NOT NULL CHECK (audit_type IN ('Internal', 'External')),
    audit_standard TEXT,
    audit_date     DATE NOT NULL,
    auditor_name   TEXT NOT NULL,
    findings       TEXT NOT NULL,
    severity       TEXT NOT NULL DEFAULT 'Minor' CHECK (severity IN ('Major', 'Minor', 'Observation', 'Compliant')),
    action_taken   TEXT,
    target_date    DATE,
    status         TEXT NOT NULL CHECK (status IN ('Open', 'In Progress', 'Closed')),
    created_by     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS trainings (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id        INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    topic                TEXT NOT NULL,
    trainer              TEXT NOT NULL,
    training_type        TEXT NOT NULL DEFAULT 'Technical' CHECK (training_type IN ('Technical', 'Quality Standards', 'Safety', 'Process/SOP', 'Soft Skills')),
    attendees_count      INTEGER NOT NULL CHECK (attendees_count >= 0),
    training_date        DATE NOT NULL,
    duration_hours       REAL NOT NULL CHECK (duration_hours > 0),
    location             TEXT,
    effectiveness_status TEXT NOT NULL DEFAULT 'Completed' CHECK (effectiveness_status IN ('Completed', 'Scheduled', 'Evaluated')),
    remarks              TEXT,
    created_by           INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_tsr_dept_date ON tsr_records(department_id, test_date);
CREATE INDEX IF NOT EXISTS idx_tsr_type ON tsr_records(type);
CREATE INDEX IF NOT EXISTS idx_air_dept_date ON air_records(department_id, inspection_date);
CREATE INDEX IF NOT EXISTS idx_insp_dept_date ON inspected_items(department_id, record_date);
CREATE INDEX IF NOT EXISTS idx_cust_dept_date ON customer_offerings(department_id, offering_date);
CREATE INDEX IF NOT EXISTS idx_aud_dept_date ON audits(department_id, audit_date);
CREATE INDEX IF NOT EXISTS idx_trn_dept_date ON trainings(department_id, training_date);
"""

DEPARTMENTS = [
    ("NRH", "New Radar Hanger", "Quality Management", "Radar antenna assemblies, mechanical integration, and final hanger QA."),
    ("PCBA", "PCB Assembly", "Quality Management", "SMT/THT electronics assembly, AOI, ESS, and functional board testing."),
    ("TXH", "Transmitter Hanger", "Quality Management", "High-power RF transmitter modules, thermal checks, and burn-in testing."),
    ("FAB", "Fabrication", "Quality Management", "Precision CNC machining, sheet metal fabrication, welding, and surface finishing."),
]

DEFAULT_ACCOUNTS = [
    ("hod_qm", "Dr. Rajeshwar Rao (HOD - QM)", "BEL@hod2026", "HOD", None, "hod.qm@bel.internal"),
    ("nrh_user", "Suresh Kulkarni", "BEL@nrh2026", "DEPT_USER", "NRH", "qa.nrh@bel.internal"),
    ("pcba_user", "Ananya Deshmukh", "BEL@pcba2026", "DEPT_USER", "PCBA", "qa.pcba@bel.internal"),
    ("txh_user", "Vikramaditya Nair", "BEL@txh2026", "DEPT_USER", "TXH", "qa.txh@bel.internal"),
    ("fab_user", "Meenakshi Sundaram", "BEL@fab2026", "DEPT_USER", "FAB", "qa.fab@bel.internal"),
]


def _month_date(months_ago: int, day: int) -> str:
    """Return an ISO date string `months_ago` months before today."""
    today = date.today()
    year = today.year
    month = today.month - months_ago
    while month <= 0:
        month += 12
        year -= 1
    safe_day = min(day, 28)
    return date(year, month, safe_day).isoformat()


def seed_database(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()

    # Check if already seeded
    cur.execute("SELECT COUNT(*) FROM departments")
    if cur.fetchone()[0] > 0:
        print("[INFO] Database already contains data. Use --reset to recreate with fresh seed data.")
        return

    # 1. Insert departments
    dept_ids = {}
    for code, name, sbu, desc in DEPARTMENTS:
        cur.execute(
            "INSERT INTO departments (code, name, sbu, description) VALUES (?, ?, ?, ?)",
            (code, name, sbu, desc),
        )
        dept_ids[code] = cur.lastrowid

    # 2. Insert users
    user_ids = {}
    for username, full_name, password, role, dept_code, email in DEFAULT_ACCOUNTS:
        dept_id = dept_ids[dept_code] if dept_code else None
        pw_hash = generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)
        cur.execute(
            """
            INSERT INTO users (username, full_name, password_hash, role, department_id, email)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (username, full_name, pw_hash, role, dept_id, email),
        )
        user_ids[username] = cur.lastrowid

    # Helper user map per department code
    dept_user = {
        "NRH": user_ids["nrh_user"],
        "PCBA": user_ids["pcba_user"],
        "TXH": user_ids["txh_user"],
        "FAB": user_ids["fab_user"],
    }

    # 3. Seed TSR Records (Inhouse & Subcontract across all 4 departments)
    tsr_seed = {
        "NRH": [
            ("TSR/NRH/2026/001", "Inhouse", "S-Band Radar Pedestal Assembly", "SN-NRH-4410", _month_date(5, 11), "Internal Test Bay", "Pass", "S. Kulkarni", "Azimuth rotation & backlash within ±0.02°."),
            ("TSR/NRH/2026/002", "Subcontract", "Composite Radome Shell", "LOT-RD-109", _month_date(4, 18), "AeroComposites Pvt Ltd", "Pass", "M. Joshi", "RF attenuation test passed at X-band."),
            ("TSR/NRH/2026/003", "Inhouse", "Elevation Gear Drive Unit", "SN-NRH-4415", _month_date(3, 9), "Internal Test Bay", "Conditional Pass", "S. Kulkarni", "Minor lubrication rework completed prior to sign-off."),
            ("TSR/NRH/2026/004", "Subcontract", "Rotary Joint Waveguide", "LOT-RJ-212", _month_date(2, 22), "Precision RF Systems", "Fail", "R. Verma", "VSWR exceeded 1.25 limit; returned for re-tuning."),
            ("TSR/NRH/2026/005", "Inhouse", "Antenna Feed Horn Array", "SN-NRH-4422", _month_date(2, 5), "Internal Test Bay", "Pass", "P. Rao", "Radiation pattern verified in anechoic chamber."),
            ("TSR/NRH/2026/006", "Inhouse", "Slip Ring Interface Module", "SN-NRH-4429", _month_date(1, 14), "Internal Test Bay", "Pass", "S. Kulkarni", "Continuity and insulation resistance >500 MΩ."),
            ("TSR/NRH/2026/007", "Subcontract", "Hydraulic Leveling Jack", "LOT-HJ-084", _month_date(0, 8), "Bharat Hydraulics Ltd", "Pending", "M. Joshi", "Pressure endurance test ongoing."),
        ],
        "PCBA": [
            ("TSR/PCBA/2026/101", "Inhouse", "Digital Signal Processor Card", "BAT-DSP-31", _month_date(5, 6), "Internal SMT Lab", "Pass", "A. Deshmukh", "AOI and ICT 100% pass across 24 boards."),
            ("TSR/PCBA/2026/102", "Inhouse", "Radar Timing Controller PCB", "BAT-RTC-19", _month_date(4, 12), "Internal SMT Lab", "Pass", "K. Menon", "ESS thermal cycling (-40°C to +70°C) cleared."),
            ("TSR/PCBA/2026/103", "Subcontract", "12-Layer Backplane Bare Board", "LOT-BP-502", _month_date(3, 21), "Circuitronix India", "Pass", "A. Deshmukh", "Impedance coupons verified within ±5%."),
            ("TSR/PCBA/2026/104", "Subcontract", "Conformal Coated Power Card", "LOT-CC-88", _month_date(2, 17), "ElectroCoat Solutions", "Conditional Pass", "N. Iyer", "UV thickness inspection flagged 2 edge spots."),
            ("TSR/PCBA/2026/105", "Inhouse", "FPGA Beamformer Assembly", "BAT-BF-44", _month_date(1, 9), "Internal SMT Lab", "Pass", "K. Menon", "JTAG boundary scan and functional test nominal."),
            ("TSR/PCBA/2026/106", "Subcontract", "Flexible Interconnect Ribbon", "LOT-FX-309", _month_date(1, 26), "FlexiCircuits Pvt Ltd", "Pass", "A. Deshmukh", "Peel strength and bend cycle tests passed."),
            ("TSR/PCBA/2026/107", "Inhouse", "IF Receiver Front-End PCB", "BAT-IF-63", _month_date(0, 5), "Internal SMT Lab", "Pass", "N. Iyer", "Noise figure measured at 2.1 dB."),
            ("TSR/PCBA/2026/108", "Inhouse", "Power Regulation Daughter Card", "BAT-PR-12", _month_date(0, 15), "Internal SMT Lab", "Pending", "A. Deshmukh", "Final burn-in cycle in progress."),
        ],
        "TXH": [
            ("TSR/TXH/2026/201", "Inhouse", "High-Power Solid State Amplifier", "SN-TX-901", _month_date(5, 19), "Internal RF Bay", "Pass", "V. Nair", "Peak output 4.8 kW; duty cycle nominal."),
            ("TSR/TXH/2026/202", "Subcontract", "Liquid Cold Plate Heat Sink", "LOT-CP-45", _month_date(4, 7), "ThermCool Engineering", "Pass", "S. Gupta", "Hydrostatic leak test held at 6 bar for 2 hrs."),
            ("TSR/TXH/2026/203", "Inhouse", "Pulse Modulator Unit", "SN-TX-908", _month_date(3, 14), "Internal RF Bay", "Pass", "V. Nair", "Rise/fall times <45 ns verified."),
            ("TSR/TXH/2026/204", "Subcontract", "HVDC Transformer Core", "LOT-HV-71", _month_date(2, 10), "Shakti Magnetics", "Fail", "D. Sharma", "Hi-pot breakdown observed at 14.2 kV; NCR raised."),
            ("TSR/TXH/2026/205", "Inhouse", "GaN T/R Module Cluster", "SN-TX-914", _month_date(1, 18), "Internal RF Bay", "Pass", "V. Nair", "Phase stability across 10-hour burn-in passed."),
            ("TSR/TXH/2026/206", "Subcontract", "Waveguide Circulator Assembly", "LOT-WC-16", _month_date(0, 11), "Microwave Tech Corp", "Pass", "S. Gupta", "Isolation >24 dB across operating band."),
        ],
        "FAB": [
            ("TSR/FAB/2026/301", "Inhouse", "Radar Chassis Main Frame", "SN-FAB-770", _month_date(5, 8), "CMM Metrology Lab", "Pass", "M. Sundaram", "Flatness within 0.05 mm verified on CMM."),
            ("TSR/FAB/2026/302", "Subcontract", "Chromate Conversion Coating", "LOT-CC-121", _month_date(4, 23), "SurfaceFinish Works", "Pass", "T. Krishnan", "Salt spray resistance 96 hrs — no corrosion."),
            ("TSR/FAB/2026/303", "Inhouse", "CNC Machined Waveguide Housing", "SN-FAB-778", _month_date(3, 16), "CMM Metrology Lab", "Pass", "G. Reddy", "Internal bore roughness Ra 0.8 µm."),
            ("TSR/FAB/2026/304", "Subcontract", "Vacuum Brazed Flange Set", "LOT-VB-34", _month_date(2, 25), "Apex Metallurgy", "Conditional Pass", "M. Sundaram", "Minor cosmetic discoloration; DP test passed."),
            ("TSR/FAB/2026/305", "Inhouse", "EMI Shielded Cabinet Door", "SN-FAB-785", _month_date(1, 12), "Mechanical Test Lab", "Pass", "G. Reddy", "Weld integrity checked via dye penetrant."),
            ("TSR/FAB/2026/306", "Subcontract", "Powder Coated Mounting Bracket", "LOT-PC-612", _month_date(0, 6), "Vayu Coatings", "Pass", "T. Krishnan", "DFT 75–90 µm and cross-hatch adhesion 5B."),
            ("TSR/FAB/2026/307", "Subcontract", "Hard Anodized Gear Cover", "LOT-HA-90", _month_date(0, 17), "SurfaceFinish Works", "Fail", "M. Sundaram", "Coating thickness below 40 µm spec; re-processing."),
        ],
    }

    for code, rows in tsr_seed.items():
        for r in rows:
            cur.execute(
                """
                INSERT INTO tsr_records
                    (department_id, report_no, type, product_name, serial_or_batch, test_date, vendor_name, result, tested_by, remarks, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (dept_ids[code], *r, dept_user[code]),
            )

    # 4. Seed AIR Records
    air_seed = {
        "NRH": [
            ("AIR/NRH/2026/011", "Servo Motor Drive Assembly", "PO-450012", "Precision Motion Corp", _month_date(5, 14), 12, 12, 0, "Accepted", "S. Kulkarni", "All torque and encoder checks OK."),
            ("AIR/NRH/2026/012", "Bearing Slewing Ring 1200mm", "PO-450087", "Rotek Bearings India", _month_date(4, 9), 6, 5, 1, "Partially Accepted", "M. Joshi", "1 unit showed surface pitting."),
            ("AIR/NRH/2026/013", "Waveguide Flex Section", "PO-450199", "RF Wave Tech", _month_date(2, 19), 20, 20, 0, "Accepted", "P. Rao", "Dimensional and insertion loss OK."),
            ("AIR/NRH/2026/014", "Environmental Seal Kit", "PO-450241", "HydroSeal Elastomers", _month_date(1, 20), 50, 48, 2, "Partially Accepted", "S. Kulkarni", "2 O-rings failed hardness durometer test."),
            ("AIR/NRH/2026/015", "Radar Mast Locking Pin", "PO-450305", "ForgeLine Precision", _month_date(0, 10), 30, 0, 0, "Pending", "M. Joshi", "Awaiting ultrasonic NDT report."),
        ],
        "PCBA": [
            ("AIR/PCBA/2026/021", "Kintex UltraScale FPGA ICs", "PO-460015", "Avnet Components", _month_date(5, 10), 100, 100, 0, "Accepted", "A. Deshmukh", "Date code verified; ESD packaging intact."),
            ("AIR/PCBA/2026/022", "MIL-Grade Ceramic Capacitors", "PO-460062", "KEMET Authorized", _month_date(4, 21), 2000, 1985, 15, "Partially Accepted", "K. Menon", "15 pcs failed solderability sample test."),
            ("AIR/PCBA/2026/023", "High-Density Mezzanine Connectors", "PO-460118", "Samtec India", _month_date(3, 11), 400, 400, 0, "Accepted", "N. Iyer", "Coplanarity within spec."),
            ("AIR/PCBA/2026/024", "Isolated DC-DC Converters", "PO-460203", "Vicor Distribution", _month_date(1, 15), 80, 76, 4, "Partially Accepted", "A. Deshmukh", "4 modules drifted on load regulation."),
            ("AIR/PCBA/2026/025", "Bare Multi-Layer PCBs (Rev D)", "PO-460290", "Circuitronix India", _month_date(0, 9), 60, 60, 0, "Accepted", "K. Menon", "Micro-section and continuity passed."),
        ],
        "TXH": [
            ("AIR/TXH/2026/031", "GaN Power Transistor Dies", "PO-470009", "RF MicroDevices", _month_date(5, 12), 40, 38, 2, "Partially Accepted", "V. Nair", "2 devices rejected for visual bond-pad marks."),
            ("AIR/TXH/2026/032", "High-Voltage Film Capacitors", "PO-470075", "Vishay Intertech", _month_date(3, 22), 120, 120, 0, "Accepted", "S. Gupta", "Tan-delta and capacitance tolerance verified."),
            ("AIR/TXH/2026/033", "Flow Control Coolant Valves", "PO-470140", "FluidDynamics Pvt Ltd", _month_date(2, 13), 25, 22, 3, "Partially Accepted", "D. Sharma", "3 valves showed seat weeping at 4 bar."),
            ("AIR/TXH/2026/034", "Ferrite Isolator Blocks", "PO-470210", "MagCore Components", _month_date(0, 12), 18, 18, 0, "Accepted", "V. Nair", "RF sweep passed."),
        ],
        "FAB": [
            ("AIR/FAB/2026/041", "Al 6061-T6 Rolled Plates", "PO-480018", "Hindalco Aerospace", _month_date(5, 5), 45, 45, 0, "Accepted", "M. Sundaram", "MTC verified for chemical & tensile spec."),
            ("AIR/FAB/2026/042", "SS 316L Hex Fastener Lot", "PO-480088", "FastenRight India", _month_date(4, 15), 5000, 4920, 80, "Partially Accepted", "T. Krishnan", "80 bolts had thread pitch burr."),
            ("AIR/FAB/2026/043", "EMI Conductive Gasket Strips", "PO-480163", "ShieldTech Corp", _month_date(2, 8), 300, 300, 0, "Accepted", "G. Reddy", "Compression set test satisfactory."),
            ("AIR/FAB/2026/044", "Titanium Mounting Studs", "PO-480254", "AeroForge Alloys", _month_date(1, 24), 60, 0, 60, "Rejected", "M. Sundaram", "Hardness out of tolerance; full lot rejected."),
            ("AIR/FAB/2026/045", "Powder Coating Pigment Batch", "PO-480312", "Vayu Coatings", _month_date(0, 14), 10, 10, 0, "Accepted", "T. Krishnan", "Color shade matched RAL 7035."),
        ],
    }

    for code, rows in air_seed.items():
        for r in rows:
            cur.execute(
                """
                INSERT INTO air_records
                    (department_id, air_no, item_name, po_number, supplier_name, inspection_date, lot_qty, accepted_qty, rejected_qty, status, inspector_name, remarks, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (dept_ids[code], *r, dept_user[code]),
            )

    # 5. Seed No. of Inspected Items (6 months of monthly data for rich SBU charts!)
    monthly_inspected = {
        "NRH": [
            (5, "Pedestal Sub-assemblies", "PN-NRH-101", 110, 104, 6, "Alignment shim rework", "S. Kulkarni"),
            (4, "Waveguide Assemblies", "PN-NRH-204", 145, 139, 6, "Flange scratch", "M. Joshi"),
            (3, "Drive & Gear Modules", "PN-NRH-308", 132, 128, 4, "Fastener torque", "P. Rao"),
            (2, "Antenna Feed Units", "PN-NRH-412", 168, 160, 8, "VSWR minor drift", "S. Kulkarni"),
            (1, "Radome & Seal Assemblies", "PN-NRH-519", 184, 178, 6, "Seal seating", "M. Joshi"),
            (0, "Integrated Radar Harnesses", "PN-NRH-620", 156, 151, 5, "Connector pin bent", "P. Rao"),
        ],
        "PCBA": [
            (5, "SMT Control Boards", "PN-PCB-110", 420, 402, 18, "Solder bridging", "A. Deshmukh"),
            (4, "Power & Timing PCBs", "PN-PCB-220", 485, 471, 14, "Tombstoning (0402)", "K. Menon"),
            (3, "DSP & FPGA Cards", "PN-PCB-330", 510, 494, 16, "Insufficient solder", "N. Iyer"),
            (2, "RF Receiver Boards", "PN-PCB-440", 460, 443, 17, "AOI polarity flag", "A. Deshmukh"),
            (1, "Backplane Interconnects", "PN-PCB-550", 540, 526, 14, "Coating bubble", "K. Menon"),
            (0, "Final Burn-In Tested PCBs", "PN-PCB-660", 495, 484, 11, "ICT open circuit", "N. Iyer"),
        ],
        "TXH": [
            (5, "T/R Module Sub-blocks", "PN-TXH-105", 92, 87, 5, "Thermal paste void", "V. Nair"),
            (4, "SSPA Amplifier Units", "PN-TXH-215", 108, 102, 6, "Gain ripple", "S. Gupta"),
            (3, "Pulse Modulator Cards", "PN-TXH-325", 124, 118, 6, "Connector torque", "D. Sharma"),
            (2, "Cold Plate Assemblies", "PN-TXH-435", 115, 111, 4, "Surface flatness", "V. Nair"),
            (1, "HV Supply Sub-modules", "PN-TXH-545", 138, 130, 8, "Insulation resistance", "S. Gupta"),
            (0, "Integrated Transmitter Racks", "PN-TXH-655", 129, 125, 4, "Labeling mismatch", "D. Sharma"),
        ],
        "FAB": [
            (5, "CNC Chassis Panels", "PN-FAB-109", 340, 326, 14, "Hole positional tol.", "M. Sundaram"),
            (4, "Sheet Metal Enclosures", "PN-FAB-219", 390, 374, 16, "Bend radius mark", "T. Krishnan"),
            (3, "Welded Support Frames", "PN-FAB-329", 315, 304, 11, "Weld undercut", "G. Reddy"),
            (2, "Waveguide Housings", "PN-FAB-439", 412, 397, 15, "Burr on edge", "M. Sundaram"),
            (1, "Anodized Brackets", "PN-FAB-549", 378, 366, 12, "Coating thickness", "T. Krishnan"),
            (0, "EMI Shielded Covers", "PN-FAB-659", 425, 412, 13, "Finish scratch", "G. Reddy"),
        ],
    }

    for code, rows in monthly_inspected.items():
        for m_ago, cat, pn, insp, acc, rej, reason, inspector in rows:
            cur.execute(
                """
                INSERT INTO inspected_items
                    (department_id, record_date, item_category, part_number, qty_inspected, qty_accepted, qty_rejected, rejection_reason, inspector_name, remarks, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dept_ids[code],
                    _month_date(m_ago, 15),
                    cat,
                    pn,
                    insp,
                    acc,
                    rej,
                    reason,
                    inspector,
                    "Routine batch inspection lot.",
                    dept_user[code],
                ),
            )

    # 6. Seed Customer Offerings
    cust_seed = {
        "NRH": [
            ("CO/NRH/2026/001", "Indian Air Force (DGQA)", "S-Band Radar Hanger Unit #04", _month_date(4, 24), 2, 2, "Cleared", "Gp Capt A. Sengupta", "ATP signed with zero punch points."),
            ("CO/NRH/2026/002", "DRDO - LRDE", "Prototype Elevation Drive", _month_date(2, 18), 1, 1, "Cleared", "Sci-F K. Balaji", "Cleared after field alignment demo."),
            ("CO/NRH/2026/003", "Indian Navy (DQA)", "Naval Tracking Pedestal", _month_date(0, 12), 2, 1, "Observations", "Cdr R. Menon", "1 unit held for paint touch-up verification."),
        ],
        "PCBA": [
            ("CO/PCBA/2026/011", "DRDO - DLRL", "Signal Processor Card Set", _month_date(4, 14), 12, 12, "Cleared", "Sci-E P. Lakshmi", "All conformal coating logs accepted."),
            ("CO/PCBA/2026/012", "Indian Army (CQAL)", "Ruggedized Timing Controller", _month_date(2, 20), 20, 20, "Cleared", "Col V. Thakur", "ESS screening charts verified."),
            ("CO/PCBA/2026/013", "HAL Avionics", "Beamformer Backplane Lot", _month_date(1, 5), 8, 6, "Observations", "DGM S. Rao", "2 boards requested re-inspection of connector pins."),
            ("CO/PCBA/2026/014", "Indian Air Force (DGQA)", "IF Receiver Assembly Batch", _month_date(0, 16), 15, 0, "Pending", "Wg Cdr N. Kapoor", "Scheduled for witness testing next week."),
        ],
        "TXH": [
            ("CO/TXH/2026/021", "Indian Navy (DQA)", "High-Power RF Transmitter Rack", _month_date(3, 25), 2, 2, "Cleared", "Cdr M. Nair", "Full-power endurance test witnessed."),
            ("CO/TXH/2026/022", "Indian Air Force (DGQA)", "GaN T/R Module Lot B", _month_date(1, 22), 16, 14, "Observations", "Sqn Ldr T. Das", "2 modules pending thermal drift re-check."),
            ("CO/TXH/2026/023", "DRDO - LRDE", "Liquid Cooled Amplifier", _month_date(0, 11), 1, 0, "Deferred", "Sci-F K. Balaji", "Rescheduled pending site chiller maintenance."),
        ],
        "FAB": [
            ("CO/FAB/2026/031", "ISRO - VSSC", "Precision Machined Housing Set", _month_date(5, 16), 10, 10, "Cleared", "Engr. S. Natarajan", "CMM reports fully approved."),
            ("CO/FAB/2026/032", "Indian Army (CQAL)", "EMI Shielded Shelter Rack", _month_date(3, 8), 4, 4, "Cleared", "Maj R. Chawla", "Salt-spray & finish checks signed off."),
            ("CO/FAB/2026/033", "HAL Avionics", "Waveguide Chassis Lot C", _month_date(1, 10), 25, 25, "Cleared", "DGM S. Rao", "Zero dimensional deviations."),
            ("CO/FAB/2026/034", "Indian Navy (DQA)", "Deck Mount Support Frame", _month_date(0, 14), 3, 0, "Pending", "Lt Cdr A. Patel", "Awaiting final NDT witness date."),
        ],
    }

    for code, rows in cust_seed.items():
        for r in rows:
            cur.execute(
                """
                INSERT INTO customer_offerings
                    (department_id, offering_no, customer_name, product_or_system, offering_date, qty_offered, qty_cleared, clearance_status, representative_name, remarks, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (dept_ids[code], *r, dept_user[code]),
            )

    # 7. Seed Audits (Internal & External)
    audit_seed = {
        "NRH": [
            ("AUD/NRH/2026/01", "Internal", "ISO 9001:2015", _month_date(4, 10), "K. Venkat (Lead Auditor)", "Calibration sticker overdue on torque wrench TW-019.", "Minor", "Tool withdrawn, recalibrated & logged in IMTE register.", _month_date(3, 25), "Closed"),
            ("AUD/NRH/2026/02", "External", "AS9100D", _month_date(1, 16), "TÜV SÜD Audit Team", "FOD checklist missing shift supervisor countersign on 2 dates.", "Observation", "Digital shift handover sign-off updated in SOP.", _month_date(0, 20), "In Progress"),
            ("AUD/NRH/2026/03", "Internal", "QMS Process Audit", _month_date(0, 7), "S. Subramanian", "Subcontract TSR traceability folder incomplete for LOT-HJ-084.", "Minor", "Vendor certificate requested from Bharat Hydraulics.", _month_date(0, 28), "Open"),
        ],
        "PCBA": [
            ("AUD/PCBA/2026/01", "Internal", "ISO 9001:2015", _month_date(5, 13), "R. Iyer (Lead Auditor)", "ESD wrist-strap test log had 1 missing entry on Night Shift.", "Minor", "Auto-alarm added to ESD gate entry log.", _month_date(4, 28), "Closed"),
            ("AUD/PCBA/2026/02", "External", "Customer Audit (DGQA)", _month_date(2, 12), "DGQA Audit Panel", "Moisture-sensitive device (MSD) baking record not cross-referenced.", "Major", "Barcode scanner linked to dry-cabinet baking sheet.", _month_date(1, 15), "Closed"),
            ("AUD/PCBA/2026/03", "Internal", "IPC-A-610 Compliance", _month_date(0, 13), "P. Madhavan", "Lighting lux level slightly low at rework bench #3.", "Observation", "LED task lamp replacement indented.", _month_date(0, 25), "In Progress"),
        ],
        "TXH": [
            ("AUD/TXH/2026/01", "Internal", "ISO 9001:2015", _month_date(4, 20), "K. Venkat (Lead Auditor)", "RF test bay grounding mat resistance verified within limit.", "Compliant", "No corrective action required; best practice noted.", _month_date(4, 20), "Closed"),
            ("AUD/TXH/2026/02", "External", "AS9100D", _month_date(2, 6), "BSI Certification Body", "NCR closure root cause lacked 5-Why documentation for HV core.", "Major", "Revised 8D report initiated with Shakti Magnetics.", _month_date(0, 24), "In Progress"),
            ("AUD/TXH/2026/03", "Internal", "Safety & QMS", _month_date(0, 10), "S. Subramanian", "HV interlock warning tag faded on Test Rig #2.", "Minor", "High-contrast engraved tag ordered.", _month_date(0, 22), "Open"),
        ],
        "FAB": [
            ("AUD/FAB/2026/01", "Internal", "ISO 9001:2015", _month_date(5, 22), "R. Iyer (Lead Auditor)", "Weld rod baking oven temperature chart up to date.", "Compliant", "Sustained compliance verified.", _month_date(5, 22), "Closed"),
            ("AUD/FAB/2026/02", "External", "ISO 9001:2015 Surveillance", _month_date(3, 19), "DNV Audit Team", "Quarantine bin lacked red segregation tag for rejected titanium studs.", "Minor", "Color-coded lockable cage deployed in receiving bay.", _month_date(2, 28), "Closed"),
            ("AUD/FAB/2026/03", "Internal", "CMM Lab Audit", _month_date(1, 7), "P. Madhavan", "Humidity logger battery backup needed replacement.", "Observation", "UPS backup installed and verified.", _month_date(0, 18), "Closed"),
        ],
    }

    for code, rows in audit_seed.items():
        for r in rows:
            cur.execute(
                """
                INSERT INTO audits
                    (department_id, audit_no, audit_type, audit_standard, audit_date, auditor_name, findings, severity, action_taken, target_date, status, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (dept_ids[code], *r, dept_user[code]),
            )

    # 8. Seed Trainings
    training_seed = {
        "NRH": [
            ("AS9100D Awareness & FOD Prevention", "Dr. Rajeshwar Rao", "Quality Standards", 24, _month_date(4, 15), 3.0, "Training Hall A", "Evaluated", "Post-training quiz average 92%."),
            ("Laser Tracker & Radar Alignment QA", "S. Kulkarni", "Technical", 14, _month_date(2, 11), 6.0, "New Radar Bay", "Completed", "Hands-on alignment session."),
            ("Root Cause Analysis (8D & 5-Why)", "K. Venkat", "Process/SOP", 18, _month_date(0, 9), 4.0, "QM Seminar Room", "Completed", "Case studies from recent TSRs reviewed."),
        ],
        "PCBA": [
            ("IPC-A-610 Rev H Acceptability Criteria", "A. Deshmukh", "Quality Standards", 32, _month_date(5, 9), 8.0, "SMT Training Center", "Evaluated", "Certified Class 3 inspection refresh."),
            ("ESD Control & MSD Handling SOP", "K. Menon", "Safety", 28, _month_date(3, 14), 2.5, "Assembly Floor B", "Completed", "Included practical wrist-strap audit."),
            ("Automated Optical Inspection Tuning", "N. Iyer", "Technical", 12, _month_date(1, 20), 4.0, "AOI Lab", "Completed", "Reduced false-call rate by 18%."),
        ],
        "TXH": [
            ("High-Voltage Safety & Lockout/Tagout", "D. Sharma", "Safety", 20, _month_date(4, 12), 4.0, "RF Bay Classroom", "Evaluated", "Mandatory annual certification completed."),
            ("RF Test Uncertainty & Calibration", "V. Nair", "Technical", 15, _month_date(2, 8), 5.0, "Metrology Lab", "Completed", "VNA calibration best practices covered."),
            ("Thermal Burn-In Anomaly Detection", "S. Gupta", "Process/SOP", 11, _month_date(0, 15), 3.0, "Transmitter Hanger", "Scheduled", "Upcoming refresher batch."),
        ],
        "FAB": [
            ("GD&T ASME Y14.5 Interpretation", "M. Sundaram", "Technical", 22, _month_date(5, 18), 6.0, "CAD Training Lab", "Evaluated", "Improved CMM drawing reading accuracy."),
            ("Dye Penetrant & Visual Weld NDT", "G. Reddy", "Quality Standards", 16, _month_date(3, 6), 5.0, "Fab Shop Annex", "Completed", "Practical weld coupon grading done."),
            ("Material Traceability & NCR Handling", "T. Krishnan", "Process/SOP", 19, _month_date(1, 13), 2.0, "Training Hall B", "Completed", "Covered receiving inspection segregation."),
        ],
    }

    for code, rows in training_seed.items():
        for r in rows:
            cur.execute(
                """
                INSERT INTO trainings
                    (department_id, topic, trainer, training_type, attendees_count, training_date, duration_hours, location, effectiveness_status, remarks, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (dept_ids[code], *r, dept_user[code]),
            )

    conn.commit()
    print("[OK] Seeded 4 departments, 5 user accounts, and sample QMS records across all 6 modules.")


def print_credentials() -> None:
    print("\n" + "=" * 72)
    print("  BEL QMS (Offline) — Default Login Credentials")
    print("=" * 72)
    print(f"  {'Role':<11} {'Department':<22} {'Username':<13} {'Password'}")
    print("-" * 72)
    dept_map = {code: name for code, name, _, _ in DEPARTMENTS}
    for username, _, password, role, dept_code, _ in DEFAULT_ACCOUNTS:
        dept_label = "All (SBU Quality Mgmt)" if dept_code is None else dept_map[dept_code]
        print(f"  {role:<11} {dept_label:<22} {username:<13} {password}")
    print("=" * 72)
    print("  NOTE: Change default passwords before production LAN deployment.")
    print("=" * 72 + "\n")


def init_db(reset: bool = False) -> None:
    if reset and os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        for suffix in ("-wal", "-shm"):
            sidecar = DB_PATH + suffix
            if os.path.exists(sidecar):
                os.remove(sidecar)
        print(f"[INFO] Removed existing database: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(SCHEMA_SQL)
        seed_database(conn)
    finally:
        conn.close()
    print(f"[OK] Database ready at: {DB_PATH}")
    print_credentials()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Initialize BEL QMS SQLite database.")
    parser.add_argument("--reset", action="store_true", help="Drop existing database and re-seed fresh sample data.")
    args = parser.parse_args()
    init_db(reset=args.reset)
