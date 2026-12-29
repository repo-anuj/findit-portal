# FindIt – Smart Lost & Found Management System

A full-stack campus Lost & Found web application built as an **MCA Data Structures mini-project** demonstrating real-world integration of:

1. **Hash Table** using **Modulo Division** (`h(key) = key % table_size`) and **Linear Probing** (`h(key, i) = (h(key) + i) % table_size`) with tombstone deletion and dynamic prime-capacity resizing.
2. **Singly Linked List** (`Node(data, next)`) supporting Create, Display, Insertion (beginning, end, position), Deletion (first, last, position, by ID), Search/Traversal, and Node Counting.

## Quick Start (Linux)

```bash
cd FindIt
chmod +x run.sh
./run.sh
```

Or run manually:

```bash
cd FindIt
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

## Demo Accounts (Seeded Locally)

| Role | Email | Password |
|------|-------|----------|
| **Administrator** | `admin@findit.edu` | `Admin@12345` |
| **Student** | `aarav@findit.edu` | `Student@123` |
| **Student** | `priya@findit.edu` | `Student@123` |

> Tip: Override credentials or configuration via environment variables (`FINDIT_SECRET_KEY`, `FINDIT_ADMIN_EMAIL`, `FINDIT_ADMIN_PASSWORD`, `FINDIT_DATABASE_PATH`, `FINDIT_SEED_SAMPLE_DATA`, `FINDIT_PORT`).

## Running Automated Tests

```bash
cd FindIt
.venv/bin/python -m pytest -v
```

Test suites:
- `tests/test_hashing.py` – Modulo Division, Linear Probing, collision resolution, wrap-around, duplicates, tombstones, full table, auto-resizing.
- `tests/test_linked_list.py` – Empty/single/multi-node creation, insertion/deletion at beginning/end/position/by ID, traversal, search, node count.
- `tests/test_application.py` – End-to-end authentication, CSRF, backend RBAC, report lifecycle, image upload validation, Hash Table ID lookup vs. SQL filter, claim workflow, restart synchronization, and visualizer APIs.

## Project Structure

```text
FindIt/
├── app.py                     # Flask application factory, routes, RBAC, CSRF, Visualizer API
├── config.py                  # Environment-based configuration
├── database.py                # SQLite connection, schema init, and sample seed data
├── requirements.txt           # Python dependencies (Flask, Werkzeug, Pillow, pytest)
├── run.sh                     # Linux startup script
├── pytest.ini                 # Pytest config
├── README.md                  # Quick start guide
├── DOCUMENTATION.md           # Full MCA academic project documentation
├── algorithms/
│   ├── hashing.py             # Custom Hash Table (Modulo Division + Linear Probing)
│   └── linked_list.py         # Custom Singly Linked List (Node + traversal operations)
├── services/
│   ├── algorithm_service.py   # Thread-safe sync between SQLite and custom data structures
│   ├── report_service.py      # Report CRUD, Pillow image validation, hybrid search
│   └── claim_service.py       # Claim verification workflow and notifications
├── models/
│   └── schema.sql             # Normalized SQLite schema with FKs & indexes
├── templates/                 # Responsive Jinja2 HTML templates + SVG icon library
├── static/
│   ├── css/style.css          # Dark navy & blue SaaS design system
│   ├── js/main.js             # UI interactions, toasts, modals, tabs, upload preview
│   ├── js/visualizer.js       # Interactive Hash Table & Linked List animations
│   └── uploads/               # Validated item photographs
└── tests/                     # Automated unit & integration tests
```

## Academic Documentation

See [DOCUMENTATION.md](DOCUMENTATION.md) for the complete MCA project report including problem statement, objectives, system architecture, ER diagram, DFD, algorithm flowcharts, complexity analysis, test cases, and conclusion.
