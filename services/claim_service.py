"""Ownership claim workflow service with strict authorization rules."""

from __future__ import annotations

from database import get_db
from services.algorithm_service import AlgorithmManager


def submit_claim(
    report_id: str,
    user_id: int,
    ownership_description: str,
    contact_preference: str,
) -> tuple[bool, str]:
    """Create a pending claim after enforcing business rules."""
    db = get_db()
    report = db.execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone()
    if report is None:
        return False, "Report not found."
    if report["status"] in ("RETURNED", "CLOSED"):
        return False, "This item has already been returned or closed."
    if report["user_id"] == user_id:
        return False, "You cannot submit an ownership claim on your own report."

    clean_desc = ownership_description.strip()
    clean_contact = contact_preference.strip()
    if len(clean_desc) < 12 or len(clean_desc) > 1000:
        return False, "Please provide at least 12 characters describing proof of ownership."
    if len(clean_contact) < 4 or len(clean_contact) > 120:
        return False, "Please provide a valid contact preference."

    existing = db.execute(
        """
        SELECT id FROM claims
        WHERE report_id = ? AND user_id = ? AND status IN ('PENDING', 'APPROVED')
        """,
        (report_id, user_id),
    ).fetchone()
    if existing is not None:
        return False, "You already have an active claim for this report."

    db.execute(
        """
        INSERT INTO claims (report_id, user_id, ownership_description, contact_preference, status)
        VALUES (?, ?, ?, ?, 'PENDING')
        """,
        (report_id, user_id, clean_desc, clean_contact),
    )
    db.execute(
        "INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
        (
            user_id,
            f"Your claim for {report_id} ({report['item_name']}) was submitted and awaits admin review.",
            "/my-claims",
        ),
    )
    db.execute(
        "INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
        (
            report["user_id"],
            f"Someone submitted an ownership claim for your report {report_id} ({report['item_name']}).",
            f"/items/{report_id}",
        ),
    )
    db.commit()
    return True, f"Claim submitted for {report_id}. You will be notified once reviewed."


def review_claim(
    claim_id: int,
    decision: str,
    admin_remarks: str,
    algo_manager: AlgorithmManager,
) -> tuple[bool, str]:
    """Approve or reject a claim (admin only) and synchronize report state."""
    if decision not in ("APPROVED", "REJECTED"):
        return False, "Invalid claim decision."

    db = get_db()
    claim = db.execute(
        """
        SELECT c.*, r.item_name, r.user_id AS reporter_id, r.status AS report_status
        FROM claims c
        JOIN reports r ON c.report_id = r.report_id
        WHERE c.id = ?
        """,
        (claim_id,),
    ).fetchone()
    if claim is None:
        return False, "Claim record not found."

    remarks = admin_remarks.strip()[:500]
    db.execute(
        """
        UPDATE claims
        SET status = ?, admin_remarks = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (decision, remarks, claim_id),
    )

    if decision == "APPROVED":
        # Move report to CLAIMED status and keep it synced.
        db.execute(
            "UPDATE reports SET status = 'CLAIMED', updated_at = CURRENT_TIMESTAMP WHERE report_id = ?",
            (claim["report_id"],),
        )
        # Reject other competing pending claims for the same report.
        other_claims = db.execute(
            "SELECT id, user_id FROM claims WHERE report_id = ? AND id != ? AND status = 'PENDING'",
            (claim["report_id"], claim_id),
        ).fetchall()
        for other in other_claims:
            db.execute(
                """
                UPDATE claims
                SET status = 'REJECTED',
                    admin_remarks = 'Another ownership claim was verified and approved for this item.',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (other["id"],),
            )
            db.execute(
                "INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
                (
                    other["user_id"],
                    f"Your claim for {claim['report_id']} was closed because another claim was approved.",
                    "/my-claims",
                ),
            )

        db.execute(
            "INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
            (
                claim["user_id"],
                f"Good news! Your claim for {claim['report_id']} ({claim['item_name']}) was APPROVED. "
                "Please coordinate handover with the admin desk.",
                "/my-claims",
            ),
        )
        db.execute(
            "INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
            (
                claim["reporter_id"],
                f"An ownership claim for {claim['report_id']} ({claim['item_name']}) was approved by the admin.",
                f"/items/{claim['report_id']}",
            ),
        )
    else:
        db.execute(
            "INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
            (
                claim["user_id"],
                f"Your claim for {claim['report_id']} ({claim['item_name']}) was REJECTED."
                + (f" Remarks: {remarks}" if remarks else ""),
                "/my-claims",
            ),
        )

    db.commit()
    updated_report = db.execute(
        "SELECT * FROM reports WHERE report_id = ?", (claim["report_id"],)
    ).fetchone()
    if updated_report is not None:
        algo_manager.sync_updated_report(updated_report)

    return True, f"Claim #{claim_id} marked as {decision}."


def mark_report_returned(report_id: str, algo_manager: AlgorithmManager) -> tuple[bool, str]:
    """Mark an item as RETURNED and remove it from the active Singly Linked List."""
    db = get_db()
    report = db.execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone()
    if report is None:
        return False, "Report not found."

    db.execute(
        "UPDATE reports SET status = 'RETURNED', updated_at = CURRENT_TIMESTAMP WHERE report_id = ?",
        (report_id,),
    )
    db.execute(
        "INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
        (
            report["user_id"],
            f"Report {report_id} ({report['item_name']}) has been marked as RETURNED and removed from the active list.",
            f"/items/{report_id}",
        ),
    )
    approved_claim = db.execute(
        "SELECT user_id FROM claims WHERE report_id = ? AND status = 'APPROVED' LIMIT 1",
        (report_id,),
    ).fetchone()
    if approved_claim and approved_claim["user_id"] != report["user_id"]:
        db.execute(
            "INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
            (
                approved_claim["user_id"],
                f"Handover confirmed: {report_id} ({report['item_name']}) is now marked as RETURNED.",
                "/my-claims",
            ),
        )
    db.commit()

    updated_report = db.execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone()
    algo_manager.sync_updated_report(updated_report)
    return True, f"Report {report_id} marked as RETURNED and removed from the active Linked List."
