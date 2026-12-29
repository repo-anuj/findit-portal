"""Custom Hash Table using Modulo Division and Linear Probing.

Implements the prescribed MCA Data Structures syllabus algorithms:
1. Hash Function: Modulo Division -> h(key) = key % table_size
2. Collision Resolution: Linear Probing -> h(key, i) = (h(key) + i) % table_size

Note: This implementation intentionally avoids Python dictionaries (`dict`) as
the underlying storage structure. Instead, it uses a fixed-capacity slot array
(`self._table = [None] * size`) containing `HashEntry` records with explicit
tombstone flags (`is_deleted`) to preserve linear probe chains after deletion.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional


def extract_numeric_key(identifier: Any) -> int:
    """Convert a Report ID (e.g., 'FI1001') or numeric key into a non-negative integer.

    Raises:
        ValueError: If no valid numeric portion can be extracted or the key is negative.
    """
    if isinstance(identifier, bool):
        raise ValueError("Boolean values are not valid hash keys.")
    if isinstance(identifier, int):
        if identifier < 0:
            raise ValueError("Hash key must be a non-negative integer.")
        return identifier

    text = str(identifier).strip()
    if not text:
        raise ValueError("Identifier cannot be empty.")

    # Reject explicit negative numbers like "-5" or "FI-5".
    if text.startswith("-") or re.match(r"^[A-Za-z]+-\d+$", text):
        raise ValueError(f"Negative key is not allowed: '{text}'.")

    match = re.search(r"(\d+)", text)
    if not match:
        raise ValueError(f"No numeric key found in identifier '{text}'.")
    return int(match.group(1))


def _is_prime(number: int) -> bool:
    """Return True if number is a prime integer >= 2."""
    if number < 2:
        return False
    if number == 2:
        return True
    if number % 2 == 0:
        return False
    factor = 3
    while factor * factor <= number:
        if number % factor == 0:
            return False
        factor += 2
    return True


def _next_prime(minimum: int) -> int:
    """Return the smallest prime number greater than or equal to minimum."""
    candidate = max(2, minimum)
    if candidate > 2 and candidate % 2 == 0:
        candidate += 1
    while not _is_prime(candidate):
        candidate += 2
    return candidate


@dataclass
class HashEntry:
    """Represents a single slot inside the open-addressed hash table."""

    key: Optional[int] = None
    value: Any = None
    is_deleted: bool = False  # Tombstone flag set when an entry is deleted.


class HashTable:
    """Open-addressing Hash Table using Modulo Division and Linear Probing.

    Deletion Strategy (Tombstone / Lazy Deletion):
        When deleting an entry, the slot is marked `is_deleted = True` rather
        than cleared to `None`. This ensures subsequent searches do not stop
        prematurely and break probe chains for colliding keys inserted later.
        Tombstone slots can be reused during insertion, only after confirming
        the key does not already exist further along the probe sequence.
    """

    def __init__(
        self,
        initial_size: int = 17,
        auto_resize: bool = True,
        load_factor_threshold: float = 0.70,
    ) -> None:
        if initial_size < 1:
            raise ValueError("Hash table size must be at least 1.")
        if not (0.1 <= load_factor_threshold <= 1.0):
            raise ValueError("Load factor threshold must be between 0.1 and 1.0.")

        self._size: int = int(initial_size)
        self._table: list[Optional[HashEntry]] = [None] * self._size
        self._count: int = 0
        self._deleted_count: int = 0
        self._auto_resize: bool = auto_resize
        self._load_factor_threshold: float = load_factor_threshold

        # Performance / telemetry counters for admin dashboard & visualizer.
        self._total_inserts: int = 0
        self._total_searches: int = 0
        self._total_deletes: int = 0
        self._collision_count: int = 0
        self._total_probes: int = 0
        self._resize_count: int = 0
        self._last_operation: dict = {}

    @property
    def size(self) -> int:
        return self._size

    @property
    def count(self) -> int:
        return self._count

    @property
    def deleted_count(self) -> int:
        return self._deleted_count

    @property
    def load_factor(self) -> float:
        return round(self._count / self._size, 3) if self._size else 0.0

    @property
    def effective_load_factor(self) -> float:
        """Load factor counting both occupied slots and tombstones."""
        return round((self._count + self._deleted_count) / self._size, 3) if self._size else 0.0

    def hash_function(self, key: int) -> int:
        """Modulo Division hash function: h(key) = key % table_size."""
        return key % self._size

    def probe_index(self, key: int, attempt: int) -> int:
        """Linear Probing function: h(key, i) = (h(key) + i) % table_size."""
        return (self.hash_function(key) + attempt) % self._size

    def clear(self, new_size: Optional[int] = None) -> dict:
        """Reset the hash table, optionally changing its capacity."""
        if new_size is not None:
            if new_size < 1 or new_size > 200:
                raise ValueError("Table size must be between 1 and 200.")
            self._size = int(new_size)

        self._table = [None] * self._size
        self._count = 0
        self._deleted_count = 0
        self._total_inserts = 0
        self._total_searches = 0
        self._total_deletes = 0
        self._collision_count = 0
        self._total_probes = 0
        self._resize_count = 0
        result = {
            "success": True,
            "operation": "clear",
            "table_size": self._size,
            "message": f"Hash Table initialized with capacity {self._size} (all slots empty).",
            "steps": [],
        }
        self._last_operation = result
        return result

    def _resize(self, new_size: int) -> int:
        """Rehash all active (non-tombstone) entries into a larger table."""
        old_entries = self._table
        old_size = self._size
        self._size = new_size
        self._table = [None] * self._size
        self._count = 0
        self._deleted_count = 0
        self._resize_count += 1

        for slot in old_entries:
            if slot is not None and not slot.is_deleted:
                self._insert_raw(slot.key, slot.value)

        return old_size

    def _insert_raw(self, key: int, value: Any) -> int:
        """Internal insert used during rehashing without inflating operation counts."""
        base = self.hash_function(key)
        for attempt in range(self._size):
            index = (base + attempt) % self._size
            if self._table[index] is None:
                self._table[index] = HashEntry(key=key, value=value, is_deleted=False)
                self._count += 1
                return index
        raise RuntimeError("Hash table unexpectedly full during resize.")

    def insert(self, key_or_id: Any, value: Any = None) -> dict:
        """Insert a key-value pair using Modulo Division and Linear Probing.

        Duplicate keys are rejected without overwriting the existing entry.
        When `auto_resize` is enabled, the table expands to the next prime at
        least double its current size whenever effective load factor exceeds
        the threshold, or when the table has no empty slots remaining.
        """
        key = extract_numeric_key(key_or_id)
        if value is None:
            value = {"key": key, "report_id": str(key_or_id)}

        resized_info = None
        if self._auto_resize:
            next_effective_load = (self._count + self._deleted_count + 1) / self._size
            if next_effective_load > self._load_factor_threshold:
                new_size = _next_prime(max(self._size * 2, self._count * 2 + 1))
                old_size = self._resize(new_size)
                resized_info = {"old_size": old_size, "new_size": new_size}

        home_index = self.hash_function(key)
        first_tombstone: Optional[int] = None
        steps: list[dict] = []
        collisions = 0
        probes = 0

        for attempt in range(self._size):
            index = self.probe_index(key, attempt)
            probes += 1
            slot = self._table[index]

            if slot is None:
                # Truly empty slot ends the probe chain.
                target_index = first_tombstone if first_tombstone is not None else index
                reused_tombstone = first_tombstone is not None
                if reused_tombstone:
                    self._deleted_count -= 1

                self._table[target_index] = HashEntry(key=key, value=value, is_deleted=False)
                self._count += 1
                self._total_inserts += 1
                self._collision_count += collisions
                self._total_probes += probes

                steps.append({
                    "attempt": attempt,
                    "index": index,
                    "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                    "status": "EMPTY",
                    "action": (
                        f"End of probe chain reached. Inserting key {key} into earlier tombstone slot {target_index}."
                        if reused_tombstone
                        else f"Slot {index} is empty. Storing key {key} at index {index}."
                    ),
                })

                message = (
                    f"Inserted key {key} at index {target_index} "
                    f"(h({key}) = {key} % {self._size} = {home_index}"
                    + (
                        f", {collisions} collision(s) resolved via linear probing"
                        if collisions > 0
                        else ", no collision"
                    )
                    + (f", reused tombstone at index {target_index}" if reused_tombstone else "")
                    + ")."
                )
                if resized_info:
                    message = (
                        f"Resized table from {resized_info['old_size']} to {resized_info['new_size']} "
                        f"to preserve load factor. {message}"
                    )

                result = {
                    "success": True,
                    "operation": "insert",
                    "key": key,
                    "hash_index": home_index,
                    "final_index": target_index,
                    "probes": probes,
                    "collisions": collisions,
                    "reused_tombstone": reused_tombstone,
                    "resized": resized_info,
                    "steps": steps,
                    "message": message,
                }
                self._last_operation = result
                return result

            if slot.is_deleted:
                if first_tombstone is None:
                    first_tombstone = index
                steps.append({
                    "attempt": attempt,
                    "index": index,
                    "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                    "status": "DELETED",
                    "action": (
                        f"Slot {index} is a tombstone (DELETED). Marking as candidate "
                        "and continuing probe to check for duplicate keys."
                    ),
                })
                continue

            if slot.key == key:
                # Duplicate key found — refuse silent overwrite.
                self._total_probes += probes
                steps.append({
                    "attempt": attempt,
                    "index": index,
                    "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                    "status": "DUPLICATE",
                    "action": f"Duplicate key {key} already exists at index {index}. Insertion aborted.",
                })
                result = {
                    "success": False,
                    "operation": "insert",
                    "key": key,
                    "hash_index": home_index,
                    "final_index": index,
                    "probes": probes,
                    "collisions": collisions,
                    "error": "duplicate_key",
                    "steps": steps,
                    "message": f"Key {key} already exists at index {index}. Duplicate entries are not allowed.",
                }
                self._last_operation = result
                return result

            # Slot is occupied by a different key -> collision!
            collisions += 1
            steps.append({
                "attempt": attempt,
                "index": index,
                "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                "status": "COLLISION",
                "occupied_by": slot.key,
                "action": (
                    f"Collision at index {index} (occupied by key {slot.key}). "
                    f"Linear probing checks next slot {(index + 1) % self._size}."
                ),
            })

        # Full table cycle completed.
        if first_tombstone is not None:
            self._table[first_tombstone] = HashEntry(key=key, value=value, is_deleted=False)
            self._count += 1
            self._deleted_count -= 1
            self._total_inserts += 1
            self._collision_count += collisions
            self._total_probes += probes
            result = {
                "success": True,
                "operation": "insert",
                "key": key,
                "hash_index": home_index,
                "final_index": first_tombstone,
                "probes": probes,
                "collisions": collisions,
                "reused_tombstone": True,
                "resized": resized_info,
                "steps": steps,
                "message": (
                    f"Completed full probe cycle; key {key} inserted into tombstone slot "
                    f"{first_tombstone} after {collisions} collision(s)."
                ),
            }
            self._last_operation = result
            return result

        # Table is genuinely full (only reachable when auto_resize=False).
        self._total_probes += probes
        result = {
            "success": False,
            "operation": "insert",
            "key": key,
            "hash_index": home_index,
            "final_index": None,
            "probes": probes,
            "collisions": collisions,
            "error": "table_full",
            "steps": steps,
            "message": (
                f"Hash Table is FULL ({self._count}/{self._size} slots occupied). "
                f"Cannot insert key {key}."
            ),
        }
        self._last_operation = result
        return result

    def search(self, key_or_id: Any) -> dict:
        """Search for a key using Modulo Division and Linear Probing."""
        key = extract_numeric_key(key_or_id)
        home_index = self.hash_function(key)
        steps: list[dict] = []
        probes = 0
        self._total_searches += 1

        for attempt in range(self._size):
            index = self.probe_index(key, attempt)
            probes += 1
            slot = self._table[index]

            if slot is None:
                self._total_probes += probes
                steps.append({
                    "attempt": attempt,
                    "index": index,
                    "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                    "status": "EMPTY",
                    "action": f"Slot {index} is empty. Key {key} is not present in the hash table.",
                })
                result = {
                    "found": False,
                    "operation": "search",
                    "key": key,
                    "hash_index": home_index,
                    "final_index": None,
                    "probes": probes,
                    "value": None,
                    "steps": steps,
                    "message": (
                        f"Key {key} not found after {probes} probe(s) "
                        f"(initial hash h({key}) = {key} % {self._size} = {home_index})."
                    ),
                }
                self._last_operation = result
                return result

            if slot.is_deleted:
                steps.append({
                    "attempt": attempt,
                    "index": index,
                    "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                    "status": "DELETED",
                    "action": (
                        f"Slot {index} is marked DELETED (tombstone). Continuing probe chain "
                        f"to slot {(index + 1) % self._size}."
                    ),
                })
                continue

            if slot.key == key:
                self._total_probes += probes
                steps.append({
                    "attempt": attempt,
                    "index": index,
                    "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                    "status": "FOUND",
                    "action": f"Match! Key {key} located at index {index} after {probes} probe(s).",
                })
                result = {
                    "found": True,
                    "operation": "search",
                    "key": key,
                    "hash_index": home_index,
                    "final_index": index,
                    "probes": probes,
                    "value": slot.value,
                    "steps": steps,
                    "message": (
                        f"Found key {key} at index {index} in {probes} probe(s) "
                        f"(h({key}) = {key} % {self._size} = {home_index})."
                    ),
                }
                self._last_operation = result
                return result

            steps.append({
                "attempt": attempt,
                "index": index,
                "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                "status": "MISMATCH",
                "occupied_by": slot.key,
                "action": (
                    f"Slot {index} holds key {slot.key} (not {key}). "
                    f"Probing next index {(index + 1) % self._size}."
                ),
            })

        # Exhausted all slots without finding key.
        self._total_probes += probes
        result = {
            "found": False,
            "operation": "search",
            "key": key,
            "hash_index": home_index,
            "final_index": None,
            "probes": probes,
            "value": None,
            "steps": steps,
            "message": f"Key {key} not found after probing all {self._size} slots.",
        }
        self._last_operation = result
        return result

    def update(self, key_or_id: Any, new_value: Any) -> dict:
        """Update the stored value for an existing key without moving its slot."""
        key = extract_numeric_key(key_or_id)
        home_index = self.hash_function(key)
        for attempt in range(self._size):
            index = self.probe_index(key, attempt)
            slot = self._table[index]
            if slot is None:
                return {"success": False, "key": key, "message": f"Key {key} not found."}
            if not slot.is_deleted and slot.key == key:
                slot.value = new_value
                return {
                    "success": True,
                    "key": key,
                    "index": index,
                    "message": f"Updated key {key} at index {index}.",
                }
        return {"success": False, "key": key, "message": f"Key {key} not found."}

    def delete(self, key_or_id: Any) -> dict:
        """Delete a key using lazy deletion (tombstone marker)."""
        key = extract_numeric_key(key_or_id)
        home_index = self.hash_function(key)
        steps: list[dict] = []
        probes = 0
        self._total_deletes += 1

        for attempt in range(self._size):
            index = self.probe_index(key, attempt)
            probes += 1
            slot = self._table[index]

            if slot is None:
                self._total_probes += probes
                steps.append({
                    "attempt": attempt,
                    "index": index,
                    "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                    "status": "EMPTY",
                    "action": f"Slot {index} is empty. Key {key} does not exist.",
                })
                result = {
                    "success": False,
                    "operation": "delete",
                    "key": key,
                    "hash_index": home_index,
                    "final_index": None,
                    "probes": probes,
                    "steps": steps,
                    "message": f"Cannot delete: key {key} not found after {probes} probe(s).",
                }
                self._last_operation = result
                return result

            if slot.is_deleted:
                steps.append({
                    "attempt": attempt,
                    "index": index,
                    "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                    "status": "DELETED",
                    "action": f"Slot {index} is already a tombstone. Skipping to next slot.",
                })
                continue

            if slot.key == key:
                removed_value = slot.value
                # Mark as tombstone so probe sequences remain intact.
                slot.key = None
                slot.value = None
                slot.is_deleted = True
                self._count -= 1
                self._deleted_count += 1
                self._total_probes += probes

                steps.append({
                    "attempt": attempt,
                    "index": index,
                    "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                    "status": "DELETED_NOW",
                    "action": (
                        f"Deleted key {key} at index {index}. Slot marked as DELETED (tombstone) "
                        "to keep linear probe chains intact."
                    ),
                })
                result = {
                    "success": True,
                    "operation": "delete",
                    "key": key,
                    "hash_index": home_index,
                    "final_index": index,
                    "probes": probes,
                    "removed_value": removed_value,
                    "steps": steps,
                    "message": (
                        f"Deleted key {key} from index {index} (tombstone placed) "
                        f"in {probes} probe(s)."
                    ),
                }
                self._last_operation = result
                return result

            steps.append({
                "attempt": attempt,
                "index": index,
                "formula": f"({home_index} + {attempt}) % {self._size} = {index}",
                "status": "MISMATCH",
                "occupied_by": slot.key,
                "action": f"Slot {index} holds key {slot.key}. Checking next slot.",
            })

        self._total_probes += probes
        result = {
            "success": False,
            "operation": "delete",
            "key": key,
            "hash_index": home_index,
            "final_index": None,
            "probes": probes,
            "steps": steps,
            "message": f"Cannot delete: key {key} not found after scanning all {self._size} slots.",
        }
        self._last_operation = result
        return result

    def get_metrics(self) -> dict:
        """Return runtime performance statistics for the hash table."""
        total_ops = self._total_inserts + self._total_searches + self._total_deletes
        avg_probes = round(self._total_probes / total_ops, 2) if total_ops else 0.0
        return {
            "algorithm": "Modulo Division + Linear Probing",
            "hash_formula": "h(key) = key % table_size",
            "probe_formula": "h(key, i) = (h(key) + i) % table_size",
            "capacity": self._size,
            "occupied": self._count,
            "deleted_tombstones": self._deleted_count,
            "empty_slots": self._size - self._count - self._deleted_count,
            "load_factor": self.load_factor,
            "effective_load_factor": self.effective_load_factor,
            "auto_resize": self._auto_resize,
            "total_inserts": self._total_inserts,
            "total_searches": self._total_searches,
            "total_deletes": self._total_deletes,
            "collisions": self._collision_count,
            "total_probes": self._total_probes,
            "average_probes": avg_probes,
            "resize_count": self._resize_count,
        }

    def get_snapshot(self) -> dict:
        """Return a serializable view of every slot in the hash table."""
        slots = []
        for idx, entry in enumerate(self._table):
            if entry is None:
                slots.append({
                    "index": idx,
                    "state": "EMPTY",
                    "key": None,
                    "home_index": None,
                    "displacement": 0,
                    "report_id": None,
                    "item_name": None,
                    "report_type": None,
                    "status": None,
                })
            elif entry.is_deleted:
                slots.append({
                    "index": idx,
                    "state": "DELETED",
                    "key": None,
                    "home_index": None,
                    "displacement": 0,
                    "report_id": None,
                    "item_name": None,
                    "report_type": None,
                    "status": None,
                })
            else:
                home = self.hash_function(entry.key)
                displacement = (idx - home) % self._size
                val = entry.value if isinstance(entry.value, dict) else {"item_name": str(entry.value)}
                slots.append({
                    "index": idx,
                    "state": "OCCUPIED",
                    "key": entry.key,
                    "home_index": home,
                    "displacement": displacement,
                    "report_id": val.get("report_id", f"FI{entry.key}"),
                    "item_name": val.get("item_name", f"Key {entry.key}"),
                    "report_type": val.get("report_type"),
                    "status": val.get("status"),
                })

        return {
            "slots": slots,
            "metrics": self.get_metrics(),
            "last_operation": self._last_operation,
        }
