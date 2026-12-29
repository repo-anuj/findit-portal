"""Unit tests for custom HashTable (Modulo Division + Linear Probing)."""

import pytest

from algorithms.hashing import HashTable, extract_numeric_key


class TestExtractNumericKey:
    def test_report_id_extraction(self):
        assert extract_numeric_key("FI1001") == 1001
        assert extract_numeric_key("fi1234") == 1234
        assert extract_numeric_key("1234") == 1234
        assert extract_numeric_key(42) == 42

    def test_invalid_keys_raise(self):
        with pytest.raises(ValueError):
            extract_numeric_key("")
        with pytest.raises(ValueError):
            extract_numeric_key("ABC")
        with pytest.raises(ValueError):
            extract_numeric_key("-10")
        with pytest.raises(ValueError):
            extract_numeric_key("FI-10")
        with pytest.raises(ValueError):
            extract_numeric_key(-5)
        with pytest.raises(ValueError):
            extract_numeric_key(True)


class TestHashTable:
    def test_modulo_division(self):
        ht = HashTable(initial_size=10, auto_resize=False)
        assert ht.hash_function(1234) == 4
        assert ht.hash_function(1000) == 0
        assert ht.hash_function(1009) == 9
        assert ht.probe_index(1234, 0) == 4
        assert ht.probe_index(1234, 7) == 1  # wrap around

    def test_insert_and_search_no_collision(self):
        ht = HashTable(initial_size=10, auto_resize=False)
        res = ht.insert("FI1234", {"report_id": "FI1234", "item_name": "Wallet"})
        assert res["success"] is True
        assert res["hash_index"] == 4
        assert res["final_index"] == 4
        assert res["collisions"] == 0
        assert res["probes"] == 1

        found = ht.search("FI1234")
        assert found["found"] is True
        assert found["final_index"] == 4
        assert found["value"]["item_name"] == "Wallet"

    def test_collision_detection_and_linear_probing(self):
        ht = HashTable(initial_size=10, auto_resize=False)
        ht.insert(14, {"report_id": "FI14", "item_name": "Keys"})
        res2 = ht.insert(24, {"report_id": "FI24", "item_name": "Phone"})
        res3 = ht.insert(34, {"report_id": "FI34", "item_name": "Watch"})

        assert res2["hash_index"] == 4
        assert res2["final_index"] == 5
        assert res2["collisions"] == 1

        assert res3["hash_index"] == 4
        assert res3["final_index"] == 6
        assert res3["collisions"] == 2

        assert ht.search(34)["found"] is True
        assert ht.search(34)["final_index"] == 6
        assert ht.search(34)["probes"] == 3

    def test_wrap_around_probing(self):
        ht = HashTable(initial_size=5, auto_resize=False)
        assert ht.insert(4, {"report_id": "FI4"})["final_index"] == 4
        res = ht.insert(9, {"report_id": "FI9"})
        assert res["hash_index"] == 4
        assert res["final_index"] == 0
        assert res["collisions"] == 1
        assert ht.search(9)["final_index"] == 0

    def test_duplicate_key_rejected_without_overwrite(self):
        ht = HashTable(initial_size=10, auto_resize=False)
        ht.insert("FI1004", {"report_id": "FI1004", "item_name": "Original"})
        dup = ht.insert("FI1004", {"report_id": "FI1004", "item_name": "Duplicate"})
        assert dup["success"] is False
        assert dup["error"] == "duplicate_key"
        assert ht.count == 1
        assert ht.search("FI1004")["value"]["item_name"] == "Original"

    def test_duplicate_detected_past_tombstone(self):
        ht = HashTable(initial_size=10, auto_resize=False)
        ht.insert(14, {"report_id": "FI14"})
        ht.insert(24, {"report_id": "FI24"})
        ht.delete(14)  # leaves tombstone at index 4
        dup = ht.insert(24, {"report_id": "FI24", "item_name": "Overwrite?"})
        assert dup["success"] is False
        assert dup["error"] == "duplicate_key"
        assert ht.count == 1

    def test_delete_and_search_after_deletion_tombstone(self):
        ht = HashTable(initial_size=10, auto_resize=False)
        ht.insert(14, {"report_id": "FI14", "item_name": "A"})
        ht.insert(24, {"report_id": "FI24", "item_name": "B"})
        ht.insert(34, {"report_id": "FI34", "item_name": "C"})

        del_res = ht.delete(24)
        assert del_res["success"] is True
        assert del_res["final_index"] == 5
        assert ht.count == 2
        assert ht.deleted_count == 1

        # Searching for 24 fails cleanly; searching for 34 MUST still succeed past tombstone.
        assert ht.search(24)["found"] is False
        search_34 = ht.search(34)
        assert search_34["found"] is True
        assert search_34["final_index"] == 6
        assert search_34["value"]["item_name"] == "C"

        # Reinserting a new colliding key reuses the tombstone slot.
        reinsert = ht.insert(44, {"report_id": "FI44", "item_name": "D"})
        assert reinsert["success"] is True
        assert reinsert["final_index"] == 5
        assert reinsert["reused_tombstone"] is True
        assert ht.deleted_count == 0
        assert ht.count == 3

    def test_full_table_when_auto_resize_disabled(self):
        ht = HashTable(initial_size=3, auto_resize=False)
        assert ht.insert(1)["success"] is True
        assert ht.insert(2)["success"] is True
        assert ht.insert(3)["success"] is True
        overflow = ht.insert(4)
        assert overflow["success"] is False
        assert overflow["error"] == "table_full"
        assert ht.search(99)["found"] is False
        assert ht.delete(99)["success"] is False

    def test_auto_resize_preserves_entries_and_clears_tombstones(self):
        ht = HashTable(initial_size=5, auto_resize=True, load_factor_threshold=0.7)
        for key in [1001, 1006, 1011, 1016, 1021, 1026]:
            res = ht.insert(f"FI{key}", {"report_id": f"FI{key}", "item_name": f"Item {key}"})
            assert res["success"] is True
        assert ht.size > 5
        assert ht.count == 6
        for key in [1001, 1006, 1011, 1016, 1021, 1026]:
            found = ht.search(f"FI{key}")
            assert found["found"] is True
            assert found["value"]["item_name"] == f"Item {key}"

    def test_snapshot_and_clear(self):
        ht = HashTable(initial_size=7, auto_resize=False)
        ht.insert("FI1001", {"report_id": "FI1001", "item_name": "ID Card"})
        snap = ht.get_snapshot()
        assert len(snap["slots"]) == 7
        assert snap["metrics"]["occupied"] == 1
        ht.clear(new_size=11)
        assert ht.size == 11
        assert ht.count == 0
