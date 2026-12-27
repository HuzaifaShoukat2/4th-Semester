
from datetime import datetime, timedelta
import json
import os
import sys


DEFAULT_BOOKS = {
    "101": {
        "title": "Computer Organization & Architecture",
        "author": "William Stallings",
        "issued": False,
        "category": "Computer Architecture",
        "shelf": "A-01",
        "issued_to": "",
        "student_id": "",
        "issued_at": "",
        "due_date": "",
    },
    "102": {
        "title": "Assembly Language for x86 Processors",
        "author": "Kip Irvine",
        "issued": False,
        "category": "Systems Programming",
        "shelf": "A-04",
        "issued_to": "",
        "student_id": "",
        "issued_at": "",
        "due_date": "",
    },
    "103": {
        "title": "Operating System Concepts",
        "author": "Abraham Silberschatz",
        "issued": True,
        "category": "Operating Systems",
        "shelf": "B-02",
        "issued_to": "Huzaifa Shoukat Ali",
        "student_id": "BCB-25S-044",
        "issued_at": (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d"),
        "due_date": (datetime.now() + timedelta(days=11)).strftime("%Y-%m-%d"),
    },
    "104": {
        "title": "Introduction to Computer Security",
        "author": "Matt Bishop",
        "issued": False,
        "category": "Cyber Security",
        "shelf": "C-01",
        "issued_to": "",
        "student_id": "",
        "issued_at": "",
        "due_date": "",
    },
}


class LibraryManagementSystem:
    def __init__(self, data_file=None):
        if data_file is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            data_file = os.path.join(base_dir, "library_data.json")
        self.data_file = data_file
        # Dictionary structure:
        # {book_id: {"title": str, "author": str, "issued": bool, ...}}
        self.books = {}
        self.history = []
        self.load_data()

    def load_data(self):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    payload = json.load(f)
                self.books = payload.get("books", {})
                self.history = payload.get("history", [])
                # Ensure all expected dictionary keys exist on every record
                for b_id, details in self.books.items():
                    details.setdefault("category", "General")
                    details.setdefault("shelf", "Main")
                    details.setdefault("issued_to", "")
                    details.setdefault("student_id", "")
                    details.setdefault("issued_at", "")
                    details.setdefault("due_date", "")
                return
            except (json.JSONDecodeError, OSError):
                pass

        # Seed with default dictionary records
        self.books = {k: dict(v) for k, v in DEFAULT_BOOKS.items()}
        self.history = [
            {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "action": "SYSTEM_INIT",
                "book_id": "101-104",
                "title": "Initial SMIU Catalog Loaded",
                "details": "4 core Cyber Security & CS textbooks initialized in local dictionary store.",
            }
        ]
        self.save_data()

    def save_data(self):
        payload = {
            "books": self.books,
            "history": self.history[:100],
        }
        tmp_file = f"{self.data_file}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp_file, self.data_file)

    def _log_event(self, action, book_id, title, details):
        self.history.insert(
            0,
            {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "action": action,
                "book_id": book_id,
                "title": title,
                "details": details,
            },
        )
        self.history = self.history[:100]

    def reset_to_defaults(self):
        self.books = {k: dict(v) for k, v in DEFAULT_BOOKS.items()}
        self.history = [
            {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "action": "SYSTEM_RESET",
                "book_id": "101-104",
                "title": "Catalog Reset to Default",
                "details": "Restored original SMIU Library inventory.",
            }
        ]
        self.save_data()
        return {"ok": True, "message": "Library catalog restored to default records."}

    # ------------------------------------------------------------------
    # Core Dictionary Operations (used by both Web UI and Console CLI)
    # ------------------------------------------------------------------

    def get_all_books(self):
        today = datetime.now().strftime("%Y-%m-%d")
        result = []
        for b_id, details in self.books.items():
            due = details.get("due_date", "")
            is_overdue = bool(details.get("issued") and due and due < today)
            result.append(
                {
                    "id": b_id,
                    "title": details["title"],
                    "author": details["author"],
                    "issued": details["issued"],
                    "category": details.get("category", "General"),
                    "shelf": details.get("shelf", "Main"),
                    "issued_to": details.get("issued_to", ""),
                    "student_id": details.get("student_id", ""),
                    "issued_at": details.get("issued_at", ""),
                    "due_date": due,
                    "overdue": is_overdue,
                }
            )
        return result

    def get_stats(self):
        books = self.get_all_books()
        total = len(books)
        issued = sum(1 for b in books if b["issued"])
        available = total - issued
        overdue = sum(1 for b in books if b["overdue"])
        categories = {}
        for b in books:
            cat = b["category"] or "General"
            categories[cat] = categories.get(cat, 0) + 1
        return {
            "total": total,
            "available": available,
            "issued": issued,
            "overdue": overdue,
            "categories": categories,
        }

    def add_book_record(self, b_id, title, author, category="General", shelf="Main"):
        b_id = (b_id or "").strip()
        title = (title or "").strip()
        author = (author or "").strip()
        category = (category or "General").strip() or "General"
        shelf = (shelf or "Main").strip() or "Main"

        if not b_id:
            return {"ok": False, "error": "Book ID cannot be empty."}
        if len(b_id) > 32 or any(ch in b_id for ch in ("/", "\\", "?", "#", " ")):
            return {"ok": False, "error": "Book ID must be <= 32 chars and cannot contain spaces, /, \\, ?, or #."}
        if b_id in self.books:
            return {"ok": False, "error": f"Record with ID '{b_id}' already exists in database."}
        if not title or not author:
            return {"ok": False, "error": "Title and Author fields cannot be blank."}

        self.books[b_id] = {
            "title": title,
            "author": author,
            "issued": False,
            "category": category,
            "shelf": shelf,
            "issued_to": "",
            "student_id": "",
            "issued_at": "",
            "due_date": "",
        }
        self._log_event("ADD_BOOK", b_id, title, f"Added by {author} ({category}, Shelf {shelf}).")
        self.save_data()
        return {"ok": True, "message": f"Book '{title}' (ID: {b_id}) successfully registered in inventory."}

    def update_book_record(self, b_id, title, author, category="General", shelf="Main"):
        b_id = (b_id or "").strip()
        if b_id not in self.books:
            return {"ok": False, "error": f"Book ID '{b_id}' does not exist in inventory."}
        title = (title or "").strip()
        author = (author or "").strip()
        if not title or not author:
            return {"ok": False, "error": "Title and Author fields cannot be blank."}

        self.books[b_id]["title"] = title
        self.books[b_id]["author"] = author
        self.books[b_id]["category"] = (category or "General").strip() or "General"
        self.books[b_id]["shelf"] = (shelf or "Main").strip() or "Main"
        self._log_event("EDIT_BOOK", b_id, title, f"Updated metadata ({author}, {self.books[b_id]['category']}).")
        self.save_data()
        return {"ok": True, "message": f"Book '{title}' (ID: {b_id}) updated."}

    def delete_book_record(self, b_id):
        b_id = (b_id or "").strip()
        if b_id not in self.books:
            return {"ok": False, "error": f"Book ID '{b_id}' does not exist in inventory."}
        if self.books[b_id]["issued"]:
            return {"ok": False, "error": f"Cannot delete '{self.books[b_id]['title']}' while it is currently ISSUED."}
        removed = self.books.pop(b_id)
        self._log_event("DELETE_BOOK", b_id, removed["title"], f"Removed from inventory.")
        self.save_data()
        return {"ok": True, "message": f"Book '{removed['title']}' (ID: {b_id}) deleted from inventory."}

    def search_books_query(self, query):
        q = (query or "").strip().lower()
        if not q:
            return self.get_all_books()
        matches = []
        for item in self.get_all_books():
            if (
                q == item["id"].lower()
                or q in item["title"].lower()
                or q in item["author"].lower()
                or q in item["category"].lower()
                or q in item["issued_to"].lower()
                or q in item["student_id"].lower()
            ):
                matches.append(item)
        return matches

    def issue_book_record(self, b_id, borrower="Student", student_id="", days=14):
        b_id = (b_id or "").strip()
        if b_id not in self.books:
            return {"ok": False, "error": f"Book ID '{b_id}' does not exist in inventory."}
        if self.books[b_id]["issued"]:
            return {
                "ok": False,
                "error": f"'{self.books[b_id]['title']}' is currently marked as ISSUED. Cannot checkout until returned.",
            }

        try:
            days = max(1, min(90, int(days)))
        except (TypeError, ValueError):
            days = 14

        borrower = (borrower or "").strip() or "Walk-in Member"
        student_id = (student_id or "").strip()
        issued_at = datetime.now().strftime("%Y-%m-%d")
        due_date = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")

        self.books[b_id]["issued"] = True
        self.books[b_id]["issued_to"] = borrower
        self.books[b_id]["student_id"] = student_id
        self.books[b_id]["issued_at"] = issued_at
        self.books[b_id]["due_date"] = due_date

        who = f"{borrower} ({student_id})" if student_id else borrower
        self._log_event("ISSUE_BOOK", b_id, self.books[b_id]["title"], f"Issued to {who} until {due_date}.")
        self.save_data()
        return {
            "ok": True,
            "message": f"Transaction Approved: '{self.books[b_id]['title']}' issued to {who} (Due: {due_date}).",
        }

    def return_book_record(self, b_id):
        b_id = (b_id or "").strip()
        if b_id not in self.books:
            return {"ok": False, "error": f"Book ID '{b_id}' does not exist in inventory."}
        if not self.books[b_id]["issued"]:
            return {
                "ok": False,
                "error": f"'{self.books[b_id]['title']}' is already marked as AVAILABLE.",
            }

        prev_borrower = self.books[b_id].get("issued_to", "") or "Member"
        self.books[b_id]["issued"] = False
        self.books[b_id]["issued_to"] = ""
        self.books[b_id]["student_id"] = ""
        self.books[b_id]["issued_at"] = ""
        self.books[b_id]["due_date"] = ""

        self._log_event("RETURN_BOOK", b_id, self.books[b_id]["title"], f"Returned by {prev_borrower}.")
        self.save_data()
        return {
            "ok": True,
            "message": f"Return Accepted: '{self.books[b_id]['title']}' marked as AVAILABLE.",
        }

    # ------------------------------------------------------------------
    # Original Console CLI Methods (preserved for backwards compatibility)
    # ------------------------------------------------------------------

    def display_menu(self):
        print("\n" + "=" * 52)
        print("    SMIU LIBRARY MANAGEMENT SYSTEM - CONSOLE CLI")
        print("=" * 52)
        print("  [1] View Complete Book Catalog")
        print("  [2] Add New Book Record")
        print("  [3] Search Book by ID or Title")
        print("  [4] Issue a Book (Checkout)")
        print("  [5] Return a Book (Check-in)")
        print("  [6] Terminate System")
        print("=" * 52)

    def view_books(self):
        print("\n" + "-" * 88)
        print("                         CURRENT LIBRARY INVENTORY")
        print("-" * 88)
        if not self.books:
            print("  Notice: Inventory is empty. No records available.")
            return

        print(f"  {'Book ID':<9} | {'Title':<42} | {'Author':<22} | {'Status':<10}")
        print("  " + "-" * 84)

        for b_id, details in self.books.items():
            status = "Issued" if details["issued"] else "Available"
            print(f"  {b_id:<9} | {details['title']:<42} | {details['author']:<22} | {status:<10}")
        print("-" * 88)

    def add_book(self):
        print("\n>>> MODULE: ADD NEW BOOK RECORD")
        b_id = input("  Enter Unique Book ID (e.g., 105): ").strip()
        title = input("  Enter Book Title: ").strip()
        author = input("  Enter Author Name: ").strip()
        res = self.add_book_record(b_id, title, author)
        if res["ok"]:
            print(f"  [+] Success: {res['message']}")
        else:
            print(f"  [!] Error: {res['error']}")

    def search_book(self):
        print("\n>>> MODULE: SEARCH INVENTORY")
        query = input("  Enter Book ID or Title keyword: ").strip()
        if not query:
            print("  [!] Error: Search term cannot be empty.")
            return

        found_records = self.search_books_query(query)
        if not found_records:
            print(f"  [-] Result: No records matching query '{query}' were found.")
            return

        print(f"\n  Found {len(found_records)} matching record(s):")
        print("  " + "-" * 80)
        for item in found_records:
            status = "Issued" if item["issued"] else "Available"
            print(f"  * ID:      {item['id']}")
            print(f"    Title:   {item['title']}")
            print(f"    Author:  {item['author']}")
            print(f"    Status:  {status}")
            print("  " + "-" * 80)

    def issue_book(self):
        print("\n>>> MODULE: ISSUE BOOK (CHECKOUT)")
        b_id = input("  Enter Book ID to issue: ").strip()
        res = self.issue_book_record(b_id)
        if res["ok"]:
            print(f"  [+] {res['message']}")
        else:
            print(f"  [!] {res['error']}")

    def return_book(self):
        print("\n>>> MODULE: RETURN BOOK (CHECK-IN)")
        b_id = input("  Enter Book ID to return: ").strip()
        res = self.return_book_record(b_id)
        if res["ok"]:
            print(f"  [+] {res['message']}")
        else:
            print(f"  [!] {res['error']}")

    def run(self):
        while True:
            self.display_menu()
            choice = input("  Enter choice [1-6]: ").strip()

            if choice == "1":
                self.view_books()
            elif choice == "2":
                self.add_book()
            elif choice == "3":
                self.search_book()
            elif choice == "4":
                self.issue_book()
            elif choice == "5":
                self.return_book()
            elif choice == "6":
                print("\n  Terminating Library Management System session.")
                print("  Developed by Huzaifa, Husnain, and Sualeh. Goodbye!\n")
                sys.exit(0)
            else:
                print("  [!] Invalid selection. Please enter a numerical option from 1 to 6.")


if __name__ == "__main__":
    app = LibraryManagementSystem()
    app.run()
