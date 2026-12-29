"""Coordinates the custom Hash Table and Singly Linked List with SQLite.

Maintains two pairs of instances using the EXACT same algorithm classes:
1. Live Application Structures (`live_hash_table`, `live_linked_list`):
   Rebuilt from SQLite on startup and kept synchronized on every report mutation.
   - `live_hash_table`: indexes ALL reports by numeric key from `report_id` (e.g., FI1001 -> 1001).
   - `live_linked_list`: maintains ACTIVE (and pending CLAIMED) reports for traversal/display.
2. Sandbox Demo Structures (`demo_hash_table`, `demo_linked_list`):
   Powers the interactive Algorithm Visualizer so administrators can experiment
   freely (change table size, fill the table, trigger collisions, insert/delete nodes)
   without affecting live campus report data.
"""

from __future__ import annotations

import threading
from typing import Any, Optional

from algorithms.hashing import HashTable, extract_numeric_key
from algorithms.linked_list import SinglyLinkedList
from database import get_db

ACTIVE_STATUSES = {"ACTIVE", "CLAIMED"}


def _report_row_to_payload(row: Any) -> dict:
    """Extract the compact payload stored inside Hash Table entries and Linked List nodes."""
    return {
        "id": row["id"],
        "report_id": row["report_id"],
        "user_id": row["user_id"],
        "item_name": row["item_name"],
        "category": row["category"],
        "description": row["description"],
        "report_type": row["report_type"],
        "location": row["location"],
        "report_date": row["report_date"],
        "approximate_time": row["approximate_time"],
        "contact_preference": row["contact_preference"],
        "image_filename": row["image_filename"],
        "status": row["status"],
        "created_at": str(row["created_at"]) if row["created_at"] else "",
    }


class AlgorithmManager:
    """Thread-safe coordinator for FindIt's live and demo data structures."""

    def __init__(self, initial_hash_size: int = 17, load_factor_threshold: float = 0.70) -> None:
        self._lock = threading.RLock()
        self._initial_hash_size = initial_hash_size
        self._load_factor_threshold = load_factor_threshold

        # Live application structures (synchronized with SQLite).
        self.live_hash_table = HashTable(
            initial_size=initial_hash_size,
            auto_resize=True,
            load_factor_threshold=load_factor_threshold,
        )
        self.live_linked_list = SinglyLinkedList()

        # Interactive visualizer demo structures (fixed size toggleable for teaching).
        self.demo_hash_table = HashTable(
            initial_size=10,
            auto_resize=False,
            load_factor_threshold=1.0,
        )
        self.demo_linked_list = SinglyLinkedList()
        self._seed_demo_structures()

    def _seed_demo_structures(self) -> None:
        """Populate initial classroom examples in the visualizer sandbox."""
        self.demo_hash_table.clear(new_size=10)
        for sample_id, name, rtype in [
            (1234, "Leather Wallet", "LOST"),
            (1245, "Student ID Card", "FOUND"),
            (1024, "Wireless Earbuds", "FOUND"),
            (1008, "Room Keys", "LOST"),
        ]:
            self.demo_hash_table.insert(
                sample_id,
                {"report_id": f"FI{sample_id}", "item_name": name, "report_type": rtype, "status": "ACTIVE"},
            )

        self.demo_linked_list.create([
            {"report_id": "FI1001", "item_name": "MCA ID Card", "report_type": "FOUND", "category": "Identity Cards", "location": "Central Library", "status": "ACTIVE"},
            {"report_id": "FI1002", "item_name": "Black Wallet", "report_type": "LOST", "category": "Wallets", "location": "Block A", "status": "ACTIVE"},
            {"report_id": "FI1003", "item_name": "Sony Earbuds", "report_type": "FOUND", "category": "Earphones & Headphones", "location": "MCA Lab 2", "status": "ACTIVE"},
        ])

    def rebuild_from_database(self, db_path: str) -> dict:
        """Reconstruct both live data structures from SQLite at startup or manual resync."""
        with self._lock:
            self.live_hash_table = HashTable(
                initial_size=self._initial_hash_size,
                auto_resize=True,
                load_factor_threshold=self._load_factor_threshold,
            )
            self.live_linked_list = SinglyLinkedList()

            conn = get_db(db_path)
            try:
                rows = conn.execute(
                    "SELECT * FROM reports ORDER BY id ASC"
                ).fetchall()
            finally:
                conn.close()

            hash_inserted = 0
            list_inserted = 0
            for row in rows:
                payload = _report_row_to_payload(row)
                try:
                    ht_res = self.live_hash_table.insert(row["report_id"], payload)
                    if ht_res["success"]:
                        hash_inserted += 1
                except ValueError:
                    continue

                if row["status"] in ACTIVE_STATUSES:
                    # Insert newest active reports at the beginning (head) for O(1) recent-first display.
                    self.live_linked_list.insert_at_beginning(payload)
                    list_inserted += 1

            return {
                "hash_count": hash_inserted,
                "hash_capacity": self.live_hash_table.size,
                "linked_list_count": list_inserted,
            }

    def register_new_report(self, report_row: Any) -> dict:
        """Insert a newly created report into both live HashTable and live SinglyLinkedList."""
        payload = _report_row_to_payload(report_row)
        with self._lock:
            ht_result = self.live_hash_table.insert(payload["report_id"], payload)
            ll_result = None
            if payload["status"] in ACTIVE_STATUSES:
                ll_result = self.live_linked_list.insert_at_beginning(payload)
            return {"hash_result": ht_result, "linked_list_result": ll_result}

    def sync_updated_report(self, report_row: Any) -> None:
        """Update an existing report across HashTable and SinglyLinkedList."""
        payload = _report_row_to_payload(report_row)
        report_id = payload["report_id"]
        with self._lock:
            self.live_hash_table.update(report_id, payload)
            if payload["status"] in ACTIVE_STATUSES:
                updated = self.live_linked_list.update_by_report_id(report_id, payload)
                if not updated:
                    self.live_linked_list.insert_at_beginning(payload)
            else:
                # Item returned or closed -> remove from active linked list.
                self.live_linked_list.delete_by_report_id(report_id)

    def remove_report(self, report_id: str) -> dict:
        """Remove a deleted report from both live structures."""
        with self._lock:
            ht_result = self.live_hash_table.delete(report_id)
            ll_result = self.live_linked_list.delete_by_report_id(report_id)
            return {"hash_result": ht_result, "linked_list_result": ll_result}

    def lookup_report_by_id(self, report_id_or_key: str) -> dict:
        """Search the live Hash Table using Modulo Division + Linear Probing."""
        with self._lock:
            return self.live_hash_table.search(report_id_or_key)

    def get_active_reports_from_list(self) -> list[dict]:
        """Traverse the live Singly Linked List from HEAD to NULL to retrieve active reports."""
        with self._lock:
            return [item for item in self.live_linked_list.traverse()]

    def get_live_metrics(self) -> dict:
        """Return metrics for both live data structures."""
        with self._lock:
            return {
                "hash_table": self.live_hash_table.get_metrics(),
                "linked_list": self.live_linked_list.get_metrics(),
            }

    def get_hash_snapshot(self, mode: str = "demo") -> dict:
        with self._lock:
            target = self.live_hash_table if mode == "live" else self.demo_hash_table
            snapshot = target.get_snapshot()
            snapshot["mode"] = mode
            return snapshot

    def get_linked_list_snapshot(self, mode: str = "demo") -> dict:
        with self._lock:
            target = self.live_linked_list if mode == "live" else self.demo_linked_list
            snapshot = target.get_snapshot()
            snapshot["mode"] = mode
            return snapshot

    # --- Demo Hash Table Operations (Visualizer API) ---
    def demo_ht_insert(self, key_input: str, label: str = "") -> dict:
        with self._lock:
            key = extract_numeric_key(key_input)
            item_name = label.strip() or f"Demo Item #{key}"
            report_id = key_input.strip().upper() if str(key_input).strip().upper().startswith("FI") else f"FI{key}"
            result = self.demo_hash_table.insert(
                key,
                {
                    "report_id": report_id,
                    "item_name": item_name,
                    "report_type": "DEMO",
                    "status": "ACTIVE",
                },
            )
            return {"result": result, "snapshot": self.demo_hash_table.get_snapshot()}

    def demo_ht_search(self, key_input: str) -> dict:
        with self._lock:
            result = self.demo_hash_table.search(key_input)
            return {"result": result, "snapshot": self.demo_hash_table.get_snapshot()}

    def demo_ht_delete(self, key_input: str) -> dict:
        with self._lock:
            result = self.demo_hash_table.delete(key_input)
            return {"result": result, "snapshot": self.demo_hash_table.get_snapshot()}

    def demo_ht_reset(self, new_size: int = 10, auto_resize: Optional[bool] = None, seed: bool = False) -> dict:
        with self._lock:
            if new_size < 3 or new_size > 40:
                raise ValueError("Demo table size must be between 3 and 40.")
            if auto_resize is not None:
                self.demo_hash_table = HashTable(
                    initial_size=new_size,
                    auto_resize=bool(auto_resize),
                    load_factor_threshold=0.70 if auto_resize else 1.0,
                )
            else:
                self.demo_hash_table.clear(new_size=new_size)
            result = {
                "success": True,
                "operation": "resize",
                "message": f"Demo Hash Table reset with size {new_size}.",
            }
            if seed:
                for sample_id, name, rtype in [
                    (1234, "Leather Wallet", "LOST"),
                    (1245, "Student ID Card", "FOUND"),
                    (1024, "Wireless Earbuds", "FOUND"),
                    (1008, "Room Keys", "LOST"),
                ]:
                    self.demo_hash_table.insert(
                        sample_id,
                        {"report_id": f"FI{sample_id}", "item_name": name, "report_type": rtype, "status": "ACTIVE"},
                    )
                result["message"] = f"Demo Hash Table initialized (size {new_size}) with 4 sample keys."
            return {"result": result, "snapshot": self.demo_hash_table.get_snapshot()}

    # --- Demo Singly Linked List Operations (Visualizer API) ---
    def demo_ll_create(self, seed: bool = False) -> dict:
        with self._lock:
            if seed:
                result = self.demo_linked_list.create([
                    {"report_id": "FI1001", "item_name": "MCA ID Card", "report_type": "FOUND", "category": "Identity Cards", "location": "Central Library", "status": "ACTIVE"},
                    {"report_id": "FI1002", "item_name": "Black Wallet", "report_type": "LOST", "category": "Wallets", "location": "Block A", "status": "ACTIVE"},
                    {"report_id": "FI1003", "item_name": "Sony Earbuds", "report_type": "FOUND", "category": "Earphones & Headphones", "location": "MCA Lab 2", "status": "ACTIVE"},
                ])
            else:
                result = self.demo_linked_list.create()
            return {"result": result, "snapshot": self.demo_linked_list.get_snapshot()}

    def demo_ll_insert(
        self,
        mode: str,
        report_id: str,
        item_name: str = "",
        report_type: str = "LOST",
        position: Optional[int] = None,
    ) -> dict:
        with self._lock:
            rid = report_id.strip().upper()
            if not rid:
                raise ValueError("Node Report ID is required.")
            payload = {
                "report_id": rid,
                "item_name": item_name.strip() or f"Item {rid}",
                "report_type": report_type if report_type in ("LOST", "FOUND") else "LOST",
                "category": "Demo",
                "location": "Campus",
                "status": "ACTIVE",
            }
            if mode == "beginning":
                result = self.demo_linked_list.insert_at_beginning(payload)
            elif mode == "end":
                result = self.demo_linked_list.insert_at_end(payload)
            elif mode == "position":
                if position is None:
                    raise ValueError("Position is required for positional insertion.")
                result = self.demo_linked_list.insert_at_position(payload, int(position))
            else:
                raise ValueError(f"Unsupported insertion mode '{mode}'.")
            return {"result": result, "snapshot": self.demo_linked_list.get_snapshot()}

    def demo_ll_delete(
        self,
        mode: str,
        position: Optional[int] = None,
        report_id: str = "",
    ) -> dict:
        with self._lock:
            if mode == "first":
                result = self.demo_linked_list.delete_first()
            elif mode == "last":
                result = self.demo_linked_list.delete_last()
            elif mode == "position":
                if position is None:
                    raise ValueError("Position is required for positional deletion.")
                result = self.demo_linked_list.delete_at_position(int(position))
            elif mode == "by_id":
                if not report_id.strip():
                    raise ValueError("Report ID is required.")
                result = self.demo_linked_list.delete_by_report_id(report_id)
            else:
                raise ValueError(f"Unsupported deletion mode '{mode}'.")
            return {"result": result, "snapshot": self.demo_linked_list.get_snapshot()}

    def demo_ll_search(self, query: str) -> dict:
        with self._lock:
            result = self.demo_linked_list.search(query)
            return {"result": result, "snapshot": self.demo_linked_list.get_snapshot()}

    def demo_ll_count(self) -> dict:
        with self._lock:
            result = self.demo_linked_list.count_nodes()
            return {"result": result, "snapshot": self.demo_linked_list.get_snapshot()}

    def demo_ll_display(self) -> dict:
        with self._lock:
            result = self.demo_linked_list.display()
            return {"result": result, "snapshot": self.demo_linked_list.get_snapshot()}
