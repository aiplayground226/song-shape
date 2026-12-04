#!/usr/bin/env python3
"""Fetch pinned Song Shape model weights from their original hosts, after confirm.

Nothing is downloaded unless the user passes --confirm (or types YES at the
prompt). Each file is SHA-256 checked against the catalog; a mismatch deletes
the partial file and fails. No telemetry, no tokens, no extra hosts beyond the
catalog allow-list. The CPU app does not need these files.

Usage:
  python3 tools/models/download_models.py --dest DIR --confirm
  python3 tools/models/download_models.py --dest DIR --check
  python3 tools/models/download_models.py --list
"""
from __future__ import annotations

import argparse
import hashlib
import json
import ssl
import sys
import urllib.error
import urllib.parse as urlparse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_CATALOG = HERE / "catalog.json"
DEFAULT_DEST = HERE / "downloaded"
USER_AGENT = "SongShape-model-downloader/1.0"
CHUNK = 1 << 20  # 1 MiB


def load_catalog(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        raise SystemExit("Catalog is missing a models list: %s" % path)
    return data


def allowed_initial(host: str, catalog: dict) -> bool:
    host = (host or "").lower()
    return host in {h.lower() for h in catalog.get("allowed_initial_hosts") or []}


def allowed_redirect(host: str, catalog: dict) -> bool:
    host = (host or "").lower()
    if allowed_initial(host, catalog):
        return True
    suffixes = catalog.get("allowed_redirect_host_suffixes") or []
    return any(host.endswith(s.lower()) for s in suffixes if s)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            block = f.read(CHUNK)
            if not block:
                break
            h.update(block)
    return h.hexdigest()




def hostname(url: str) -> str:
    return (urlparse.urlparse(url).hostname or "").lower()


class HostLimitedRedirect(urllib.request.HTTPRedirectHandler):
    """Follow redirects only onto catalog-allowed hosts."""

    def __init__(self, catalog: dict):
        super().__init__()
        self._catalog = catalog

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = hostname(newurl)
        if not allowed_redirect(host, self._catalog):
            raise PermissionError(
                "Refusing redirect to host %s (not in the catalog allow-list)" % host
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def opener_for(catalog: dict) -> urllib.request.OpenerDirector:
    # Default SSL context. No extra headers that identify a user. No proxy tricks.
    https = urllib.request.HTTPSHandler(context=ssl.create_default_context())
    return urllib.request.build_opener(https, HostLimitedRedirect(catalog))


def format_bytes(n: int) -> str:
    if n < 1024:
        return "%d B" % n
    if n < 1024 ** 2:
        return "%.1f KB" % (n / 1024)
    if n < 1024 ** 3:
        return "%.1f MB" % (n / (1024 ** 2))
    return "%.2f GB" % (n / (1024 ** 3))


def list_models(catalog: dict) -> None:
    for m in catalog["models"]:
        print(
            "%s  %s  %s  %s  sha256=%s  %s"
            % (
                m.get("id"),
                m.get("name"),
                m.get("license"),
                format_bytes(int(m.get("size") or 0)),
                m.get("sha256"),
                m.get("url"),
            )
        )


def check_one(model: dict, dest: Path) -> str:
    path = dest / model["filename"]
    if not path.is_file():
        return "MISSING"
    got = sha256_file(path)
    want = model["sha256"].lower()
    if got != want:
        return "HASH MISMATCH (got %s)" % got
    size = path.stat().st_size
    expect = int(model.get("size") or 0)
    if expect and size != expect:
        return "SIZE MISMATCH (got %d, want %d)" % (size, expect)
    return "ok"


def download_one(model: dict, dest: Path, catalog: dict) -> None:
    url = model["url"]
    parsed = urlparse.urlparse(url)
    host = hostname(url)
    if not allowed_initial(host, catalog):
        raise SystemExit("Catalog URL host %s is not an allowed initial host" % host)
    loopback = host in ("127.0.0.1", "localhost", "::1")
    if parsed.scheme == "https":
        pass
    elif parsed.scheme == "http" and loopback:
        pass  # test catalogs only; the shipping catalog is https://huggingface.co
    else:
        raise SystemExit("Catalog URL must be https (http is allowed only on loopback for tests): %s" % url)

    dest.mkdir(parents=True, exist_ok=True)
    path = dest / model["filename"]
    part = path.with_suffix(path.suffix + ".part")
    status = check_one(model, dest)
    if status == "ok":
        print("Already present and hash-checked: %s" % path)
        return

    print("Downloading %s" % model["name"])
    print("  from %s" % url)
    print("  license: %s  credit: %s" % (model.get("license"), model.get("credit")))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    opener = opener_for(catalog)
    try:
        with opener.open(req, timeout=120) as resp, part.open("wb") as out:
            final_host = hostname(resp.geturl())
            if not allowed_redirect(final_host, catalog):
                raise SystemExit("Final host %s is not allowed" % final_host)
            read = 0
            while True:
                block = resp.read(CHUNK)
                if not block:
                    break
                out.write(block)
                read += len(block)
                if read and read % (32 * CHUNK) == 0:
                    print("  ... %s" % format_bytes(read), flush=True)
    except urllib.error.URLError as e:
        if part.exists():
            part.unlink()
        raise SystemExit("Download failed: %s" % e) from e

    got = sha256_file(part)
    want = model["sha256"].lower()
    if got != want:
        part.unlink(missing_ok=True)
        raise SystemExit(
            "HASH MISMATCH for %s: got %s, want %s. File discarded."
            % (model["filename"], got, want)
        )
    expect = int(model.get("size") or 0)
    size = part.stat().st_size
    if expect and size != expect:
        part.unlink(missing_ok=True)
        raise SystemExit(
            "SIZE MISMATCH for %s: got %d, want %d. File discarded."
            % (model["filename"], size, expect)
        )
    part.replace(path)
    print("OK  %s  sha256=%s  %s" % (path, got, format_bytes(size)))


def confirm_or_exit(args) -> None:
    if args.confirm:
        return
    if sys.stdin.isatty():
        print("This will download pinned model files from their original hosts.")
        print("Kim Vocal 2 is MIT-licensed (credit: Kimberley Jensen).")
        print("Type YES to accept the license and download, or anything else to cancel.")
        try:
            answer = input("> ").strip()
        except EOFError:
            answer = ""
        if answer == "YES":
            return
    raise SystemExit(
        "Download not confirmed. Re-run with --confirm after you accept the model license, "
        "or type YES at the prompt. The CPU app works without this download."
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    ap.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="Path to catalog.json")
    ap.add_argument("--dest", default=None, help="Directory for downloaded weights")
    ap.add_argument("--model", action="append", help="Model id to fetch (repeatable). Default: all.")
    ap.add_argument("--list", action="store_true", help="Print the catalog and exit (offline)")
    ap.add_argument("--check", action="store_true", help="Hash-check files already in --dest (offline)")
    ap.add_argument(
        "--confirm",
        action="store_true",
        help="Required to download: you accept the model license and the fetch from the original host.",
    )
    args = ap.parse_args(argv)

    catalog = load_catalog(Path(args.catalog))
    models = catalog["models"]
    if args.model:
        wanted = set(args.model)
        models = [m for m in models if m.get("id") in wanted]
        missing = wanted - {m.get("id") for m in models}
        if missing:
            raise SystemExit("Unknown model id(s): %s" % ", ".join(sorted(missing)))

    if args.list:
        list_models({"models": models})
        return 0

    dest = Path(args.dest) if args.dest else DEFAULT_DEST

    if args.check:
        failed = 0
        for m in models:
            status = check_one(m, dest)
            print("%s  %s  %s" % (m["id"], dest / m["filename"], status))
            if status != "ok":
                failed += 1
        return 1 if failed else 0

    confirm_or_exit(args)
    for m in models:
        download_one(m, dest, catalog)
    return 0


if __name__ == "__main__":
    sys.exit(main())
