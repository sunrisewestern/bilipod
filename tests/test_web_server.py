import http.client
import socket
import threading
import time

import pytest

from src.bilipod.executing import web_server
from src.bilipod.executing.web_server import _resolve_within, run_web_server
from src.bilipod.utils.config_parser import ServerConfig


def test_resolve_within_allows_paths_inside_base(tmp_path):
    (tmp_path / "feed.xml").write_text("<rss/>", encoding="utf-8")

    assert _resolve_within(tmp_path, "feed.xml") == (tmp_path / "feed.xml").resolve()
    assert _resolve_within(tmp_path, "/feed.xml") == (tmp_path / "feed.xml").resolve()
    assert (
        _resolve_within(tmp_path, "sub/../feed.xml")
        == (tmp_path / "feed.xml").resolve()
    )


@pytest.mark.parametrize(
    "relative_path",
    ["../secret.txt", "../../../../../../etc/hostname", "sub/../../secret.txt"],
)
def test_resolve_within_rejects_paths_outside_base(tmp_path, relative_path):
    base = tmp_path / "base"
    base.mkdir()

    assert _resolve_within(base, relative_path) is None


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def server(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "feed.xml").write_text("<rss/>", encoding="utf-8")
    # Files next to the data dir that must never be served.
    (tmp_path / "config.yaml").write_text("sessdata: secret\n", encoding="utf-8")
    (tmp_path / "leak.xml").write_text("<leak/>", encoding="utf-8")

    port = _free_port()
    thread = threading.Thread(
        target=run_web_server,
        args=(ServerConfig(port=port, bind_address="127.0.0.1"), data_dir),
        daemon=True,
    )
    thread.start()
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.1).close()
            break
        except OSError:
            time.sleep(0.05)
    return port


def _get(port: int, path: str):
    # http.client sends the path as given, without collapsing "..".
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("GET", path)
    resp = conn.getresponse()
    body = resp.read()
    conn.close()
    return resp.status, body


def test_static_assets_are_served(server):
    status, body = _get(server, "/static/images/favicon.png")

    assert status == 200
    assert body == (web_server.STATIC_DIR / "images" / "favicon.png").read_bytes()


def test_static_traversal_is_rejected(server, tmp_path):
    depth = len((web_server.STATIC_DIR).parts) + 2
    status, body = _get(
        server, "/static/" + "../" * depth + str(tmp_path / "config.yaml").lstrip("/")
    )

    assert status == 404
    assert b"secret" not in body


def test_xml_feed_is_served(server):
    status, body = _get(server, "/feed.xml")

    assert status == 200
    assert body == b"<rss/>"


def test_xml_traversal_is_rejected(server):
    status, body = _get(server, "/../leak.xml")

    assert status == 404
    assert b"<leak/>" not in body
