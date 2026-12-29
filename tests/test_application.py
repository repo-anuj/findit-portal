"""End-to-end Flask application & data structure synchronization tests."""

from __future__ import annotations

import io
import re
from pathlib import Path

import pytest
from PIL import Image

from app import create_app
from config import TestingConfig


def extract_csrf(html: str) -> str:
    """Extract CSRF token from hidden input field in rendered HTML."""
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert match, "CSRF token input not found in form HTML."
    return match.group(1)


def make_test_png() -> io.BytesIO:
    buf = io.BytesIO()
    img = Image.new("RGB", (64, 64), color=(37, 99, 235))
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


@pytest.fixture
def app_and_db(tmp_path: Path):
    db_file = tmp_path / "test_findit.db"
    upload_dir = tmp_path / "uploads"
    overrides = {
        "DATABASE_PATH": str(db_file),
        "UPLOAD_FOLDER": str(upload_dir),
    }
    flask_app = create_app(TestingConfig, overrides=overrides)
    yield flask_app, str(db_file), str(upload_dir)


@pytest.fixture
def client(app_and_db):
    flask_app, _, _ = app_and_db
    return flask_app.test_client()


def register_user(client, name: str, email: str, password: str = "Secret@123"):
    page = client.get("/register").get_data(as_text=True)
    token = extract_csrf(page)
    return client.post(
        "/register",
        data={
            "csrf_token": token,
            "name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )


def login_user(client, email: str, password: str):
    page = client.get("/login").get_data(as_text=True)
    token = extract_csrf(page)
    return client.post(
        "/login",
        data={"csrf_token": token, "email": email, "password": password},
        follow_redirects=True,
    )


def logout_user(client):
    page = client.get("/dashboard").get_data(as_text=True)
    token = extract_csrf(page)
    return client.post("/logout", data={"csrf_token": token}, follow_redirects=True)


class TestFindItApplication:
    def test_guest_access_and_protected_redirects(self, client):
        assert client.get("/").status_code == 200
        assert client.get("/browse").status_code == 200
        # Guests redirected to login for protected routes
        assert client.get("/dashboard").status_code == 302
        assert client.get("/report/lost").status_code == 302
        assert client.get("/admin").status_code == 302
        assert client.get("/admin/visualizer").status_code == 302

    def test_csrf_protection_enforced(self, client):
        resp = client.post("/login", data={"email": "x@y.com", "password": "abc"})
        assert resp.status_code == 403

    def test_full_lifecycle_report_hash_search_claim_return_and_rebuild(self, app_and_db):
        flask_app, db_path, upload_dir = app_and_db
        student_a = flask_app.test_client()
        student_b = flask_app.test_client()
        admin = flask_app.test_client()

        # 1. Register & login two students
        assert b"Account created" in register_user(student_a, "Alice", "alice@findit.edu").data
        assert b"Welcome back, Alice" in login_user(student_a, "alice@findit.edu", "Secret@123").data

        # Student A cannot access admin panel or visualizer (backend RBAC)
        assert student_a.get("/admin").status_code == 403
        assert student_a.get("/admin/visualizer").status_code == 403
        assert student_a.get("/api/visualizer/state").status_code == 403

        # 2. Student A reports a FOUND item with an image upload
        form_html = student_a.get("/report/found").get_data(as_text=True)
        csrf_a = extract_csrf(form_html)
        resp = student_a.post(
            "/report/found",
            data={
                "csrf_token": csrf_a,
                "item_name": "Navy Leather Wallet",
                "category": "Wallets",
                "description": "Found beside the library stairs in clean condition.",
                "location": "Central Library",
                "report_date": "2026-12-28",
                "approximate_time": "11:15",
                "identifying_features": "Secret card ending in 9988.",
                "contact_preference": "Campus Email",
                "image": (make_test_png(), "wallet.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        body = resp.get_data(as_text=True)
        assert resp.status_code == 200
        assert "FI1001" in body
        assert "Navy Leather Wallet" in body

        # Public/guest MUST NOT see confidential identifying features
        guest_detail = flask_app.test_client().get("/items/FI1001").get_data(as_text=True)
        assert "Secret card ending in 9988." not in guest_detail

        # Searching by Report ID uses the custom Hash Table
        browse_id_html = student_a.get("/browse?q=FI1001").get_data(as_text=True)
        assert "Custom Hash Table Lookup" in browse_id_html
        assert "Navy Leather Wallet" in browse_id_html

        # Searching by keyword uses SQL filter
        browse_kw_html = student_a.get("/browse?q=Wallet").get_data(as_text=True)
        assert "SQLite Parameterized Query" in browse_kw_html
        assert "Navy Leather Wallet" in browse_kw_html

        # Confirm custom DS synchronization
        algo = flask_app.extensions["algo_manager"]
        assert algo.live_hash_table.search("FI1001")["found"] is True
        assert algo.live_linked_list.search("FI1001")["found"] is True

        # 3. Student B registers, cannot edit/delete Alice's report, submits claim
        register_user(student_b, "Bob", "bob@findit.edu")
        login_user(student_b, "bob@findit.edu", "Secret@123")
        assert student_b.get("/reports/FI1001/edit").status_code == 403

        detail_b = student_b.get("/items/FI1001").get_data(as_text=True)
        csrf_b = extract_csrf(detail_b)
        claim_resp = student_b.post(
            "/items/FI1001/claim",
            data={
                "csrf_token": csrf_b,
                "ownership_description": "It contains my campus metro pass and card ending in 9988.",
                "contact_preference": "bob@findit.edu",
            },
            follow_redirects=True,
        )
        assert "Claim submitted for FI1001" in claim_resp.get_data(as_text=True)

        # Duplicate active claim prevented
        dup_claim = student_b.post(
            "/items/FI1001/claim",
            data={
                "csrf_token": csrf_b,
                "ownership_description": "Trying to submit a duplicate claim right away.",
                "contact_preference": "bob@findit.edu",
            },
            follow_redirects=True,
        )
        assert "already have an active claim" in dup_claim.get_data(as_text=True)

        # 4. Admin logs in, approves claim, and marks item RETURNED
        login_user(admin, TestingConfig.ADMIN_EMAIL, TestingConfig.ADMIN_PASSWORD)
        admin_page = admin.get("/admin").get_data(as_text=True)
        csrf_admin = extract_csrf(admin_page)
        approve_resp = admin.post(
            "/admin/claims/1/review",
            data={
                "csrf_token": csrf_admin,
                "decision": "APPROVED",
                "admin_remarks": "Verified student card match.",
            },
            follow_redirects=True,
        )
        assert "APPROVED" in approve_resp.get_data(as_text=True)

        ret_resp = admin.post(
            "/admin/reports/FI1001/return",
            data={"csrf_token": csrf_admin},
            follow_redirects=True,
        )
        assert "marked as RETURNED" in ret_resp.get_data(as_text=True)
        # Returned item is removed from active Singly Linked List but remains searchable in Hash Table!
        assert algo.live_linked_list.search("FI1001")["found"] is False
        assert algo.live_hash_table.search("FI1001")["found"] is True

        # 5. Restart simulation: rebuild a fresh app against the same SQLite database
        restarted_app = create_app(
            TestingConfig,
            overrides={"DATABASE_PATH": db_path, "UPLOAD_FOLDER": upload_dir},
        )
        restarted_algo = restarted_app.extensions["algo_manager"]
        assert restarted_algo.live_hash_table.search("FI1001")["found"] is True
        assert restarted_algo.live_linked_list.search("FI1001")["found"] is False

        # 6. Deleting report removes from SQLite, Hash Table (tombstone), and Linked List
        del_resp = admin.post(
            "/reports/FI1001/delete",
            data={"csrf_token": csrf_admin, "next": "admin"},
            follow_redirects=True,
        )
        assert "permanently deleted" in del_resp.get_data(as_text=True)
        assert algo.live_hash_table.search("FI1001")["found"] is False

    def test_visualizer_api_endpoints(self, client):
        login_user(client, TestingConfig.ADMIN_EMAIL, TestingConfig.ADMIN_PASSWORD)
        viz_html = client.get("/admin/visualizer").get_data(as_text=True)
        csrf = re.search(r'data-csrf="([^"]+)"', viz_html).group(1)
        headers = {"X-CSRF-Token": csrf}

        # Reset table size to 10 and insert colliding keys
        r_reset = client.post("/api/visualizer/hash/reset", json={"size": 10, "auto_resize": False}, headers=headers)
        assert r_reset.status_code == 200

        r_ins1 = client.post("/api/visualizer/hash/insert", json={"key": "1234", "label": "Wallet"}, headers=headers)
        assert r_ins1.get_json()["result"]["final_index"] == 4

        r_ins2 = client.post("/api/visualizer/hash/insert", json={"key": "1244", "label": "Watch"}, headers=headers)
        assert r_ins2.get_json()["result"]["collisions"] == 1
        assert r_ins2.get_json()["result"]["final_index"] == 5

        r_search = client.post("/api/visualizer/hash/search", json={"key": "1244"}, headers=headers)
        assert r_search.get_json()["result"]["found"] is True

        r_del = client.post("/api/visualizer/hash/delete", json={"key": "1234"}, headers=headers)
        assert r_del.get_json()["result"]["success"] is True

        # Linked list operations
        assert client.post("/api/visualizer/list/create", json={"seed": False}, headers=headers).status_code == 200
        assert client.post(
            "/api/visualizer/list/insert",
            json={"mode": "beginning", "report_id": "FI2001", "item_name": "Keys", "report_type": "LOST"},
            headers=headers,
        ).get_json()["result"]["success"] is True
        assert client.post(
            "/api/visualizer/list/insert",
            json={"mode": "end", "report_id": "FI2002", "item_name": "Bottle", "report_type": "FOUND"},
            headers=headers,
        ).get_json()["result"]["count"] == 2
        assert client.post("/api/visualizer/list/count", headers=headers).get_json()["result"]["count"] == 2
        assert client.post("/api/visualizer/list/delete", json={"mode": "first"}, headers=headers).get_json()["result"]["affected_id"] == "FI2001"
