"""
SMIU Library Management System - Localhost Web Server
Pure Python stdlib HTTP server backed by LibraryManagementSystem (dictionary + local JSON).
No database, no Node.js, no external dependencies required.
"""

import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
import threading
from urllib.parse import parse_qs, unquote, urlparse
import webbrowser

from library_system import LibraryManagementSystem


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

lms = LibraryManagementSystem()
lms_lock = threading.Lock()


class LibraryHTTPHandler(BaseHTTPRequestHandler):
    server_version = "SMIU-LMS/2.0"

    def log_message(self, format, *args):
        # Clean concise console log
        print(f"[LMS] {self.address_string()} - {format % args}")

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, filepath, content_type):
        if not os.path.isfile(filepath):
            self.send_error(404, "File not found")
            return
        with open(filepath, "rb") as f:
            content = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _read_json_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
        except ValueError:
            return {}
        if length <= 0 or length > 1024 * 1024:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            return self._send_file(os.path.join(STATIC_DIR, "index.html"), "text/html; charset=utf-8")

        if path.startswith("/static/"):
            rel = path[len("/static/"):].lstrip("/")
            if ".." in rel or "/" in rel or "\\" in rel:
                return self.send_error(403, "Forbidden")
            ext = os.path.splitext(rel)[1].lower()
            mime = {
                ".css": "text/css; charset=utf-8",
                ".js": "application/javascript; charset=utf-8",
                ".html": "text/html; charset=utf-8",
                ".svg": "image/svg+xml",
                ".png": "image/png",
            }.get(ext, "application/octet-stream")
            return self._send_file(os.path.join(STATIC_DIR, rel), mime)

        if path == "/api/books":
            params = parse_qs(parsed.query)
            query = params.get("q", [""])[0]
            status_filter = params.get("status", ["all"])[0].lower()
            category_filter = params.get("category", ["all"])[0]

            with lms_lock:
                books = lms.search_books_query(query)
                if status_filter == "available":
                    books = [b for b in books if not b["issued"]]
                elif status_filter == "issued":
                    books = [b for b in books if b["issued"]]
                elif status_filter == "overdue":
                    books = [b for b in books if b["overdue"]]

                if category_filter and category_filter.lower() != "all":
                    books = [b for b in books if b["category"].lower() == category_filter.lower()]

                stats = lms.get_stats()
                history = list(lms.history)

            return self._send_json({"books": books, "stats": stats, "history": history})

        if path == "/api/export/csv":
            with lms_lock:
                books = lms.get_all_books()
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["Book ID", "Title", "Author", "Category", "Shelf", "Status", "Issued To", "Student ID", "Issued Date", "Due Date"])
            for b in books:
                writer.writerow([
                    b["id"],
                    b["title"],
                    b["author"],
                    b["category"],
                    b["shelf"],
                    "Overdue" if b["overdue"] else ("Issued" if b["issued"] else "Available"),
                    b["issued_to"],
                    b["student_id"],
                    b["issued_at"],
                    b["due_date"],
                ])
            payload = buf.getvalue().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="smiu_library_catalog.csv"')
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        if path == "/api/export/json":
            with lms_lock:
                data = {"books": lms.books, "history": lms.history}
            payload = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="smiu_library_backup.json"')
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        self.send_error(404, "Endpoint not found")

    def do_POST(self):
        path = urlparse(self.path).path
        data = self._read_json_body()

        if path == "/api/books":
            with lms_lock:
                res = lms.add_book_record(
                    data.get("id", ""),
                    data.get("title", ""),
                    data.get("author", ""),
                    data.get("category", "General"),
                    data.get("shelf", "Main"),
                )
            return self._send_json(res, status=201 if res["ok"] else 400)

        if path == "/api/reset":
            with lms_lock:
                res = lms.reset_to_defaults()
            return self._send_json(res, status=200)

        if path.startswith("/api/books/") and path.endswith("/issue"):
            book_id = unquote(path[len("/api/books/"):-len("/issue")]).strip("/")
            with lms_lock:
                res = lms.issue_book_record(
                    book_id,
                    borrower=str(data.get("borrower", "") or "").strip() or "Walk-in Member",
                    student_id=str(data.get("student_id", "") or ""),
                    days=data.get("days", 14),
                )
            return self._send_json(res, status=200 if res["ok"] else 400)

        if path.startswith("/api/books/") and path.endswith("/return"):
            book_id = unquote(path[len("/api/books/"):-len("/return")]).strip("/")
            with lms_lock:
                res = lms.return_book_record(book_id)
            return self._send_json(res, status=200 if res["ok"] else 400)

        self.send_error(404, "Endpoint not found")

    def do_PUT(self):
        path = urlparse(self.path).path
        if path.startswith("/api/books/"):
            book_id = unquote(path[len("/api/books/"):]).strip("/")
            data = self._read_json_body()
            with lms_lock:
                res = lms.update_book_record(
                    book_id,
                    data.get("title", ""),
                    data.get("author", ""),
                    data.get("category", "General"),
                    data.get("shelf", "Main"),
                )
            return self._send_json(res, status=200 if res["ok"] else 400)
        self.send_error(404, "Endpoint not found")

    def do_DELETE(self):
        path = urlparse(self.path).path
        if path.startswith("/api/books/"):
            book_id = unquote(path[len("/api/books/"):]).strip("/")
            with lms_lock:
                res = lms.delete_book_record(book_id)
            return self._send_json(res, status=200 if res["ok"] else 400)
        self.send_error(404, "Endpoint not found")


def run_server(host="127.0.0.1", port=8000, open_browser=False):
    server = ThreadingHTTPServer((host, port), LibraryHTTPHandler)
    url = f"http://{host}:{port}"
    print("=" * 60)
    print("  SMIU LIBRARY MANAGEMENT SYSTEM - LOCALHOST WEB UI")
    print("=" * 60)
    print(f"  Running on: {url}")
    print(f"  Local store: {lms.data_file}")
    print("  Press Ctrl+C to stop the server.")
    print("=" * 60)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down SMIU Library Management System...")
        server.server_close()


if __name__ == "__main__":
    import sys
    should_open = "--no-browser" not in sys.argv
    run_server(open_browser=should_open)
