"""Report CRUD, image upload validation, and hybrid search service."""

from __future__ import annotations

import os
import re
import uuid
from datetime import datetime
from typing import Optional

from PIL import Image, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from algorithms.hashing import extract_numeric_key
from database import get_db
from services.algorithm_service import AlgorithmManager

REPORT_ID_QUERY_RE = re.compile(r"^(?:FI)?(\d+)$", re.IGNORECASE)


def generate_next_report_id() -> str:
    """Generate the next sequential Report ID such as FI1019."""
    db = get_db()
    rows = db.execute("SELECT report_id FROM reports").fetchall()
    max_num = 1000
    for row in rows:
        try:
            num = extract_numeric_key(row["report_id"])
            if num > max_num:
                max_num = num
        except ValueError:
            continue
    return f"FI{max_num + 1}"


def save_uploaded_image(
    file_storage: Optional[FileStorage],
    upload_folder: str,
    allowed_extensions: set[str],
    allowed_mime_types: set[str],
) -> tuple[str, Optional[str]]:
    """Validate and safely persist an uploaded image using Pillow.

    Returns:
        (saved_filename, error_message)
    """
    if file_storage is None or not file_storage.filename:
        return "", None

    original_name = secure_filename(file_storage.filename)
    if "." not in original_name:
        return "", "Uploaded file must have a valid image extension (.png, .jpg, .jpeg, .webp)."

    ext = original_name.rsplit(".", 1)[1].lower()
    if ext not in allowed_extensions:
        return "", "Only PNG, JPG, JPEG, and WEBP images are allowed."

    if file_storage.mimetype and file_storage.mimetype.lower() not in allowed_mime_types:
        return "", "Invalid image MIME type detected."

    try:
        file_storage.stream.seek(0)
        with Image.open(file_storage.stream) as img:
            img.verify()
        file_storage.stream.seek(0)
    except (UnidentifiedImageError, OSError, ValueError):
        return "", "The uploaded file is not a valid or readable image."

    os.makedirs(upload_folder, exist_ok=True)
    safe_filename = f"{uuid.uuid4().hex}.{ext}"
    destination = os.path.join(upload_folder, safe_filename)

    # Re-encode through Pillow to strip metadata and ensure clean output.
    with Image.open(file_storage.stream) as img:
        img.thumbnail((1200, 1200))
        if ext in ("jpg", "jpeg") and img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        save_format = "JPEG" if ext in ("jpg", "jpeg") else ext.upper()
        img.save(destination, format=save_format, optimize=True)

    return safe_filename, None


def delete_uploaded_image(filename: str, upload_folder: str) -> None:
    """Safely remove an old image file if it exists inside the upload folder."""
    if not filename:
        return
    clean_name = os.path.basename(filename)
    path = os.path.join(upload_folder, clean_name)
    if os.path.isfile(path):
        try:
            os.remove(path)
        except OSError:
            pass


def validate_report_form(form_data: dict, valid_categories: set[str]) -> tuple[dict, list[str]]:
    """Validate report creation/edit inputs and return cleaned values plus errors."""
    errors = []
    item_name = form_data.get("item_name", "").strip()
    category = form_data.get("category", "").strip()
    description = form_data.get("description", "").strip()
    location = form_data.get("location", "").strip()
    report_date = form_data.get("report_date", "").strip()
    approximate_time = form_data.get("approximate_time", "").strip()
    identifying_features = form_data.get("identifying_features", "").strip()
    contact_preference = form_data.get("contact_preference", "Campus Email").strip()

    if len(item_name) < 3 or len(item_name) > 100:
        errors.append("Item name must be between 3 and 100 characters.")
    if category not in valid_categories:
        errors.append("Please select a valid item category.")
    if len(description) < 10 or len(description) > 1000:
        errors.append("Description must be between 10 and 1000 characters.")
    if len(location) < 2 or len(location) > 120:
        errors.append("Location must be between 2 and 120 characters.")
    if not report_date:
        errors.append("Please provide the date.")
    else:
        try:
            datetime.strptime(report_date, "%Y-%m-%d")
        except ValueError:
            errors.append("Date must be in YYYY-MM-DD format.")
    if len(identifying_features) > 600:
        errors.append("Identifying features must be under 600 characters.")
    if contact_preference not in {"Campus Email", "In-App Notification", "Admin Desk Pickup"}:
        contact_preference = "Campus Email"

    cleaned = {
        "item_name": item_name,
        "category": category,
        "description": description,
        "location": location,
        "report_date": report_date,
        "approximate_time": approximate_time[:20],
        "identifying_features": identifying_features,
        "contact_preference": contact_preference,
    }
    return cleaned, errors


def create_report(
    user_id: int,
    report_type: str,
    cleaned_data: dict,
    image_filename: str,
    algo_manager: AlgorithmManager,
) -> tuple[dict, dict]:
    """Persist a new report in SQLite and synchronize HashTable + SinglyLinkedList."""
    db = get_db()
    report_id = generate_next_report_id()
    db.execute(
        """
        INSERT INTO reports (
            report_id, user_id, item_name, category, description, report_type,
            location, report_date, approximate_time, identifying_features,
            contact_preference, image_filename, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')
        """,
        (
            report_id,
            user_id,
            cleaned_data["item_name"],
            cleaned_data["category"],
            cleaned_data["description"],
            report_type,
            cleaned_data["location"],
            cleaned_data["report_date"],
            cleaned_data["approximate_time"],
            cleaned_data["identifying_features"],
            cleaned_data["contact_preference"],
            image_filename,
        ),
    )
    db.execute(
        "INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
        (
            user_id,
            f"Your {report_type.lower()} report {report_id} ({cleaned_data['item_name']}) is now live.",
            f"/items/{report_id}",
        ),
    )
    db.commit()

    row = db.execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone()
    sync_info = algo_manager.register_new_report(row)
    return dict(row), sync_info


def update_report(
    report_id: str,
    cleaned_data: dict,
    image_filename: Optional[str],
    algo_manager: AlgorithmManager,
) -> dict:
    """Update an existing report in SQLite and mirror changes into data structures."""
    db = get_db()
    if image_filename is not None:
        db.execute(
            """
            UPDATE reports
            SET item_name = ?, category = ?, description = ?, location = ?,
                report_date = ?, approximate_time = ?, identifying_features = ?,
                contact_preference = ?, image_filename = ?, updated_at = CURRENT_TIMESTAMP
            WHERE report_id = ?
            """,
            (
                cleaned_data["item_name"],
                cleaned_data["category"],
                cleaned_data["description"],
                cleaned_data["location"],
                cleaned_data["report_date"],
                cleaned_data["approximate_time"],
                cleaned_data["identifying_features"],
                cleaned_data["contact_preference"],
                image_filename,
                report_id,
            ),
        )
    else:
        db.execute(
            """
            UPDATE reports
            SET item_name = ?, category = ?, description = ?, location = ?,
                report_date = ?, approximate_time = ?, identifying_features = ?,
                contact_preference = ?, updated_at = CURRENT_TIMESTAMP
            WHERE report_id = ?
            """,
            (
                cleaned_data["item_name"],
                cleaned_data["category"],
                cleaned_data["description"],
                cleaned_data["location"],
                cleaned_data["report_date"],
                cleaned_data["approximate_time"],
                cleaned_data["identifying_features"],
                cleaned_data["contact_preference"],
                report_id,
            ),
        )
    db.commit()
    row = db.execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone()
    algo_manager.sync_updated_report(row)
    return dict(row)


def delete_report(report_id: str, upload_folder: str, algo_manager: AlgorithmManager) -> bool:
    """Delete a report from SQLite, remove its image, and sync both data structures."""
    db = get_db()
    row = db.execute("SELECT image_filename FROM reports WHERE report_id = ?", (report_id,)).fetchone()
    if row is None:
        return False
    db.execute("DELETE FROM reports WHERE report_id = ?", (report_id,))
    db.commit()
    delete_uploaded_image(row["image_filename"], upload_folder)
    algo_manager.remove_report(report_id)
    return True


def is_report_id_query(query: str) -> bool:
    """Return True when the search query matches a Report ID format (e.g. FI1001 or 1001)."""
    return bool(query and REPORT_ID_QUERY_RE.match(query.strip()))


def search_reports(
    query: str,
    category: str,
    report_type: str,
    location: str,
    status: str,
    page: int,
    per_page: int,
    algo_manager: AlgorithmManager,
) -> dict:
    """Search reports using Hash Table for Report ID queries and SQL for other filters."""
    db = get_db()
    clean_query = query.strip()

    # Exact Report ID lookup ALWAYS routes through our custom Hash Table!
    if is_report_id_query(clean_query):
        ht_result = algo_manager.lookup_report_by_id(clean_query)
        matched_items = []
        if ht_result["found"]:
            found_id = ht_result["value"]["report_id"]
            row = db.execute("SELECT * FROM reports WHERE report_id = ?", (found_id,)).fetchone()
            if row is not None:
                # Honor any additional dropdown filters if the user combined them.
                matches_filters = (
                    (not category or row["category"] == category)
                    and (not report_type or row["report_type"] == report_type)
                    and (not location or location.lower() in row["location"].lower())
                    and (not status or row["status"] == status)
                )
                if matches_filters:
                    matched_items.append(dict(row))

        return {
            "items": matched_items,
            "total": len(matched_items),
            "page": 1,
            "total_pages": 1,
            "search_method": "hash_table",
            "search_meta": {
                "label": "Custom Hash Table Lookup (Modulo Division + Linear Probing)",
                "message": ht_result["message"],
                "hash_index": ht_result.get("hash_index"),
                "final_index": ht_result.get("final_index"),
                "probes": ht_result.get("probes"),
                "key": ht_result.get("key"),
                "found": ht_result.get("found"),
            },
        }

    # Multi-field keyword / category / location / type / status filtering uses parameterized SQL.
    clauses = []
    params = []
    if clean_query:
        like_term = f"%{clean_query}%"
        clauses.append("(item_name LIKE ? OR description LIKE ? OR location LIKE ? OR category LIKE ?)")
        params.extend([like_term, like_term, like_term, like_term])
    if category:
        clauses.append("category = ?")
        params.append(category)
    if report_type in ("LOST", "FOUND"):
        clauses.append("report_type = ?")
        params.append(report_type)
    if location:
        clauses.append("location LIKE ?")
        params.append(f"%{location.strip()}%")
    if status in ("ACTIVE", "CLAIMED", "RETURNED", "CLOSED"):
        clauses.append("status = ?")
        params.append(status)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    total = db.execute(f"SELECT COUNT(*) FROM reports {where_sql}", params).fetchone()[0]
    total_pages = max(1, (total + per_page - 1) // per_page)
    safe_page = max(1, min(page, total_pages))
    offset = (safe_page - 1) * per_page

    rows = db.execute(
        f"SELECT * FROM reports {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?",
        [*params, per_page, offset],
    ).fetchall()

    return {
        "items": [dict(r) for r in rows],
        "total": total,
        "page": safe_page,
        "total_pages": total_pages,
        "search_method": "sql_filter" if (clean_query or category or report_type or location or status) else "all",
        "search_meta": {
            "label": "SQLite Parameterized Query" if (clean_query or category or report_type or location or status) else "All Campus Reports",
            "message": (
                f"Showing {total} matching report(s) via parameterized SQL filter."
                if (clean_query or category or report_type or location or status)
                else f"Browsing all {total} reports. Enter a Report ID (e.g., FI1001) to trigger Hash Table O(1) lookup."
            ),
        },
    }
