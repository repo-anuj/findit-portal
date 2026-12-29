# FindIt – Smart Lost & Found Management System
## MCA Data Structures Mini-Project Documentation

---

## 1. Project Title
**FindIt – Smart Lost & Found Management System**

## 2. Abstract
FindIt is a full-stack web application designed for college campuses to streamline the reporting, discovery, verification, and recovery of lost and found personal belongings. Built with Python, Flask, SQLite, HTML5, CSS3, and JavaScript, the project bridges theoretical Data Structures with real-world web engineering by manually implementing and integrating two core syllabus algorithms: **Hashing with Modulo Division and Linear Probing** for Report ID lookup, and a **Singly Linked List** for active report lifecycle management. An interactive Algorithm Visualizer embedded in the Administrator Console enables live step-by-step demonstration of collisions, linear probing, tombstone deletion, pointer traversal, insertion, and deletion.

## 3. Introduction
On university campuses, students frequently misplace identity cards, wallets, earphones, keys, books, water bottles, watches, and electronic accessories. Traditional recovery depends on scattered notice boards, WhatsApp groups, or manual registers maintained by security offices. FindIt replaces these fragmented channels with a structured, secure, and searchable web portal backed by custom Data Structures.

## 4. Problem Statement
Existing campus lost-and-found processes lack centralized tracking, structured search by unique identifier, protection against fraudulent ownership claims, and clear audit trails. From an academic standpoint, students often learn Hashing and Linked Lists solely as isolated console programs. There is a need for a real-world web platform that solves campus item recovery while visibly demonstrating how those Data Structures operate internally.

## 5. Objectives
1. Provide a clean, responsive portal for students, guests, and administrators to manage lost and found belongings.
2. Manually implement a custom **Hash Table** using Modulo Division (`h(key) = key % table_size`) and Linear Probing (`h(key, i) = (h(key) + i) % table_size`) with proper tombstone deletion and resizing.
3. Manually implement a custom **Singly Linked List** supporting Create, Display, Insertion (beginning/end/position), Deletion (first/last/position/by ID), Search, Traversal, and Count operations.
4. Integrate both custom structures into live application workflows synchronized with SQLite on startup and every mutation.
5. Enforce secure authentication, password hashing, CSRF protection, safe image uploads, and backend role-based access control.
6. Provide an interactive **Algorithm Visualizer** wired directly to the production Python algorithm classes for classroom demonstration.

## 6. Scope of the Project
- **In Scope:** User registration/login, lost & found reporting with optional photos, Report ID Hash Table search, SQL multi-filter browsing, privacy-preserving ownership claims, admin moderation console, notifications, live algorithm telemetry, and interactive visualizer.
- **Out of Scope (Future):** Automated email/SMS gateways, AI image similarity matching, mobile native apps, and multi-campus tenancy.

## 7. Existing System
- Manual paper registers at campus security desks.
- Unstructured messaging group posts that scroll out of view.
- No unique Report ID indexing or verification workflow.
- Sensitive item details publicly exposed, increasing fraudulent claims.

## 8. Proposed System
- Centralized web application with Guest, Student, and Admin roles.
- Unique sequential Report IDs (`FI1001`, `FI1002`, ...) indexed via a custom open-addressing Hash Table.
- Active reports maintained in a custom Singly Linked List traversed from `HEAD` to `NULL`.
- Private `identifying_features` visible only to the reporter and administrator.
- Formal claim submission, admin review, approval/rejection notifications, and item return lifecycle.

## 9. Hardware Requirements
- Processor: Dual-core x86_64 or ARM64 CPU (1.5 GHz+)
- RAM: 2 GB minimum (4 GB recommended)
- Storage: 250 MB free disk space
- Display: 1280×720 or higher (responsive on tablets & mobile devices)

## 10. Software Requirements
- Operating System: Linux (Ubuntu/Debian/Fedora or equivalent)
- Python 3.10+ (tested on Python 3.12.3)
- Modern web browser (Chrome, Firefox, Edge, Safari)
- Libraries: Flask, Werkzeug, Pillow, pytest, SQLite3 (built into Python)

## 11. Technology Stack
| Layer | Technology |
|-------|------------|
| Frontend | HTML5, CSS3 (custom dark navy & blue design system), Vanilla JavaScript, inline SVG icons |
| Backend | Python 3, Flask 3.x |
| Authentication & Security | Werkzeug password hashing (`scrypt`/`pbkdf2`), Flask HTTPOnly/SameSite sessions, custom CSRF token validation, backend RBAC |
| Image Validation | Pillow (`Image.open().verify()` + safe re-encoding & UUID filenames) |
| Database | SQLite3 with foreign keys and B-tree indexes |
| Data Structures | Custom `HashTable` (`algorithms/hashing.py`) & `SinglyLinkedList` (`algorithms/linked_list.py`) |
| Testing | pytest (unit + end-to-end integration suites) |

## 12. System Architecture

```mermaid
flowchart TD
    UI["Browser UI (Templates + CSS + JS)"] -->|HTTP / Fetch + CSRF| FLASK["Flask Controller (app.py)"]
    FLASK --> AUTH["Auth, Session & RBAC Middleware"]
    AUTH --> RS["Report Service"]
    AUTH --> CS["Claim Service"]
    AUTH --> AS["Algorithm Manager (services/algorithm_service.py)"]
    RS --> DB[("SQLite Database (findit.db)")]
    CS --> DB
    RS --> AS
    CS --> AS
    AS --> HT["Custom HashTable (Modulo + Linear Probing)"]
    AS --> LL["Custom SinglyLinkedList (Node -> next)"]
    DB -.->|"Rebuild on startup"| AS
```

## 13. Database Design
Five normalized tables stored in `database/findit.db`:
- **users:** `id`, `name`, `email` (UNIQUE), `password_hash`, `role` (`student` | `admin`), `created_at`
- **categories:** `id`, `category_name` (UNIQUE), `icon`, `created_at`
- **reports:** `id`, `report_id` (UNIQUE), `user_id` (FK), `item_name`, `category`, `description`, `report_type` (`LOST` | `FOUND`), `location`, `report_date`, `approximate_time`, `identifying_features`, `contact_preference`, `image_filename`, `status` (`ACTIVE` | `CLAIMED` | `RETURNED` | `CLOSED`), `created_at`, `updated_at`
- **claims:** `id`, `report_id` (FK), `user_id` (FK), `ownership_description`, `contact_preference`, `status` (`PENDING` | `APPROVED` | `REJECTED`), `admin_remarks`, `created_at`, `updated_at`
- **notifications:** `id`, `user_id` (FK), `message`, `link`, `is_read`, `created_at`

## 14. ER Diagram

```mermaid
erDiagram
    USERS ||--o{ REPORTS : submits
    USERS ||--o{ CLAIMS : files
    USERS ||--o{ NOTIFICATIONS : receives
    REPORTS ||--o{ CLAIMS : receives
    CATEGORIES ||--o{ REPORTS : classifies

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role
        timestamp created_at
    }
    REPORTS {
        int id PK
        string report_id UK
        int user_id FK
        string item_name
        string category
        string report_type
        string location
        string status
    }
    CLAIMS {
        int id PK
        string report_id FK
        int user_id FK
        string ownership_description
        string status
        string admin_remarks
    }
    CATEGORIES {
        int id PK
        string category_name UK
        string icon
    }
    NOTIFICATIONS {
        int id PK
        int user_id FK
        string message
        int is_read
    }
```

## 15. Data Flow Diagram (Level 1)

```mermaid
flowchart LR
    Guest["Guest / Student"] -->|"Search / Browse"| P1["Search & Browse"]
    Student["Student"] -->|"Lost/Found Form"| P2["Report Management"]
    Student -->|"Proof of Ownership"| P3["Claim Workflow"]
    Admin["Administrator"] -->|"Approve / Return"| P3
    Admin -->|"Interactive Demo"| P4["Algorithm Visualizer"]

    P1 -->|"Report ID query"| HT["Hash Table Lookup"]
    P1 -->|"Keyword/Filter"| DB[("SQLite")]
    P2 -->|"Persist"| DB
    P2 -->|"Insert / Update / Delete"| HT
    P2 -->|"Insert / Update / Delete"| LL["Singly Linked List"]
    P3 -->|"Update Status"| DB
    P3 -->|"Remove if RETURNED"| LL
    P4 -->|"Calls live classes"| HT
    P4 -->|"Calls live classes"| LL
```

## 16. Algorithm Explanations
FindIt strictly avoids substituting Python `dict` for the Hash Table or Python `list` for the Singly Linked List:
- `algorithms/hashing.py` implements an open-addressed fixed-size slot array (`[None] * size`) storing `HashEntry(key, value, is_deleted)` records.
- `algorithms/linked_list.py` implements custom `Node(data, next)` objects chained through `.next` references starting from `self.head`.

## 17. Hashing Algorithm and Flowchart

```mermaid
flowchart TD
    Start(["Start: Insert(key, value)"]) --> Key["Extract numeric key from Report ID"]
    Key --> Resize{"auto_resize & load > 0.70?"}
    Resize -->|Yes| Rehash["Resize to next prime >= 2*size & rehash active keys"]
    Resize -->|No| Home["home = key % table_size; i = 0"]
    Rehash --> Home
    Home --> Probe["idx = (home + i) % table_size"]
    Probe --> Check{"Slot[idx] state?"}
    Check -->|EMPTY| Place["Insert at first tombstone or idx"]
    Check -->|DELETED| Mark["Remember first tombstone; i++"]
    Check -->|OCCUPIED & same key| Dup["Reject duplicate key"]
    Check -->|OCCUPIED & diff key| Coll["collision++; i++"]
    Mark --> Loop{"i < table_size?"}
    Coll --> Loop
    Loop -->|Yes| Probe
    Loop -->|No| Full["Use saved tombstone or return Table Full"]
    Place --> Done(["Return trace steps & final index"])
    Dup --> Done
    Full --> Done
```

## 18. Modulo Division Explanation
Modulo Division maps an integer key into the array bounds `[0, table_size - 1]`:

\[
h(k) = k \bmod m
\]

For example, Report ID `FI1001` yields numeric key `1001`. With the live table capacity `m = 17`:

\[
h(1001) = 1001 \bmod 17 = 15
\]

When `FI1018` is inserted (`1018 mod 17 = 15`), both map to slot `15`, demonstrating a real collision in the seeded campus dataset!

## 19. Linear Probing Explanation
When slot `h(k)` is already occupied by a different key, Linear Probing searches sequentially with wrap-around:

\[
h(k, i) = (h(k) + i) \bmod m, \quad i = 0, 1, 2, \dots, m - 1
\]

- **Tombstone Deletion:** Deleting a record marks `slot.is_deleted = True` rather than setting the slot to `None`. Searches skip tombstones and only terminate on truly `EMPTY` (`None`) slots, preventing broken probe chains.
- **Duplicate Prevention on Insert:** Even when a tombstone is spotted early, insertion continues probing until an `EMPTY` slot or full cycle to guarantee no duplicate exists further in the chain.
- **Time Complexity:** Average `O(1)` for insert/search/delete at moderate load factors (`< 0.70`), worst-case `O(n)`.

## 20. Singly Linked List Explanation
Each active report node contains:
```python
class Node:
    def __init__(self, data, next_node=None):
        self.data = data
        self.next = next_node
```
The list maintains `self.head` pointing to the first active report and terminates at `NULL` (`None`).

- **Application Integration:** Newly reported items are inserted at `HEAD` (`O(1)`) so the Landing Page and Student Dashboard display recent active items by traversing the list from `HEAD` to `NULL`. When an item is marked `RETURNED` or deleted, its node is unlinked from the active list while remaining searchable in SQLite and the Hash Table (for returned history).

## 21. Linked List Operations & Complexity
| Operation | Complexity | Behavior |
|-----------|------------|----------|
| `create(items)` | O(n) | Initializes empty list or populates nodes sequentially |
| `display()` | O(n) | Traverses from `HEAD` to `NULL`, returning chain and nodes |
| `insert_at_beginning(data)` | O(1) | Prepends node and reassigns `HEAD` |
| `insert_at_end(data)` | O(n) | Traverses to tail and links new node |
| `insert_at_position(data, pos)` | O(n) | Validates `0 <= pos <= count`, traverses to `pos-1`, relinks |
| `delete_first()` | O(1) | Advances `HEAD` to `HEAD.next` |
| `delete_last()` | O(n) | Traverses to penultimate node, sets `.next = None` |
| `delete_at_position(pos)` | O(n) | Validates `0 <= pos < count`, bypasses target node |
| `delete_by_report_id(id)` | O(n) | Locates matching node and relinks predecessor |
| `search(query)` | O(n) | Traverses sequentially returning node & step count |
| `count_nodes()` | O(n) | Explicitly counts nodes from `HEAD` to `NULL` |

## 22. Application Screenshots
Run the application via `./run.sh` and capture screenshots of the following views for your final submitted PDF/binder:
1. Landing Page (`/`) showing hero search, live DS metrics card, recent items, and categories.
2. Browse Page (`/browse?q=FI1001`) highlighting the Hash Table Lookup banner with `key`, `h(key)`, `slot`, and `probes`.
3. Item Details Page (`/items/FI1001`) displaying the Hash Table Lookup Proof Card and Claim Form.
4. Student Dashboard (`/dashboard`) and Report Lost/Found form (`/report/lost`).
5. Admin Console (`/admin`) with Claims, Reports, Users, Categories, and DS telemetry.
6. Algorithm Visualizer (`/admin/visualizer`) in both **Sandbox Demo** and **Live SQLite Structures** modes.

## 23. Testing and Test Cases
Automated verification is executed via:
```bash
.venv/bin/python -m pytest -v
```
Key test cases covered:
1. **Hash Key Extraction:** Valid `FI1001` / numeric keys; rejection of empty, negative, alphabetic, and boolean inputs.
2. **Modulo & Linear Probing:** Exact index computation, collision stepping, and wrap-around at table end.
3. **Tombstone Safety:** Deleting a middle colliding key does not break lookup of downstream keys; reinsertion reuses tombstone slots without allowing duplicates further along the chain.
4. **Capacity Handling:** Returns `table_full` cleanly when `auto_resize=False`; rehashes into larger prime table when `auto_resize=True`.
5. **Linked List Edge Cases:** Empty list operations, single-node deletions, out-of-bounds positions, and ID-based deletion/update.
6. **Application Security & Lifecycle:** Guest redirect, CSRF `403` enforcement, student `403` on admin/visualizer routes, ownership checks, image validation, claim deduplication, returned item removal from active Linked List, deletion tombstone sync, and restart rebuild from SQLite.

## 24. Advantages
- Genuine integration of manual Data Structures into a production-style web app.
- Zero external paid APIs or heavy JavaScript build chains; runs offline on Linux.
- Strong security hygiene (password hashing, CSRF tokens, RBAC, Pillow image sanitization, parameterized SQL).
- Interactive Algorithm Visualizer makes viva and classroom demonstrations engaging and transparent.

## 25. Limitations
- In-memory Data Structures live inside a single Flask process (multi-worker deployments would require shared state or message bus resync).
- Linear Probing can experience primary clustering under very high load factors (mitigated in live mode by prime sizing and `0.70` auto-resize threshold).
- No automated email/SMS transport yet (notifications are in-app).

## 26. Future Enhancements
- Automated email alerts via SMTP for claim approvals/rejections.
- Potential Lost-to-Found match suggestions using category, location, and date proximity.
- Optional Double Hashing or Quadratic Probing comparison mode in the Algorithm Visualizer.
- QR code generation for each report ID for physical security desk tags.

## 27. Conclusion
FindIt successfully combines modern full-stack web development with rigorous manual implementations of **Hashing (Modulo Division + Linear Probing)** and **Singly Linked Lists**. It solves a genuine campus problem while providing clear visual proof, automated test coverage, and clean modular architecture suitable for MCA academic evaluation.
