import http.client
import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from serve_static_artifact import create_artifact_server  # noqa: E402

FILES = {
    "index.html": "<!doctype html><title>Current</title>\n",
    "index.md": "# Current\n",
    "archive/index.html": "<!doctype html><title>Archive</title>\n",
    "archive/2026-01-01T00-00-00Z/index.html": "<!doctype html><title>Dated</title>\n",
    "archive/2026-01-01T00-00-00Z/report.md": "# Dated\n",
    "archive/2026-01-01T00-00-00Z/evidence-manifest.json": '{"schema_version": 1}\n',
    "publication-history/index.html": "<!doctype html><title>History</title>\n",
    "static/icon.svg": '<svg xmlns="http://www.w3.org/2000/svg"></svg>\n',
    "static/favicon.ico": "ico",
    "static/social-preview.png": "png",
    "static/style.css": "body{}\n",
    "static/app.js": "void 0;\n",
    "robots.txt": (
        "User-agent: *\nAllow: /\n\n"
        "Sitemap: https://grcinsight.ricomanifesto.com/sitemap.xml\n"
    ),
    "sitemap.xml": "<urlset></urlset>\n",
    "README.md": "# Static site\n",
}
DIGEST = "b" * 64


@pytest.fixture
def server_address(tmp_path: Path) -> Iterator[tuple[str, int]]:
    root = tmp_path / "artifact"
    for relative_path, content in FILES.items():
        target = root / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    (tmp_path / "secret.txt").write_text("outside\n")
    (root / "static" / "linked.txt").symlink_to(tmp_path / "secret.txt")
    (root / "linked-dir").symlink_to(root / "archive")

    server = create_artifact_server(
        root=root, site="GRCInsight", inventory_digest=DIGEST, port=0
    )
    # shutdown() waits for the next poll, and the default interval is 0.5 seconds.
    thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
    thread.start()
    try:
        yield server.server_address[0], server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()


def _request(address: tuple[str, int], path: str):
    connection = http.client.HTTPConnection(*address, timeout=10)
    connection.putrequest("GET", path, skip_accept_encoding=True)
    connection.endheaders()
    response = connection.getresponse()
    body = response.read()
    connection.close()
    return response.status, dict(response.getheaders()), body


@pytest.mark.parametrize(
    "route",
    [
        "/static/",
        "/static",
        "/missing.html",
        "/index.html/",
        "/static/linked.txt",
        "/linked-dir/",
        "/linked-dir/index.html",
        "/../secret.txt",
        "/%2e%2e/secret.txt",
        "/static/..%2f..%2fsecret.txt",
        "/static/..%5c..%5csecret.txt",
        "/index.html%00.png",
        "//etc/passwd",
    ],
)
def test_returns_404_without_listing_symlinks_or_traversal(server_address, route):
    assert _request(server_address, "/archive/")[0] == 200
    status, _, content = _request(server_address, route)

    assert status == 404
    assert b"outside" not in content
    assert b"Directory listing" not in content
    assert b"<a href" not in content
