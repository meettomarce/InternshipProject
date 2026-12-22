# BEL Quality Management System (QMS) — 100% Offline Edition

A complete, self-contained, LAN-ready **Quality Management System** web application built for **Bharat Electronics Limited (BEL)** under the **Quality Management SBU**, overseeing four departments:

1. **New Radar Hanger** (`NRH`)
2. **PCB Assembly** (`PCBA`)
3. **Transmitter Hanger** (`TXH`)
4. **Fabrication** (`FAB`)

---

## Key Features

- **100% Offline Architecture:** Zero CDNs, zero Google Fonts, zero cloud APIs. All stylesheets, scripts, SVG logos, and interactive SVG charts (`static/js/charts.js`) are served locally from `static/`.
- **Strict Content Security Policy (CSP):** Browser-enforced policy (`default-src 'self'; script-src 'self'; connect-src 'self'`) prevents any accidental external network calls.
- **Six Operational Modules per Department:**
  1. **TSR (Test Summary Report)** — Dedicated **Inhouse** and **Subcontract** tabs/filters plus combined view.
  2. **AIR (Acceptance Inspection Report)** — PO traceability, supplier, lot/accepted/rejected quantities, and status.
  3. **No. of Inspected Items** — Inspected, accepted, rejected counts, yield percentage, and rejection reasons.
  4. **Customer Offering** — Defence/Space agency offerings (DGQA, DQA, CQAL, DRDO, ISRO) and clearance tracking.
  5. **Audits** — Internal/External audits, severity, findings, corrective action taken, target dates, and status.
  6. **Trainings** — Topic, trainer, category, attendee counts, duration (hours), and effectiveness status.
- **Strict Role-Based Access Control (RBAC):**
  - **`DEPT_USER`:** Locked strictly to ONE `department_id`. Every `GET`, `POST`, `PUT`, `DELETE`, and export API enforces `WHERE department_id = current_user.department_id` server-side and **ignores** any client-supplied `department_id`.
  - **`HOD` (SBU Head):** `department_id = NULL`. Read, filter, drill-down, and export access across all 4 departments with interactive comparison charts (Inhouse vs. Subcontract TSRs, 6-month Inspected Items trend, Audit closure & Customer Offering clearance donuts).
- **One-Click Exports (Zero Extra Dependencies):**
  - Excel-compatible **UTF-8 BOM CSV** exports (with formula-injection neutralization).
  - Native **Excel `.xlsx`** workbooks built using Python's standard library (`zipfile` + XML), including a **7-sheet Executive SBU Workbook** (SBU Summary + all 6 modules) for the HOD.
- **Security Hardening:** **HTTPS (TLS 1.2+)** enabled by default using an offline local Root CA + SAN-signed server certificate (`certs/`), `Secure` + `HttpOnly` + `SameSite=Lax` session cookies, HSTS header (`Strict-Transport-Security`), `pbkdf2:sha256` password hashing, random persisted `.secret_key`, CSRF token validation on all mutating endpoints, and parameterized SQL queries.

---

## Project Structure

```text
BEL QMS/
├── app.py                     # Flask backend, auth, RBAC enforcement, HTTPS LAN server
├── init_db.py                 # SQLite schema creation & realistic seed script
├── generate_cert.py           # Offline local Root CA + SAN TLS certificate generator
├── export_utils.py            # Zero-dependency CSV & native OOXML (.xlsx) generator
├── certs/                     # Local TLS certs (bel-qms-root-ca.crt, cert.pem, key.pem)
├── requirements.txt           # Minimal dependencies (Flask, Werkzeug)
├── database.db                # SQLite database (auto-created by init_db.py, WAL mode)
├── README.md                  # This offline deployment & operations guide
├── static/
│   ├── css/styles.css         # Offline deep-navy/slate corporate UI stylesheet
│   ├── img/
│   │   ├── bel-logo.svg       # Local BEL QMS radar emblem logo
│   │   └── favicon.svg        # Local favicon
│   └── js/
│       ├── common.js          # CSRF-aware fetch helper, modals, toasts, escaping
│       ├── charts.js          # Zero-dependency interactive SVG charts
│       ├── modules.js         # Shared column & form schemas for all 6 modules
│       ├── dept.js            # Department User dashboard controller
│       └── hod.js             # HOD / SBU executive dashboard controller
└── templates/
    ├── login.html             # Corporate offline login screen
    ├── dept_dashboard.html    # Department CRUD workspace with TSR tabs
    ├── hod_dashboard.html     # SBU overview, cards, comparison charts, drill-downs
    └── error.html             # Offline error page (403/404/500)
```

---

## Default Login Credentials

Run `python init_db.py` to initialize `database.db` and print the seeded accounts to the console:

| Role | Department | Username | Default Password |
| :--- | :--- | :--- | :--- |
| `HOD` | All (Quality Management SBU) | `hod_qm` | `BEL@hod2026` |
| `DEPT_USER` | New Radar Hanger | `nrh_user` | `BEL@nrh2026` |
| `DEPT_USER` | PCB Assembly | `pcba_user` | `BEL@pcba2026` |
| `DEPT_USER` | Transmitter Hanger | `txh_user` | `BEL@txh2026` |
| `DEPT_USER` | Fabrication | `fab_user` | `BEL@fab2026` |

> **Security Note:** Change all default passwords immediately after first login using the **Password** button in the bottom-left sidebar.

---

## Offline Installation (Using Local Python Wheels)

Because production air-gapped machines have no internet access, bundle the Python wheels once on a connected staging PC and transfer them via approved USB/media.

### Step 1: Download wheels on a connected PC
Match the Python version and OS of the target BEL intranet server (e.g., Windows 64-bit, Python 3.12+):

```bash
mkdir wheels
pip download -r requirements.txt -d ./wheels
```

*(Note: `requirements.txt` contains only `Flask` and `Werkzeug`, which pull `Jinja2`, `MarkupSafe`, `itsdangerous`, `click`, and `blinker` — typically under 1 MB total.)*

### Step 2: Install offline on the air-gapped server
Copy the project folder and the `wheels/` directory to the offline server, then run:

```bash
python -m pip install --no-index --find-links=./wheels -r requirements.txt
```

### Step 3: Initialize the database
```bash
python init_db.py
```
To wipe and re-seed fresh sample data at any time (development/testing only):
```bash
python init_db.py --reset
```

---

## Running on a Local LAN with HTTPS (`https://0.0.0.0:5000`)

HTTPS is **enabled by default** with TLS 1.2+, `Secure` session cookies, and HSTS.

Start the server:
```bash
python app.py
```

On startup, `app.py` loads `certs/cert.pem` and `certs/key.pem` (or auto-generates them using `generate_cert.py` if missing). It listens on `https://0.0.0.0:5000` with multi-threading enabled (`threaded=True`) and SQLite WAL mode for concurrent access across department PCs.

### Find the Server IP Address
- **Windows:** Open PowerShell/CMD and run `ipconfig` → note the **IPv4 Address** (e.g., `192.168.10.25`).
- **Linux:** Run `hostname -I`.

### Access from Other Department PCs
1. Allow inbound TCP port **5000** on the server's local firewall:
   - **Windows PowerShell (Admin):**
     ```powershell
     New-NetFirewallRule -DisplayName "BEL QMS Port 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -Profile Private,Domain
     ```
2. On any department PC on the same LAN, open a browser and visit:
   ```text
   https://<SERVER-IP>:5000
   ```
   Example: `https://192.168.1.33:5000`

### Remove the Browser Certificate Warning (100% Offline Trust)
Copy **only** `certs/bel-qms-root-ca.crt` (never copy `key.pem` or `bel-qms-root-ca.key`!) to each department PC and import it into Windows' Trusted Root Certification Authorities store (run PowerShell as Administrator):

```powershell
Import-Certificate -FilePath ".\bel-qms-root-ca.crt" -CertStoreLocation "Cert:\LocalMachine\Root"
```
Restart the browser and `https://<SERVER-IP>:5000` will show a valid padlock with zero warnings.

### Regenerating Certificates (if Server IP or Hostname Changes)
```bash
python generate_cert.py --reset --hostname qms.bel.internal --ip 192.168.10.25
```
If your IT team issues an official BEL Internal CA certificate, simply point `BEL_QMS_SSL_CERT` and `BEL_QMS_SSL_KEY` to those files.

### Optional: Production WSGI Server Behind Nginx / IIS
For heavier LAN loads (>20 concurrent users) or standard port `443`, terminate TLS at **Nginx / IIS / Apache** using BEL's internal CA certificate and forward to Waitress running locally on `127.0.0.1:5000`:
```powershell
$env:BEL_QMS_HTTP_ONLY="1"
$env:BEL_QMS_BEHIND_PROXY="1"
waitress-serve --listen=127.0.0.1:5000 --threads=8 app:app
```
*(In proxy mode, `SESSION_COOKIE_SECURE` should stay enabled on the proxy / HTTPS frontend; `BEL_QMS_BEHIND_PROXY=1` enables `ProxyFix` so Flask trusts `X-Forwarded-Proto: https`.)*

---

## Backing Up & Restoring `database.db`

Because the database runs in **SQLite WAL (Write-Ahead Logging)** mode, **always use SQLite's online backup API** rather than copying `database.db` blindly while the server is active (so `-wal` transactions are safely flushed).

### Safe Online Backup (PowerShell / Python — zero extra tools)
```bash
python -c "import sqlite3, datetime; src=sqlite3.connect('database.db'); dst=sqlite3.connect('backup_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S') + '.db'); src.backup(dst); dst.close(); src.close(); print('Backup complete')"
```

### Automating Daily Backups (Windows Task Scheduler)
1. Save the backup command above in `backup_db.bat` pointing to a separate drive or approved intranet backup share.
2. Create a daily trigger in **Task Scheduler** (e.g., 19:00 after shift end).
3. Retain at least the last 30 daily backups and periodically copy off-machine per BEL IT policy.

### Restoring from Backup
1. Stop the running `python app.py` server.
2. Move the old `database.db`, `database.db-wal`, and `database.db-shm` files to a temporary recovery folder.
3. Copy your chosen `backup_YYYYMMDD_HHMMSS.db` into the project root and rename it to `database.db`.
4. Restart `python app.py`.

---

## Environment Variables (Optional)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `BEL_QMS_SECRET_KEY` | Auto-generated `.secret_key` file | Strong random secret used to sign session cookies. |
| `BEL_QMS_PORT` | `5000` | TCP port the server listens on. |
| `BEL_QMS_SSL_CERT` | `certs/cert.pem` | Path to TLS certificate (PEM). |
| `BEL_QMS_SSL_KEY` | `certs/key.pem` | Path to TLS private key (PEM). |
| `BEL_QMS_HTTP_ONLY` | *(unset / HTTPS on)* | Set to `1` only for localhost debugging or when TLS is terminated by a reverse proxy. |
| `BEL_QMS_BEHIND_PROXY` | *(unset)* | Set to `1` when running behind Nginx/IIS/Apache so `X-Forwarded-Proto` is respected. |

---

## Troubleshooting

- **Port 5000 already in use:** Stop the existing Python process or change `port=5000` at the bottom of `app.py`.
- **Department PCs cannot reach the server:** Verify the firewall rule permits TCP `5000` on the Private/Domain profile and confirm the client PC can `ping <SERVER-IP>`.
- **Session invalidated after restart:** Ensure `.secret_key` in the project directory is writable/persisted, or set `BEL_QMS_SECRET_KEY`.
- **Resetting forgotten password (admin on server):**
  ```bash
  python -c "import sqlite3; from werkzeug.security import generate_password_hash; c=sqlite3.connect('database.db'); c.execute('UPDATE users SET password_hash=? WHERE username=?', (generate_password_hash('NewStrong@2026', method='pbkdf2:sha256'), 'nrh_user')); c.commit(); print('Updated')"
  ```
