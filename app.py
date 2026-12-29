"""FindIt – Smart Lost & Found Management System (Flask Application)."""

from __future__ import annotations

import hmac
import os
import re
import secrets
from functools import wraps
from typing import Any, Callable, Optional

from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from database import close_db, get_db, init_db
from services.algorithm_service import AlgorithmManager
from services.claim_service import mark_report_returned, review_claim, submit_claim
from services.report_service import (
    create_report,
    delete_report,
    delete_uploaded_image,
    save_uploaded_image,
    search_reports,
    update_report,
    validate_report_form,
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def create_app(config_class: type[Config] = Config, overrides: Optional[dict] = None) -> Flask:
    """Application factory that initializes SQLite and rebuilds in-memory data structures."""
    app = Flask(__name__)
    app.config.from_object(config_class)
    if overrides:
        app.config.update(overrides)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(os.path.dirname(app.config["DATABASE_PATH"]), exist_ok=True)

    # Initialize SQLite schema, default categories, admin user, and optional sample records.
    init_db(
        db_path=app.config["DATABASE_PATH"],
        admin_email=app.config["ADMIN_EMAIL"],
        admin_password=app.config["ADMIN_PASSWORD"],
        seed_sample_data=app.config["SEED_SAMPLE_DATA"],
    )

    # Rebuild custom Hash Table & Singly Linked List from SQLite on startup.
    algo_manager = AlgorithmManager(
        initial_hash_size=app.config["HASH_TABLE_INITIAL_SIZE"],
        load_factor_threshold=app.config["HASH_TABLE_LOAD_FACTOR_THRESHOLD"],
    )
    algo_manager.rebuild_from_database(app.config["DATABASE_PATH"])
    app.extensions["algo_manager"] = algo_manager

    app.teardown_appcontext(close_db)

    # ------------------------------------------------------------------
    # Security helpers: CSRF Protection, Auth, RBAC
    # ------------------------------------------------------------------
    def get_csrf_token() -> str:
        if "_csrf_token" not in session:
            session["_csrf_token"] = secrets.token_hex(24)
        return session["_csrf_token"]

    def verify_csrf() -> bool:
        expected = session.get("_csrf_token")
        if not expected:
            return False
        provided = (
            request.form.get("csrf_token")
            or request.headers.get("X-CSRF-Token")
            or ""
        )
        return hmac.compare_digest(expected, provided)

    @app.before_request
    def load_logged_in_user_and_check_csrf() -> Any:
        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
            g.unread_notifications = 0
            g.notifications = []
        else:
            db = get_db()
            row = db.execute(
                "SELECT id, name, email, role, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            g.user = dict(row) if row else None
            if g.user is None:
                session.clear()
                g.unread_notifications = 0
                g.notifications = []
            else:
                g.unread_notifications = db.execute(
                    "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0",
                    (user_id,),
                ).fetchone()[0]
                g.notifications = [
                    dict(n)
                    for n in db.execute(
                        "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 8",
                        (user_id,),
                    ).fetchall()
                ]

        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not verify_csrf():
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Invalid or missing CSRF token."}), 403
                abort(403, description="Security validation failed (invalid CSRF token). Please refresh and try again.")

    @app.after_request
    def apply_security_headers(response: Any) -> Any:
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.context_processor
    def inject_globals() -> dict:
        return {
            "csrf_token": get_csrf_token,
            "current_user": g.user,
            "unread_notifications": g.unread_notifications,
            "header_notifications": g.notifications,
            "is_admin": bool(g.user and g.user["role"] == "admin"),
        }

    def login_required(view: Callable) -> Callable:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if g.user is None:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)
        return wrapped

    def admin_required(view: Callable) -> Callable:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if g.user is None:
                flash("Please log in as an administrator to access that page.", "warning")
                return redirect(url_for("login", next=request.path))
            if g.user["role"] != "admin":
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Administrator privileges required."}), 403
                abort(403, description="Administrator access is required for this page.")
            return view(*args, **kwargs)
        return wrapped

    def get_categories() -> list[dict]:
        db = get_db()
        return [
            dict(r)
            for r in db.execute(
                "SELECT id, category_name, icon FROM categories ORDER BY category_name ASC"
            ).fetchall()
        ]

    # ------------------------------------------------------------------
    # Error Handlers
    # ------------------------------------------------------------------
    @app.errorhandler(403)
    def forbidden(error: Any) -> tuple[str, int]:
        return render_template("error.html", code=403, title="Access Denied", message=str(error.description)), 403

    @app.errorhandler(404)
    def not_found(error: Any) -> tuple[str, int]:
        return render_template("error.html", code=404, title="Page Not Found", message="The resource you are looking for does not exist."), 404

    @app.errorhandler(413)
    def file_too_large(error: Any) -> tuple[str, int]:
        return render_template("error.html", code=413, title="File Too Large", message="Uploaded image exceeds the 5 MB limit."), 413

    # ------------------------------------------------------------------
    # Public & Guest Pages
    # ------------------------------------------------------------------
    @app.route("/")
    def index() -> str:
        db = get_db()
        stats = {
            "total": db.execute("SELECT COUNT(*) FROM reports").fetchone()[0],
            "lost": db.execute("SELECT COUNT(*) FROM reports WHERE report_type = 'LOST'").fetchone()[0],
            "found": db.execute("SELECT COUNT(*) FROM reports WHERE report_type = 'FOUND'").fetchone()[0],
            "returned": db.execute("SELECT COUNT(*) FROM reports WHERE status = 'RETURNED'").fetchone()[0],
        }
        # Fetch active items by traversing our live Singly Linked List!
        active_list_items = algo_manager.get_active_reports_from_list()[:6]
        categories = get_categories()
        cat_counts = {
            r["category"]: r["cnt"]
            for r in db.execute(
                "SELECT category, COUNT(*) AS cnt FROM reports GROUP BY category"
            ).fetchall()
        }
        for cat in categories:
            cat["count"] = cat_counts.get(cat["category_name"], 0)
        return render_template(
            "index.html",
            stats=stats,
            recent_items=active_list_items,
            categories=categories,
            ds_metrics=algo_manager.get_live_metrics(),
        )

    @app.route("/browse")
    def browse() -> str:
        query = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()
        report_type = request.args.get("type", "").strip().upper()
        location = request.args.get("location", "").strip()
        status = request.args.get("status", "").strip().upper()
        try:
            page = int(request.args.get("page", "1"))
        except ValueError:
            page = 1

        results = search_reports(
            query=query,
            category=category,
            report_type=report_type,
            location=location,
            status=status,
            page=page,
            per_page=app.config["ITEMS_PER_PAGE"],
            algo_manager=algo_manager,
        )
        db = get_db()
        locations = [
            r["location"]
            for r in db.execute("SELECT DISTINCT location FROM reports ORDER BY location ASC").fetchall()
        ]
        return render_template(
            "browse.html",
            results=results,
            categories=get_categories(),
            locations=locations,
            filters={
                "q": query,
                "category": category,
                "type": report_type,
                "location": location,
                "status": status,
            },
        )

    @app.route("/items/<report_id>")
    def item_details(report_id: str) -> str:
        rid = report_id.strip().upper()
        # Look up report via our custom Hash Table first to demonstrate real-world usage.
        hash_lookup = algo_manager.lookup_report_by_id(rid)
        db = get_db()
        row = db.execute(
            """
            SELECT r.*, u.name AS reporter_name
            FROM reports r
            JOIN users u ON r.user_id = u.id
            WHERE r.report_id = ?
            """,
            (rid,),
        ).fetchone()
        if row is None:
            abort(404)

        item = dict(row)
        can_view_sensitive = bool(
            g.user and (g.user["role"] == "admin" or g.user["id"] == item["user_id"])
        )
        existing_claim = None
        if g.user:
            c_row = db.execute(
                "SELECT * FROM claims WHERE report_id = ? AND user_id = ? ORDER BY id DESC LIMIT 1",
                (rid, g.user["id"]),
            ).fetchone()
            existing_claim = dict(c_row) if c_row else None

        claim_count = db.execute(
            "SELECT COUNT(*) FROM claims WHERE report_id = ?", (rid,)
        ).fetchone()[0]

        return render_template(
            "item_details.html",
            item=item,
            hash_lookup=hash_lookup,
            can_view_sensitive=can_view_sensitive,
            existing_claim=existing_claim,
            claim_count=claim_count,
        )

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------
    @app.route("/register", methods=["GET", "POST"])
    def register() -> Any:
        if g.user is not None:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            errors = []
            if len(name) < 2 or len(name) > 80:
                errors.append("Full name must be between 2 and 80 characters.")
            if not EMAIL_RE.match(email):
                errors.append("Please enter a valid email address.")
            if len(password) < 6:
                errors.append("Password must be at least 6 characters long.")
            if password != confirm_password:
                errors.append("Passwords do not match.")

            db = get_db()
            if not errors:
                existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
                if existing:
                    errors.append("An account with this email already exists.")

            if errors:
                for err in errors:
                    flash(err, "danger")
                return render_template("register.html", form={"name": name, "email": email}), 400

            cur = db.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'student')",
                (name, email, generate_password_hash(password)),
            )
            db.execute(
                "INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
                (cur.lastrowid, "Welcome to FindIt! Browse listings or submit a lost/found report.", "/dashboard"),
            )
            db.commit()
            flash("Account created successfully! Please log in.", "success")
            return redirect(url_for("login"))

        return render_template("register.html", form={})

    @app.route("/login", methods=["GET", "POST"])
    def login() -> Any:
        if g.user is not None:
            return redirect(url_for("admin_dashboard" if g.user["role"] == "admin" else "dashboard"))

        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            db = get_db()
            user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

            if user is None or not check_password_hash(user["password_hash"], password):
                flash("Invalid email or password.", "danger")
                return render_template("login.html", email=email), 401

            session.clear()
            session["user_id"] = user["id"]
            session["_csrf_token"] = secrets.token_hex(24)
            flash(f"Welcome back, {user['name']}!", "success")

            next_url = request.args.get("next", "")
            if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("admin_dashboard" if user["role"] == "admin" else "dashboard"))

        return render_template("login.html", email="")

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout() -> Any:
        session.clear()
        flash("You have been logged out safely.", "info")
        return redirect(url_for("index"))

    # ------------------------------------------------------------------
    # Student / Authenticated User Pages
    # ------------------------------------------------------------------
    @app.route("/dashboard")
    @login_required
    def dashboard() -> str:
        db = get_db()
        uid = g.user["id"]
        stats = {
            "total": db.execute("SELECT COUNT(*) FROM reports").fetchone()[0],
            "lost": db.execute("SELECT COUNT(*) FROM reports WHERE report_type = 'LOST'").fetchone()[0],
            "found": db.execute("SELECT COUNT(*) FROM reports WHERE report_type = 'FOUND'").fetchone()[0],
            "returned": db.execute("SELECT COUNT(*) FROM reports WHERE status = 'RETURNED'").fetchone()[0],
            "my_reports": db.execute("SELECT COUNT(*) FROM reports WHERE user_id = ?", (uid,)).fetchone()[0],
            "pending_claims": db.execute(
                "SELECT COUNT(*) FROM claims WHERE user_id = ? AND status = 'PENDING'", (uid,)
            ).fetchone()[0],
        }
        # Recent active items retrieved by traversing the custom Singly Linked List.
        recent_reports = algo_manager.get_active_reports_from_list()[:6]
        recent_notifications = [
            dict(n)
            for n in db.execute(
                "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 6", (uid,)
            ).fetchall()
        ]
        return render_template(
            "dashboard.html",
            stats=stats,
            recent_reports=recent_reports,
            recent_notifications=recent_notifications,
            ds_metrics=algo_manager.get_live_metrics(),
        )

    @app.route("/report/lost", methods=["GET", "POST"])
    @login_required
    def report_lost() -> Any:
        return _handle_report_form("LOST")

    @app.route("/report/found", methods=["GET", "POST"])
    @login_required
    def report_found() -> Any:
        return _handle_report_form("FOUND")

    def _handle_report_form(report_type: str) -> Any:
        categories = get_categories()
        valid_names = {c["category_name"] for c in categories}
        if request.method == "POST":
            cleaned, errors = validate_report_form(request.form, valid_names)
            image_filename = ""
            if not errors:
                image_filename, img_err = save_uploaded_image(
                    request.files.get("image"),
                    app.config["UPLOAD_FOLDER"],
                    app.config["ALLOWED_EXTENSIONS"],
                    app.config["ALLOWED_MIME_TYPES"],
                )
                if img_err:
                    errors.append(img_err)

            if errors:
                for err in errors:
                    flash(err, "danger")
                return render_template(
                    "report.html",
                    report_type=report_type,
                    categories=categories,
                    form=request.form,
                    editing=False,
                ), 400

            created, sync_info = create_report(
                user_id=g.user["id"],
                report_type=report_type,
                cleaned_data=cleaned,
                image_filename=image_filename,
                algo_manager=algo_manager,
            )
            ht = sync_info["hash_result"]
            flash(
                f"Report {created['report_id']} created! "
                f"Hash Table stored key {ht['key']} at slot {ht['final_index']} "
                f"(h({ht['key']}) = {ht['hash_index']}, {ht['collisions']} collision(s)) "
                "and added to the active Singly Linked List.",
                "success",
            )
            return redirect(url_for("item_details", report_id=created["report_id"]))

        return render_template(
            "report.html",
            report_type=report_type,
            categories=categories,
            form={},
            editing=False,
        )

    @app.route("/reports/<report_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_report(report_id: str) -> Any:
        rid = report_id.strip().upper()
        db = get_db()
        row = db.execute("SELECT * FROM reports WHERE report_id = ?", (rid,)).fetchone()
        if row is None:
            abort(404)
        # Ownership check (backend RBAC).
        if row["user_id"] != g.user["id"] and g.user["role"] != "admin":
            abort(403, description="You can only edit your own reports.")
        if row["status"] == "RETURNED" and g.user["role"] != "admin":
            flash("Returned reports cannot be edited.", "warning")
            return redirect(url_for("my_reports"))

        categories = get_categories()
        valid_names = {c["category_name"] for c in categories}
        if request.method == "POST":
            cleaned, errors = validate_report_form(request.form, valid_names)
            new_image_filename = None
            uploaded = request.files.get("image")
            if not errors and uploaded and uploaded.filename:
                saved_name, img_err = save_uploaded_image(
                    uploaded,
                    app.config["UPLOAD_FOLDER"],
                    app.config["ALLOWED_EXTENSIONS"],
                    app.config["ALLOWED_MIME_TYPES"],
                )
                if img_err:
                    errors.append(img_err)
                else:
                    new_image_filename = saved_name

            if errors:
                for err in errors:
                    flash(err, "danger")
                return render_template(
                    "report.html",
                    report_type=row["report_type"],
                    categories=categories,
                    form=request.form,
                    editing=True,
                    report_id=rid,
                ), 400

            old_image = row["image_filename"]
            update_report(rid, cleaned, new_image_filename, algo_manager)
            if new_image_filename is not None and old_image:
                delete_uploaded_image(old_image, app.config["UPLOAD_FOLDER"])
            flash(f"Report {rid} updated and synchronized.", "success")
            return redirect(url_for("item_details", report_id=rid))

        return render_template(
            "report.html",
            report_type=row["report_type"],
            categories=categories,
            form=dict(row),
            editing=True,
            report_id=rid,
        )

    @app.route("/reports/<report_id>/delete", methods=["POST"])
    @login_required
    def remove_report_route(report_id: str) -> Any:
        rid = report_id.strip().upper()
        db = get_db()
        row = db.execute("SELECT * FROM reports WHERE report_id = ?", (rid,)).fetchone()
        if row is None:
            abort(404)
        if row["user_id"] != g.user["id"] and g.user["role"] != "admin":
            abort(403, description="You can only delete your own reports.")

        delete_report(rid, app.config["UPLOAD_FOLDER"], algo_manager)
        flash(
            f"Report {rid} permanently deleted from SQLite, marked as tombstone in the Hash Table, "
            "and removed from the Singly Linked List.",
            "info",
        )
        if request.form.get("next") == "admin" and g.user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("my_reports"))

    @app.route("/my-reports")
    @login_required
    def my_reports() -> str:
        db = get_db()
        reports = [
            dict(r)
            for r in db.execute(
                """
                SELECT r.*,
                       (SELECT COUNT(*) FROM claims c WHERE c.report_id = r.report_id AND c.status = 'PENDING') AS pending_claims
                FROM reports r
                WHERE r.user_id = ?
                ORDER BY r.id DESC
                """,
                (g.user["id"],),
            ).fetchall()
        ]
        return render_template("my_reports.html", reports=reports)

    @app.route("/items/<report_id>/claim", methods=["POST"])
    @login_required
    def claim_item(report_id: str) -> Any:
        rid = report_id.strip().upper()
        ok, message = submit_claim(
            report_id=rid,
            user_id=g.user["id"],
            ownership_description=request.form.get("ownership_description", ""),
            contact_preference=request.form.get("contact_preference", ""),
        )
        flash(message, "success" if ok else "danger")
        return redirect(url_for("item_details", report_id=rid))

    @app.route("/my-claims")
    @login_required
    def my_claims() -> str:
        db = get_db()
        claims = [
            dict(c)
            for c in db.execute(
                """
                SELECT c.*, r.item_name, r.category, r.location, r.report_type, r.status AS report_status
                FROM claims c
                JOIN reports r ON c.report_id = r.report_id
                WHERE c.user_id = ?
                ORDER BY c.id DESC
                """,
                (g.user["id"],),
            ).fetchall()
        ]
        return render_template("my_claims.html", claims=claims)

    @app.route("/notifications/mark-read", methods=["POST"])
    @login_required
    def mark_notifications_read() -> Any:
        db = get_db()
        db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (g.user["id"],))
        db.commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return jsonify({"success": True})
        flash("All notifications marked as read.", "info")
        return redirect(request.referrer or url_for("dashboard"))

    # ------------------------------------------------------------------
    # Administrator Routes (Strict Backend RBAC)
    # ------------------------------------------------------------------
    @app.route("/admin")
    @admin_required
    def admin_dashboard() -> str:
        db = get_db()
        stats = {
            "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "reports": db.execute("SELECT COUNT(*) FROM reports").fetchone()[0],
            "lost": db.execute("SELECT COUNT(*) FROM reports WHERE report_type = 'LOST'").fetchone()[0],
            "found": db.execute("SELECT COUNT(*) FROM reports WHERE report_type = 'FOUND'").fetchone()[0],
            "pending_claims": db.execute("SELECT COUNT(*) FROM claims WHERE status = 'PENDING'").fetchone()[0],
            "approved_claims": db.execute("SELECT COUNT(*) FROM claims WHERE status = 'APPROVED'").fetchone()[0],
            "returned": db.execute("SELECT COUNT(*) FROM reports WHERE status = 'RETURNED'").fetchone()[0],
        }
        users = [
            dict(u)
            for u in db.execute(
                """
                SELECT u.id, u.name, u.email, u.role, u.created_at,
                       (SELECT COUNT(*) FROM reports r WHERE r.user_id = u.id) AS report_count,
                       (SELECT COUNT(*) FROM claims c WHERE c.user_id = u.id) AS claim_count
                FROM users u ORDER BY u.id DESC
                """
            ).fetchall()
        ]
        reports = [
            dict(r)
            for r in db.execute(
                """
                SELECT r.*, u.name AS reporter_name
                FROM reports r JOIN users u ON r.user_id = u.id
                ORDER BY r.id DESC
                """
            ).fetchall()
        ]
        claims = [
            dict(c)
            for c in db.execute(
                """
                SELECT c.*, u.name AS claimant_name, u.email AS claimant_email,
                       r.item_name, r.report_type, r.status AS report_status
                FROM claims c
                JOIN users u ON c.user_id = u.id
                JOIN reports r ON c.report_id = r.report_id
                ORDER BY CASE WHEN c.status = 'PENDING' THEN 0 ELSE 1 END, c.id DESC
                """
            ).fetchall()
        ]
        categories = get_categories()
        return render_template(
            "admin_dashboard.html",
            stats=stats,
            users=users,
            reports=reports,
            claims=claims,
            categories=categories,
            ds_metrics=algo_manager.get_live_metrics(),
        )

    @app.route("/admin/claims/<int:claim_id>/review", methods=["POST"])
    @admin_required
    def admin_review_claim(claim_id: int) -> Any:
        decision = request.form.get("decision", "").upper()
        remarks = request.form.get("admin_remarks", "")
        ok, message = review_claim(claim_id, decision, remarks, algo_manager)
        flash(message, "success" if ok else "danger")
        return redirect(url_for("admin_dashboard") + "#claims-tab")

    @app.route("/admin/reports/<report_id>/return", methods=["POST"])
    @admin_required
    def admin_mark_returned(report_id: str) -> Any:
        rid = report_id.strip().upper()
        ok, message = mark_report_returned(rid, algo_manager)
        flash(message, "success" if ok else "danger")
        return redirect(url_for("admin_dashboard") + "#reports-tab")

    @app.route("/admin/users/<int:user_id>/toggle-role", methods=["POST"])
    @admin_required
    def admin_toggle_role(user_id: int) -> Any:
        if user_id == g.user["id"]:
            flash("You cannot change your own administrator role.", "warning")
            return redirect(url_for("admin_dashboard") + "#users-tab")
        db = get_db()
        target = db.execute("SELECT id, name, role FROM users WHERE id = ?", (user_id,)).fetchone()
        if target is None:
            abort(404)
        new_role = "student" if target["role"] == "admin" else "admin"
        db.execute("UPDATE users SET role = ? WHERE id = ?", (new_role, user_id))
        db.commit()
        flash(f"Updated {target['name']}'s role to {new_role}.", "success")
        return redirect(url_for("admin_dashboard") + "#users-tab")

    @app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
    @admin_required
    def admin_delete_user(user_id: int) -> Any:
        if user_id == g.user["id"]:
            flash("You cannot delete your own active administrator account.", "warning")
            return redirect(url_for("admin_dashboard") + "#users-tab")
        db = get_db()
        target = db.execute("SELECT id, name FROM users WHERE id = ?", (user_id,)).fetchone()
        if target is None:
            abort(404)
        user_images = [
            r["image_filename"]
            for r in db.execute("SELECT image_filename FROM reports WHERE user_id = ?", (user_id,)).fetchall()
        ]
        db.execute("DELETE FROM users WHERE id = ?", (user_id,))
        db.commit()
        for img in user_images:
            delete_uploaded_image(img, app.config["UPLOAD_FOLDER"])
        # Rebuild live structures after cascading report deletion.
        algo_manager.rebuild_from_database(app.config["DATABASE_PATH"])
        flash(f"Removed user {target['name']} and resynchronized data structures.", "info")
        return redirect(url_for("admin_dashboard") + "#users-tab")

    @app.route("/admin/categories/add", methods=["POST"])
    @admin_required
    def admin_add_category() -> Any:
        name = request.form.get("category_name", "").strip()
        if len(name) < 2 or len(name) > 50:
            flash("Category name must be between 2 and 50 characters.", "danger")
            return redirect(url_for("admin_dashboard") + "#categories-tab")
        db = get_db()
        existing = db.execute(
            "SELECT id FROM categories WHERE LOWER(category_name) = LOWER(?)", (name,)
        ).fetchone()
        if existing:
            flash("That category already exists.", "warning")
        else:
            db.execute("INSERT INTO categories (category_name, icon) VALUES (?, 'tag')", (name,))
            db.commit()
            flash(f"Added category '{name}'.", "success")
        return redirect(url_for("admin_dashboard") + "#categories-tab")

    @app.route("/admin/categories/<int:category_id>/delete", methods=["POST"])
    @admin_required
    def admin_delete_category(category_id: int) -> Any:
        db = get_db()
        cat = db.execute("SELECT category_name FROM categories WHERE id = ?", (category_id,)).fetchone()
        if cat is None:
            abort(404)
        in_use = db.execute(
            "SELECT COUNT(*) FROM reports WHERE category = ?", (cat["category_name"],)
        ).fetchone()[0]
        if in_use > 0:
            flash(f"Cannot delete '{cat['category_name']}' because {in_use} report(s) use it.", "warning")
        else:
            db.execute("DELETE FROM categories WHERE id = ?", (category_id,))
            db.commit()
            flash(f"Deleted category '{cat['category_name']}'.", "info")
        return redirect(url_for("admin_dashboard") + "#categories-tab")

    @app.route("/admin/algorithms/resync", methods=["POST"])
    @admin_required
    def admin_resync_algorithms() -> Any:
        summary = algo_manager.rebuild_from_database(app.config["DATABASE_PATH"])
        flash(
            f"Data structures rebuilt from SQLite: {summary['hash_count']} entries in Hash Table "
            f"(capacity {summary['hash_capacity']}) and {summary['linked_list_count']} active nodes in Singly Linked List.",
            "success",
        )
        return redirect(request.referrer or url_for("admin_dashboard"))

    # ------------------------------------------------------------------
    # Algorithm Visualizer Page & Live JSON API (Admin Only)
    # ------------------------------------------------------------------
    @app.route("/admin/visualizer")
    @admin_required
    def algorithm_visualizer() -> str:
        return render_template(
            "algorithm_visualizer.html",
            ds_metrics=algo_manager.get_live_metrics(),
        )

    @app.route("/api/visualizer/state")
    @admin_required
    def api_visualizer_state() -> Any:
        mode = "live" if request.args.get("mode") == "live" else "demo"
        return jsonify({
            "mode": mode,
            "hash_table": algo_manager.get_hash_snapshot(mode),
            "linked_list": algo_manager.get_linked_list_snapshot(mode),
            "live_metrics": algo_manager.get_live_metrics(),
        })

    @app.route("/api/visualizer/hash/insert", methods=["POST"])
    @admin_required
    def api_hash_insert() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            payload = algo_manager.demo_ht_insert(str(data.get("key", "")), str(data.get("label", "")))
            return jsonify(payload)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/visualizer/hash/search", methods=["POST"])
    @admin_required
    def api_hash_search() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            payload = algo_manager.demo_ht_search(str(data.get("key", "")))
            return jsonify(payload)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/visualizer/hash/delete", methods=["POST"])
    @admin_required
    def api_hash_delete() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            payload = algo_manager.demo_ht_delete(str(data.get("key", "")))
            return jsonify(payload)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/visualizer/hash/reset", methods=["POST"])
    @admin_required
    def api_hash_reset() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            size = int(data.get("size", 10))
            auto_resize = data.get("auto_resize")
            seed = bool(data.get("seed", False))
            payload = algo_manager.demo_ht_reset(new_size=size, auto_resize=auto_resize, seed=seed)
            return jsonify(payload)
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/visualizer/list/create", methods=["POST"])
    @admin_required
    def api_list_create() -> Any:
        data = request.get_json(silent=True) or {}
        return jsonify(algo_manager.demo_ll_create(seed=bool(data.get("seed", False))))

    @app.route("/api/visualizer/list/insert", methods=["POST"])
    @admin_required
    def api_list_insert() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            pos_raw = data.get("position")
            position = int(pos_raw) if pos_raw not in (None, "") else None
            payload = algo_manager.demo_ll_insert(
                mode=str(data.get("mode", "end")),
                report_id=str(data.get("report_id", "")),
                item_name=str(data.get("item_name", "")),
                report_type=str(data.get("report_type", "LOST")).upper(),
                position=position,
            )
            return jsonify(payload)
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/visualizer/list/delete", methods=["POST"])
    @admin_required
    def api_list_delete() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            pos_raw = data.get("position")
            position = int(pos_raw) if pos_raw not in (None, "") else None
            payload = algo_manager.demo_ll_delete(
                mode=str(data.get("mode", "first")),
                position=position,
                report_id=str(data.get("report_id", "")),
            )
            return jsonify(payload)
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/visualizer/list/search", methods=["POST"])
    @admin_required
    def api_list_search() -> Any:
        data = request.get_json(silent=True) or {}
        query = str(data.get("query", "")).strip()
        if not query:
            return jsonify({"error": "Enter a Report ID or item name to search."}), 400
        return jsonify(algo_manager.demo_ll_search(query))

    @app.route("/api/visualizer/list/count", methods=["POST"])
    @admin_required
    def api_list_count() -> Any:
        return jsonify(algo_manager.demo_ll_count())

    @app.route("/api/visualizer/list/display", methods=["POST"])
    @admin_required
    def api_list_display() -> Any:
        return jsonify(algo_manager.demo_ll_display())

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("FINDIT_HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", os.environ.get("FINDIT_PORT", "5000"))),
        debug=os.environ.get("FINDIT_DEBUG", "1") == "1",
    )
