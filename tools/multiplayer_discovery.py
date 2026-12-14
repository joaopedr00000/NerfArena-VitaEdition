#!/usr/bin/env python3
"""PC-side server discovery diagnostic, NOT a UE1 game client.
Server data courtesy of 333networks. No repeated automatic queries.
"""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import time
import urllib.request

API = "https://master.333networks.com/json/nerfarena?r=100"
INTERVAL = 480
MAX_BYTES = 512 * 1024
SOURCE = "333networks"
CACHE = Path(__file__).resolve().parents[1] / "work" / "serverlist.json"

def parse(data):
    if not isinstance(data, list) or len(data) != 2 or not isinstance(data[0], list) or not isinstance(data[1], dict):
        raise ValueError("Unexpected serverlist schema")
    entries = {}
    for row in data[0][:100]:
        try:
            if row.get("gamename") != "nerfarena":
                continue
            ip = ipaddress.ip_address(row["ip"])
            if isinstance(ip, ipaddress.IPv6Address):
                ip = ip.ipv4_mapped
            if ip is None or not ip.is_global:
                continue
            port = int(row["hostport"])
            if not 1 <= port <= 65535:
                continue
            address = f"{ip}:{port}"
            def clean(value):
                return "".join(c for c in str(value or "") if c.isprintable())[:120]
            entries[address] = {
                "address": address, "name": clean(row.get("hostname")),
                "map": clean(row.get("mapname")), "mode": clean(row.get("gametype")),
                "players": max(0, int(row.get("numplayers") or 0)),
                "maxplayers": max(0, int(row.get("maxplayers") or 0)),
                "updated_utc": int(row.get("dt_updated") or 0),
                "status": "listed_not_join_verified",
            }
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return list(entries.values())

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value), encoding="utf-8")
    os.replace(temp, path)

def fetch(path):
    now = int(time.time())
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(cache, dict):
            cache = {}
    except (OSError, ValueError):
        cache = {}
    if now - int(cache.get("attempt", 0)) < INTERVAL:
        return {**cache, "cached": True}
    # Save attempt before requesting, including failed attempts.
    cache["attempt"] = now
    save(path, cache)
    try:
        req = urllib.request.Request(API, headers={"User-Agent": "NerfArena-Vita-discovery/0.1 (333networks attribution)"})
        with urllib.request.urlopen(req, timeout=10) as res:
            if res.geturl().split("/")[2] != "master.333networks.com":
                raise ValueError("Unexpected redirect")
            raw = res.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Response too large")
        servers = parse(json.loads(raw))
        cache = {"source": SOURCE, "attempt": now, "retrieved": now,
                 "servers": servers, "error": None}
    except (OSError, ValueError) as exc:
        cache["error"] = str(exc)[:200]
        cache["source"] = SOURCE
    save(path, cache)
    return {**cache, "cached": False}

def self_test():
    base = {"gamename":"nerfarena","ip":"::ffff:8.8.8.8","hostport":7777,
            "hostname":"Sample\nName","numplayers":2,"maxplayers":8}
    rows = parse([[base, base, {**base,"ip":"127.0.0.1"},
                   {**base,"hostport":0},{**base,"gamename":"ut"}], {"total":5}])
    assert len(rows) == 1 and rows[0]["address"] == "8.8.8.8:7777"
    assert rows[0]["name"] == "SampleName"
    assert parse([[], {"total":0}]) == []
    try:
        parse({"error": "bad"})
    except ValueError:
        pass
    else:
        raise AssertionError("invalid schema accepted")
    print("Discovery parser self-test passed (synthetic data, no network requests)")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--cache", type=Path, default=CACHE)
    args = ap.parse_args()
    if args.self_test:
        self_test()
    else:
        print(json.dumps(fetch(args.cache), indent=2, ensure_ascii=False))
