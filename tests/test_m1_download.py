#!/usr/bin/env python3
"""M1 downloader tests: confirm required, hash check, host pin, offline --check / --list."""
from __future__ import annotations

import hashlib
import http.server
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "models" / "download_models.py"
SHIP_CATALOG = ROOT / "tools" / "models" / "catalog.json"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(args, **kw):
    return subprocess.run(
        [sys.executable, str(SCRIPT)] + args,
        capture_output=True,
        text=True,
        **kw,
    )


def test_list_shipping_catalog_is_offline_and_pinned():
    r = run(["--list"])
    assert r.returncode == 0, r.stderr
    catalog = json.loads(SHIP_CATALOG.read_text())
    model = catalog["models"][0]
    assert model["id"] == "kim-vocal-2"
    assert model["revision"] == "ac9b0614ab3cd7f77219e18ba494dfd93956c348"
    assert model["sha256"] == "87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e"
    assert model["size"] == 913106900
    assert "huggingface.co/KimberleyJSN/melbandroformer/resolve/ac9b0614ab3cd7f77219e18ba494dfd93956c348/MelBandRoformer.ckpt" in model["url"]
    assert model["license"] == "MIT"
    assert "kim-vocal-2" in r.stdout
    assert model["sha256"] in r.stdout


def test_download_without_confirm_is_refused():
    with tempfile.TemporaryDirectory() as tmp:
        r = run(["--dest", tmp])
        assert r.returncode != 0
        assert "not confirmed" in (r.stderr + r.stdout).lower()
        assert list(Path(tmp).iterdir()) == []


def start_server(root: Path):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(root), **k)

        def log_message(self, format, *args):
            return

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def write_catalog(tmp: Path, url: str, digest: str, size: int, filename="toy.bin", host="127.0.0.1"):
    catalog = {
        "allowed_initial_hosts": [host],
        "allowed_redirect_host_suffixes": [],
        "models": [
            {
                "id": "toy",
                "name": "Toy weights",
                "author": "Test",
                "license": "MIT",
                "credit": "Test",
                "filename": filename,
                "url": url,
                "sha256": digest,
                "size": size,
            }
        ],
    }
    path = tmp / "catalog.json"
    path.write_text(json.dumps(catalog), encoding="utf-8")
    return path


def test_confirm_and_hash_download_then_offline_check():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        web = tmp / "www"
        dest = tmp / "dest"
        web.mkdir()
        payload = b"song-shape-m1-toy-weights\n"
        (web / "toy.bin").write_bytes(payload)
        server, port = start_server(web)
        try:
            url = "http://127.0.0.1:%d/toy.bin" % port
            catalog = write_catalog(tmp, url, sha256(payload), len(payload))
            r = run(["--catalog", str(catalog), "--dest", str(dest), "--confirm"])
            assert r.returncode == 0, r.stdout + r.stderr
            assert "OK" in r.stdout
            got = dest / "toy.bin"
            assert got.read_bytes() == payload
            # already present: second confirm run does not re-fetch needed
            r2 = run(["--catalog", str(catalog), "--dest", str(dest), "--confirm"])
            assert r2.returncode == 0
            assert "Already present" in r2.stdout
        finally:
            server.shutdown()
        # offline check after the server is gone
        r3 = run(["--catalog", str(catalog), "--dest", str(dest), "--check"])
        assert r3.returncode == 0, r3.stdout + r3.stderr
        assert "ok" in r3.stdout


def test_hash_mismatch_discards_file():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        web = tmp / "www"
        dest = tmp / "dest"
        web.mkdir()
        payload = b"not-the-weights"
        (web / "toy.bin").write_bytes(payload)
        server, port = start_server(web)
        try:
            url = "http://127.0.0.1:%d/toy.bin" % port
            catalog = write_catalog(tmp, url, "ab" * 32, 16)
            r = run(["--catalog", str(catalog), "--dest", str(dest), "--confirm"])
            assert r.returncode != 0
            assert "HASH MISMATCH" in (r.stdout + r.stderr)
            assert not (dest / "toy.bin").exists()
            assert not list(dest.glob("*.part"))
        finally:
            server.shutdown()


def test_refuses_disallowed_host():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        catalog = write_catalog(
            tmp,
            "https://example.com/evil.ckpt",
            "ab" * 32,
            1,
            filename="evil.ckpt",
            host="127.0.0.1",
        )
        r = run(["--catalog", str(catalog), "--dest", str(tmp / "dest"), "--confirm"])
        assert r.returncode != 0
        assert "not an allowed initial host" in (r.stdout + r.stderr)


def test_check_missing():
    with tempfile.TemporaryDirectory() as tmp:
        r = run(["--dest", tmp, "--check", "--model", "kim-vocal-2"])
        assert r.returncode != 0
        assert "MISSING" in r.stdout


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok  %s" % name)
            except Exception as e:
                failed += 1
                print("FAIL %s: %s" % (name, e))
    if failed:
        sys.exit(1)
    print("All M1 downloader tests passed")
