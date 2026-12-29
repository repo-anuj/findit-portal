"""Custom Singly Linked List for managing active FindIt reports.

Implements the prescribed MCA Data Structures syllabus operations:
1. Create a linked list
2. Display all nodes (traversal)
3. Insertion (at beginning, at end, at specified position)
4. Deletion (first node, last node, at specified position, by report_id)
5. Search & traverse
6. Count nodes

Note: This module intentionally uses custom `ReportNode` (`Node`) objects
linked via `.next` pointers instead of storing reports in a Python `list`.
"""

from __future__ import annotations

from typing import Any, Iterator, Optional


class Node:
    """Single node in the Singly Linked List."""

    def __init__(self, data: Any, next_node: Optional[Node] = None) -> None:
        self.data: Any = data
        self.next: Optional[Node] = next_node


ReportNode = Node


class SinglyLinkedList:
    """Singly Linked List maintaining active lost and found report nodes."""

    def __init__(self) -> None:
        self.head: Optional[Node] = None
        self._node_count: int = 0
        self._operation_count: int = 0
        self._last_operation: dict = {}

    @property
    def is_empty(self) -> bool:
        return self.head is None

    def _serialize_node(self, node: Node, position: int) -> dict:
        data = node.data if isinstance(node.data, dict) else {"report_id": str(node.data), "item_name": str(node.data)}
        return {
            "position": position,
            "report_id": data.get("report_id"),
            "item_name": data.get("item_name"),
            "report_type": data.get("report_type"),
            "category": data.get("category"),
            "location": data.get("location"),
            "status": data.get("status"),
            "has_next": node.next is not None,
            "next_report_id": (
                node.next.data.get("report_id")
                if node.next is not None and isinstance(node.next.data, dict)
                else (str(node.next.data) if node.next is not None else None)
            ),
            "data": data,
        }

    def create(self, items: Optional[Any] = None) -> dict:
        """Create (or reset) the linked list, optionally appending initial nodes."""
        self.head = None
        self._node_count = 0
        self._operation_count += 1
        inserted = 0

        if items is not None:
            for item in items:
                self.insert_at_end(item, record_operation=False)
                inserted += 1

        message = (
            "Created an empty Singly Linked List (HEAD -> NULL)."
            if inserted == 0
            else f"Created Singly Linked List with {inserted} node(s)."
        )
        result = {
            "success": True,
            "operation": "create",
            "count": self._node_count,
            "message": message,
            "formatted": self.format_chain(),
        }
        self._last_operation = result
        return result

    def format_chain(self) -> str:
        """Return a readable arrow diagram of the linked list chain."""
        parts = []
        current = self.head
        while current is not None:
            label = (
                current.data.get("report_id") or current.data.get("item_name")
                if isinstance(current.data, dict)
                else str(current.data)
            )
            parts.append(f"[{label}]")
            current = current.next
        parts.append("NULL")
        return " → ".join(parts)

    def traverse(self) -> Iterator[Any]:
        """Yield node data from head to tail by following `.next` pointers."""
        current = self.head
        while current is not None:
            yield current.data
            current = current.next

    def display(self) -> dict:
        """Traverse and display all nodes starting from the HEAD pointer."""
        nodes = []
        current = self.head
        position = 0
        while current is not None:
            nodes.append(self._serialize_node(current, position))
            current = current.next
            position += 1

        result = {
            "success": True,
            "operation": "display",
            "head": nodes[0]["report_id"] if nodes else None,
            "count": position,
            "nodes": nodes,
            "formatted": self.format_chain(),
            "message": (
                "The linked list is empty (HEAD -> NULL)."
                if position == 0
                else f"Displayed {position} node(s) by traversing from HEAD to NULL."
            ),
        }
        self._last_operation = result
        return result

    def insert_at_beginning(self, data: Any, record_operation: bool = True) -> dict:
        """Insert a new node at the head (position 0) in O(1) time."""
        new_node = Node(data, next_node=self.head)
        self.head = new_node
        self._node_count += 1
        label = data.get("report_id", str(data)) if isinstance(data, dict) else str(data)

        result = {
            "success": True,
            "operation": "insert_beginning",
            "position": 0,
            "affected_id": label,
            "steps": 1,
            "count": self._node_count,
            "formatted": self.format_chain(),
            "message": (
                f"Inserted [{label}] at the beginning (position 0). "
                "HEAD pointer updated to the new node (O(1) time)."
            ),
        }
        if record_operation:
            self._operation_count += 1
            self._last_operation = result
        return result

    def insert_at_end(self, data: Any, record_operation: bool = True) -> dict:
        """Insert a new node at the tail of the list in O(n) time."""
        new_node = Node(data)
        steps = 0
        label = data.get("report_id", str(data)) if isinstance(data, dict) else str(data)

        if self.head is None:
            self.head = new_node
            position = 0
            steps = 1
        else:
            current = self.head
            position = 0
            while current.next is not None:
                current = current.next
                position += 1
                steps += 1
            current.next = new_node
            position += 1
            steps += 1

        self._node_count += 1
        result = {
            "success": True,
            "operation": "insert_end",
            "position": position,
            "affected_id": label,
            "steps": steps,
            "count": self._node_count,
            "formatted": self.format_chain(),
            "message": (
                f"Inserted [{label}] at the end (position {position}) "
                f"after traversing {steps} step(s)."
            ),
        }
        if record_operation:
            self._operation_count += 1
            self._last_operation = result
        return result

    def insert_at_position(self, data: Any, position: int) -> dict:
        """Insert a new node at a 0-based position (0 .. count)."""
        if not isinstance(position, int) or isinstance(position, bool):
            return {
                "success": False,
                "operation": "insert_position",
                "error": "invalid_position",
                "message": "Position must be an integer.",
            }
        if position < 0 or position > self._node_count:
            result = {
                "success": False,
                "operation": "insert_position",
                "error": "invalid_position",
                "position": position,
                "count": self._node_count,
                "message": (
                    f"Invalid position {position}. Valid range is 0 to {self._node_count}."
                ),
            }
            self._last_operation = result
            return result

        if position == 0:
            res = self.insert_at_beginning(data)
            res["operation"] = "insert_position"
            self._last_operation = res
            return res

        new_node = Node(data)
        current = self.head
        steps = 1
        for _ in range(position - 1):
            assert current is not None
            current = current.next
            steps += 1

        assert current is not None
        new_node.next = current.next
        current.next = new_node
        self._node_count += 1
        self._operation_count += 1
        label = data.get("report_id", str(data)) if isinstance(data, dict) else str(data)

        result = {
            "success": True,
            "operation": "insert_position",
            "position": position,
            "affected_id": label,
            "steps": steps,
            "count": self._node_count,
            "formatted": self.format_chain(),
            "message": (
                f"Inserted [{label}] at position {position} "
                f"after traversing {steps} node(s)."
            ),
        }
        self._last_operation = result
        return result

    def delete_first(self) -> dict:
        """Delete the first node (HEAD) in O(1) time."""
        if self.head is None:
            result = {
                "success": False,
                "operation": "delete_first",
                "error": "empty_list",
                "count": 0,
                "message": "Cannot delete from an empty linked list.",
            }
            self._last_operation = result
            return result

        removed = self.head
        self.head = removed.next
        self._node_count -= 1
        self._operation_count += 1
        label = (
            removed.data.get("report_id", str(removed.data))
            if isinstance(removed.data, dict)
            else str(removed.data)
        )

        result = {
            "success": True,
            "operation": "delete_first",
            "position": 0,
            "affected_id": label,
            "removed_data": removed.data,
            "steps": 1,
            "count": self._node_count,
            "formatted": self.format_chain(),
            "message": (
                f"Deleted first node [{label}]. HEAD now points to "
                f"{'NULL' if self.head is None else 'the next node'}."
            ),
        }
        self._last_operation = result
        return result

    def delete_last(self) -> dict:
        """Delete the last node in the linked list."""
        if self.head is None:
            result = {
                "success": False,
                "operation": "delete_last",
                "error": "empty_list",
                "count": 0,
                "message": "Cannot delete from an empty linked list.",
            }
            self._last_operation = result
            return result

        if self.head.next is None:
            res = self.delete_first()
            res["operation"] = "delete_last"
            res["message"] = (
                f"Deleted the only node [{res['affected_id']}]. List is now empty (HEAD -> NULL)."
            )
            self._last_operation = res
            return res

        current = self.head
        position = 0
        steps = 1
        while current.next is not None and current.next.next is not None:
            current = current.next
            position += 1
            steps += 1

        removed = current.next
        assert removed is not None
        current.next = None
        self._node_count -= 1
        self._operation_count += 1
        label = (
            removed.data.get("report_id", str(removed.data))
            if isinstance(removed.data, dict)
            else str(removed.data)
        )

        result = {
            "success": True,
            "operation": "delete_last",
            "position": position + 1,
            "affected_id": label,
            "removed_data": removed.data,
            "steps": steps,
            "count": self._node_count,
            "formatted": self.format_chain(),
            "message": (
                f"Deleted last node [{label}] at position {position + 1}. "
                f"Previous node's next pointer set to NULL."
            ),
        }
        self._last_operation = result
        return result

    def delete_at_position(self, position: int) -> dict:
        """Delete a node at a 0-based position."""
        if self.head is None:
            result = {
                "success": False,
                "operation": "delete_position",
                "error": "empty_list",
                "count": 0,
                "message": "Cannot delete from an empty linked list.",
            }
            self._last_operation = result
            return result

        if not isinstance(position, int) or isinstance(position, bool) or position < 0 or position >= self._node_count:
            result = {
                "success": False,
                "operation": "delete_position",
                "error": "invalid_position",
                "position": position,
                "count": self._node_count,
                "message": (
                    f"Invalid position {position}. Valid range is 0 to {self._node_count - 1}."
                ),
            }
            self._last_operation = result
            return result

        if position == 0:
            res = self.delete_first()
            res["operation"] = "delete_position"
            self._last_operation = res
            return res

        current = self.head
        steps = 1
        for _ in range(position - 1):
            assert current is not None
            current = current.next
            steps += 1

        assert current is not None and current.next is not None
        removed = current.next
        current.next = removed.next
        self._node_count -= 1
        self._operation_count += 1
        label = (
            removed.data.get("report_id", str(removed.data))
            if isinstance(removed.data, dict)
            else str(removed.data)
        )

        result = {
            "success": True,
            "operation": "delete_position",
            "position": position,
            "affected_id": label,
            "removed_data": removed.data,
            "steps": steps,
            "count": self._node_count,
            "formatted": self.format_chain(),
            "message": (
                f"Deleted node [{label}] at position {position} "
                f"and relinked predecessor's next pointer."
            ),
        }
        self._last_operation = result
        return result

    def delete_by_report_id(self, report_id: str) -> dict:
        """Remove the first node matching report_id."""
        target = str(report_id).strip().upper()
        if self.head is None:
            result = {
                "success": False,
                "operation": "delete_by_id",
                "error": "empty_list",
                "affected_id": target,
                "count": 0,
                "message": f"List is empty; report [{target}] not found.",
            }
            self._last_operation = result
            return result

        def matches(node: Node) -> bool:
            if isinstance(node.data, dict):
                return str(node.data.get("report_id", "")).strip().upper() == target
            return str(node.data).strip().upper() == target

        if matches(self.head):
            res = self.delete_first()
            res["operation"] = "delete_by_id"
            self._last_operation = res
            return res

        previous = self.head
        current = self.head.next
        position = 1
        steps = 2

        while current is not None:
            if matches(current):
                previous.next = current.next
                self._node_count -= 1
                self._operation_count += 1
                result = {
                    "success": True,
                    "operation": "delete_by_id",
                    "position": position,
                    "affected_id": target,
                    "removed_data": current.data,
                    "steps": steps,
                    "count": self._node_count,
                    "formatted": self.format_chain(),
                    "message": (
                        f"Deleted node [{target}] at position {position} "
                        f"after traversing {steps} node(s)."
                    ),
                }
                self._last_operation = result
                return result
            previous = current
            current = current.next
            position += 1
            steps += 1

        result = {
            "success": False,
            "operation": "delete_by_id",
            "error": "not_found",
            "affected_id": target,
            "steps": steps - 1,
            "count": self._node_count,
            "message": f"Report [{target}] was not found in the linked list.",
        }
        self._last_operation = result
        return result

    def search(self, query: str) -> dict:
        """Linearly traverse the linked list to locate a node by report_id or item_name."""
        target = str(query).strip().upper()
        current = self.head
        position = 0
        steps = 0
        visited = []

        while current is not None:
            steps += 1
            rid = (
                str(current.data.get("report_id", "")).upper()
                if isinstance(current.data, dict)
                else str(current.data).upper()
            )
            name = (
                str(current.data.get("item_name", "")).upper()
                if isinstance(current.data, dict)
                else ""
            )
            visited.append({"position": position, "report_id": rid})

            if rid == target or (name and target in name):
                result = {
                    "found": True,
                    "operation": "search",
                    "position": position,
                    "steps": steps,
                    "visited": visited,
                    "node": self._serialize_node(current, position),
                    "message": (
                        f"Found [{rid}] at position {position} "
                        f"after traversing {steps} node(s)."
                    ),
                }
                self._last_operation = result
                return result

            current = current.next
            position += 1

        result = {
            "found": False,
            "operation": "search",
            "position": None,
            "steps": steps,
            "visited": visited,
            "node": None,
            "message": (
                f"'{query}' not found after traversing {steps} node(s)."
                if steps > 0
                else "Cannot search an empty linked list."
            ),
        }
        self._last_operation = result
        return result

    def update_by_report_id(self, report_id: str, new_data: dict) -> bool:
        """Update the payload of an existing node matching report_id."""
        target = str(report_id).strip().upper()
        current = self.head
        while current is not None:
            if isinstance(current.data, dict) and str(current.data.get("report_id", "")).upper() == target:
                current.data = new_data
                return True
            current = current.next
        return False

    def count_nodes(self) -> dict:
        """Count all nodes by explicitly traversing from HEAD to NULL."""
        count = 0
        current = self.head
        while current is not None:
            count += 1
            current = current.next
        self._node_count = count
        result = {
            "success": True,
            "operation": "count",
            "count": count,
            "message": f"Traversed the entire list: total node count is {count}.",
        }
        self._last_operation = result
        return result

    def get_metrics(self) -> dict:
        return {
            "algorithm": "Singly Linked List",
            "node_structure": "Node(data, next)",
            "count": self._node_count,
            "is_empty": self.head is None,
            "head": (
                self.head.data.get("report_id")
                if self.head is not None and isinstance(self.head.data, dict)
                else (str(self.head.data) if self.head is not None else None)
            ),
            "operations_performed": self._operation_count,
        }

    def get_snapshot(self) -> dict:
        previous_last = dict(self._last_operation) if self._last_operation else {}
        nodes = []
        current = self.head
        position = 0
        while current is not None:
            nodes.append(self._serialize_node(current, position))
            current = current.next
            position += 1
        return {
            "success": True,
            "operation": "display",
            "head": nodes[0]["report_id"] if nodes else None,
            "count": position,
            "nodes": nodes,
            "formatted": self.format_chain(),
            "message": (
                "The linked list is empty (HEAD -> NULL)."
                if position == 0
                else f"Displayed {position} node(s) by traversing from HEAD to NULL."
            ),
            "metrics": self.get_metrics(),
            "last_operation": previous_last,
        }
