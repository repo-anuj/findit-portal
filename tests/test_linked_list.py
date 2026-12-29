"""Unit tests for custom SinglyLinkedList implementation."""

from algorithms.linked_list import SinglyLinkedList


class TestSinglyLinkedList:
    def test_empty_list(self):
        ll = SinglyLinkedList()
        assert ll.is_empty is True
        assert ll.count_nodes()["count"] == 0
        assert ll.display()["nodes"] == []
        assert ll.format_chain() == "NULL"
        assert ll.delete_first()["success"] is False
        assert ll.delete_last()["success"] is False
        assert ll.delete_at_position(0)["success"] is False
        assert ll.delete_by_report_id("FI1001")["success"] is False
        assert ll.search("FI1001")["found"] is False

    def test_create_with_items(self):
        ll = SinglyLinkedList()
        res = ll.create([
            {"report_id": "FI1001", "item_name": "Wallet"},
            {"report_id": "FI1002", "item_name": "Keys"},
        ])
        assert res["success"] is True
        assert res["count"] == 2
        assert "[FI1001]" in res["formatted"]
        assert "[FI1002]" in res["formatted"]

    def test_insert_beginning_end_position(self):
        ll = SinglyLinkedList()
        ll.insert_at_beginning({"report_id": "FI1002", "item_name": "B"})
        ll.insert_at_beginning({"report_id": "FI1001", "item_name": "A"})
        ll.insert_at_end({"report_id": "FI1004", "item_name": "D"})
        res = ll.insert_at_position({"report_id": "FI1003", "item_name": "C"}, 2)
        assert res["success"] is True
        ids = [node["report_id"] for node in ll.display()["nodes"]]
        assert ids == ["FI1001", "FI1002", "FI1003", "FI1004"]

        # Position 0 and end position (count)
        assert ll.insert_at_position({"report_id": "FI1000"}, 0)["success"] is True
        assert ll.insert_at_position({"report_id": "FI1005"}, 5)["success"] is True
        assert ll.count_nodes()["count"] == 6

        # Invalid positions
        assert ll.insert_at_position({"report_id": "BAD"}, -1)["success"] is False
        assert ll.insert_at_position({"report_id": "BAD"}, 99)["success"] is False

    def test_delete_first_last_position(self):
        ll = SinglyLinkedList()
        for idx in range(1, 6):
            ll.insert_at_end({"report_id": f"FI100{idx}", "item_name": f"Item {idx}"})

        assert ll.delete_first()["affected_id"] == "FI1001"
        assert ll.delete_last()["affected_id"] == "FI1005"
        assert ll.delete_at_position(1)["affected_id"] == "FI1003"
        ids = [n["report_id"] for n in ll.display()["nodes"]]
        assert ids == ["FI1002", "FI1004"]

        assert ll.delete_at_position(-1)["success"] is False
        assert ll.delete_at_position(5)["success"] is False

    def test_single_node_deletions(self):
        ll = SinglyLinkedList()
        ll.insert_at_end({"report_id": "FI1001"})
        assert ll.delete_last()["affected_id"] == "FI1001"
        assert ll.is_empty is True

        ll.insert_at_beginning({"report_id": "FI1002"})
        assert ll.delete_first()["affected_id"] == "FI1002"
        assert ll.is_empty is True

    def test_delete_by_report_id_and_search(self):
        ll = SinglyLinkedList()
        ll.create([
            {"report_id": "FI1001", "item_name": "Wallet"},
            {"report_id": "FI1002", "item_name": "Earphones"},
            {"report_id": "FI1003", "item_name": "Watch"},
        ])

        found = ll.search("FI1002")
        assert found["found"] is True
        assert found["position"] == 1
        assert found["steps"] == 2

        found_name = ll.search("watch")
        assert found_name["found"] is True
        assert found_name["position"] == 2

        assert ll.delete_by_report_id("FI1002")["success"] is True
        assert ll.delete_by_report_id("FI1001")["success"] is True
        assert ll.delete_by_report_id("FI9999")["success"] is False
        assert ll.delete_by_report_id("FI1003")["success"] is True
        assert ll.is_empty is True
        assert ll.count_nodes()["count"] == 0

    def test_update_by_report_id(self):
        ll = SinglyLinkedList()
        ll.insert_at_end({"report_id": "FI1001", "item_name": "Old Name", "status": "ACTIVE"})
        assert ll.update_by_report_id("FI1001", {"report_id": "FI1001", "item_name": "New Name", "status": "ACTIVE"}) is True
        assert ll.update_by_report_id("FI9999", {"report_id": "FI9999"}) is False
        assert ll.search("FI1001")["node"]["item_name"] == "New Name"
