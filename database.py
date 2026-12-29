"""SQLite database management and seed helpers for FindIt."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA_PATH = Path(__file__).resolve().parent / "models" / "schema.sql"

DEFAULT_CATEGORIES = [
    ("Identity Cards", "id-card"),
    ("Wallets", "wallet"),
    ("Mobile Phones", "smartphone"),
    ("Earphones & Headphones", "headphones"),
    ("Books & Notebooks", "book-open"),
    ("Keys", "key"),
    ("Watches", "watch"),
    ("Water Bottles", "droplets"),
    ("Bags & Backpacks", "backpack"),
    ("Electronic Accessories", "cpu"),
    ("Other Belongings", "package"),
]


def get_db(db_path: str | None = None) -> sqlite3.Connection:
    """Return a SQLite connection scoped to the current Flask request or standalone path."""
    if db_path is not None:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    if "db" not in g:
        target_path = current_app.config["DATABASE_PATH"]
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        conn = sqlite3.connect(target_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(exception: BaseException | None = None) -> None:
    """Close the request-scoped SQLite connection."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path: str, admin_email: str, admin_password: str, seed_sample_data: bool = True) -> None:
    """Initialize schema, default categories, default admin account, and optional sample data."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = get_db(db_path)
    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as schema_file:
            conn.executescript(schema_file.read())

        for category_name, icon in DEFAULT_CATEGORIES:
            conn.execute(
                "INSERT OR IGNORE INTO categories (category_name, icon) VALUES (?, ?)",
                (category_name, icon),
            )

        admin_row = conn.execute(
            "SELECT id FROM users WHERE email = ?", (admin_email.lower(),)
        ).fetchone()
        if admin_row is None:
            conn.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
                ("Campus Administrator", admin_email.lower(), generate_password_hash(admin_password)),
            )

        if seed_sample_data:
            _seed_sample_records(conn)

        conn.commit()
    finally:
        conn.close()


def _seed_sample_records(conn: sqlite3.Connection) -> None:
    """Insert realistic campus demo records when the database has no reports yet."""
    existing_reports = conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
    if existing_reports > 0:
        return

    demo_students = [
        ("Aarav Mehta", "aarav@findit.edu", "Student@123"),
        ("Priya Nair", "priya@findit.edu", "Student@123"),
        ("Rohan Sharma", "rohan@findit.edu", "Student@123"),
        ("Sneha Patel", "sneha@findit.edu", "Student@123"),
    ]
    user_ids = {}
    for name, email, password in demo_students:
        row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if row is None:
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'student')",
                (name, email, generate_password_hash(password)),
            )
            user_ids[email] = cur.lastrowid
        else:
            user_ids[email] = row["id"]

    sample_reports = [
        (
            "FI1001", user_ids["aarav@findit.edu"], "College ID Card – MCA Dept",
            "Identity Cards", "Blue lanyard with laminated university student ID card near the reading hall entrance.",
            "FOUND", "Central Library", "2026-12-27", "10:15",
            "Name starts with R, barcode ends in 482, small sticker on back of holder.",
            "Campus Email", "ACTIVE",
        ),
        (
            "FI1002", user_ids["priya@findit.edu"], "Black Leather Bi-fold Wallet",
            "Wallets", "Slim matte black leather wallet misplaced between lecture halls after morning class.",
            "LOST", "Academic Block A", "2026-12-26", "12:30",
            "Brown stitching inside card slot, contains metro pass and library slip.",
            "In-App Notification", "ACTIVE",
        ),
        (
            "FI1003", user_ids["rohan@findit.edu"], "Sony Wireless Earbuds Case",
            "Earphones & Headphones", "Compact charcoal charging case found on the back row desk of the computer lab.",
            "FOUND", "MCA Computer Lab 2", "2026-12-28", "14:45",
            "Scuff mark on hinge, tiny red dot painted on bottom, missing left silicone tip.",
            "Campus Email", "ACTIVE",
        ),
        (
            "FI1004", user_ids["sneha@findit.edu"], "Silver Chronograph Wristwatch",
            "Watches", "Classic stainless-steel wristwatch with dark blue dial left near the washbasin.",
            "LOST", "Student Cafeteria", "2026-12-25", "13:20",
            "Engraving on back plate '2024', slightly loose clasp pin.",
            "In-App Notification", "ACTIVE",
        ),
        (
            "FI1005", user_ids["aarav@findit.edu"], "Data Structures & Algorithms Textbook",
            "Books & Notebooks", "Hardcover textbook with spiral notebook tucked inside left at the seminar hall podium.",
            "FOUND", "Seminar Hall B", "2026-12-27", "16:10",
            "Sticky notes on Chapter 6 (Hashing), initials written on page 42.",
            "Campus Email", "ACTIVE",
        ),
        (
            "FI1006", user_ids["priya@findit.edu"], "Insulated Steel Water Bottle (750ml)",
            "Water Bottles", "Matte navy bottle with flip-top cap picked up beside the basketball bleachers.",
            "FOUND", "Sports Complex", "2026-12-28", "08:40",
            "Geometric mountain sticker near base, minor dent on lid rim.",
            "In-App Notification", "ACTIVE",
        ),
        (
            "FI1007", user_ids["rohan@findit.edu"], "Hostel Room & Bike Keychain",
            "Keys", "Set of three brass keys on a metallic ring with a green fabric tag.",
            "LOST", "Main Parking Lot", "2026-12-26", "09:05",
            "One key has a black rubber head cover, ring is bent slightly.",
            "Campus Email", "ACTIVE",
        ),
        (
            "FI1008", user_ids["sneha@findit.edu"], "65W USB-C Laptop Charger",
            "Electronic Accessories", "Compact black charging brick with braided Type-C cable left plugged under desk 14.",
            "FOUND", "MCA Computer Lab 1", "2026-12-24", "17:00",
            "Velcro tie wrapped with blue electrical tape on plug end.",
            "Campus Email", "RETURNED",
        ),
        (
            "FI1009", user_ids["aarav@findit.edu"], "Charcoal Laptop Backpack",
            "Bags & Backpacks", "15-inch water-resistant backpack containing rain cover and charger pouch.",
            "LOST", "Campus Bus Stop", "2026-12-28", "18:10",
            "Broken zipper pull on front pocket, yellow keychain loop on side handle.",
            "In-App Notification", "ACTIVE",
        ),
        (
            "FI1018", user_ids["priya@findit.edu"], "Smartphone – Navy Case",
            "Mobile Phones", "Android smartphone in matte navy silicone case turned in at the security desk.",
            "FOUND", "Main Gate Security", "2026-12-29", "09:30",
            "Lockscreen shows mountain wallpaper, hairline scratch near top corner.",
            "Campus Email", "ACTIVE",
        ),
    ]

    # Note: FI1001 and FI1018 deliberately share modulo 17 hash index (1001 % 17 = 15, 1018 % 17 = 15)
    # so the live Hash Table immediately showcases Linear Probing collision resolution!
    for report in sample_reports:
        conn.execute(
            """
            INSERT OR IGNORE INTO reports (
                report_id, user_id, item_name, category, description, report_type,
                location, report_date, approximate_time, identifying_features,
                contact_preference, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            report,
        )

    # One pending sample claim for demonstration on the Admin Dashboard.
    conn.execute(
        """
        INSERT INTO claims (report_id, user_id, ownership_description, contact_preference, status)
        VALUES (?, ?, ?, ?, 'PENDING')
        """,
        (
            "FI1003",
            user_ids["priya@findit.edu"],
            "It has a tiny red dot on the bottom of the case and I lost the left silicone tip last week.",
            "priya@findit.edu",
        ),
    )

    conn.execute(
        """
        INSERT INTO notifications (user_id, message, link, is_read)
        VALUES (?, ?, ?, 0)
        """,
        (
            user_ids["priya@findit.edu"],
            "Your claim for report FI1003 (Sony Wireless Earbuds Case) is currently pending admin review.",
            "/my-claims",
        ),
    )
