#!/usr/bin/env python3
import http.server
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading

REPO = "acme/demo"
ISSUE = {
    "number": 1,
    "title": "Stub issue",
    "state": "open",
    "type": {"name": "Feature"},
    "labels": [{"name": "enhancement"}],
    "assignees": [],
    "milestone": None,
    "user": {"login": "acme"},
    "created_at": "2026-11-26T00:00:00Z",
    "updated_at": "2026-11-26T00:00:00Z",
    "html_url": "https://example.test/1",
    "body": "Issue body",
}
PR = {
    "number": 9,
    "title": "Stub PR",
    "state": "open",
    "draft": True,
    "labels": [],
    "milestone": None,
    "user": {"login": "acme"},
    "created_at": "2026-11-26T00:00:00Z",
    "updated_at": "2026-11-26T00:00:00Z",
    "html_url": "https://example.test/9",
    "body": "PR body",
}
GQL = {
    "repository": {
        "issues": {
            "nodes": [{"number": 1, "linkedBranches": {"nodes": []}}]
        },
        "pullRequests": {
            "nodes": [
                {
                    "number": 9,
                    "closingIssuesReferences": {"nodes": [{"number": 1}]},
                }
            ]
        },
    }
}
RATE = {"resources": {"core": {"remaining": 5000, "limit": 5000, "reset": 0}}}
DOCS = ("acme/demo.issues/1/issue.md", "acme/demo.pr/9/pr.md")
PATCHES = []


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/rate_limit"):
            self._send(RATE)
        elif "/issues/" in self.path:
            self._send(ISSUE)
        elif "/issues" in self.path:
            self._send([ISSUE])
        elif "/pulls" in self.path:
            self._send([PR])
        else:
            self._send({}, 404)

    def do_PATCH(self):
        size = int(self.headers.get("Content-Length", 0))
        PATCHES.append(self.rfile.read(size).decode())
        self._send({"updated_at": ISSUE["updated_at"]})

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path.endswith("/graphql"):
            self._send({"data": GQL})
        else:
            self._send({}, 404)


def main():
    here = pathlib.Path(__file__).resolve().parent.parent
    binary = here / "target" / "debug" / "ghvfs"
    if len(sys.argv) > 1:
        binary = pathlib.Path(sys.argv[1])
    if not binary.is_file():
        sys.exit("smoke: %s is missing, run `cargo build` first" % binary)
    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = dict(
        os.environ,
        GH_TOKEN="stub-token",
        GHVFS_API="http://127.0.0.1:%d/api" % server.server_address[1],
    )
    root = pathlib.Path(tempfile.mkdtemp(prefix="ghvfs-smoke-"))
    try:
        for args in (("sync", "--repo", REPO), ("apply",)):
            run = subprocess.run(
                [str(binary), *args, "--root", str(root)],
                env=env,
                capture_output=True,
                text=True,
            )
            print(run.stdout.strip() or run.stderr.strip())
            if run.returncode != 0:
                sys.exit(
                    "smoke: `ghvfs %s` exited %d" % (args[0], run.returncode)
                )
        for rel in DOCS:
            if not (root / rel).is_file():
                sys.exit("smoke: %s was not written" % rel)
        if PATCHES:
            sys.exit(
                "smoke: the dry-run `apply` sent %d PATCH request(s)"
                % len(PATCHES)
            )
    finally:
        server.shutdown()
        shutil.rmtree(root, ignore_errors=True)
    print("smoke: ok")


if __name__ == "__main__":
    main()
