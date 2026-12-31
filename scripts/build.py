#!/usr/bin/env python3
"""Build dist/parapet-recommended.txt and dist/catalog.json.

  scripts/build.py          build both files
  scripts/build.py --check  validate catalog/ and recommended/ without network access
"""

import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
REC = ROOT / "recommended"
DIST = ROOT / "dist"
TLDS_URL = "https://data.iana.org/TLD/tlds-alpha-by-domain.txt"
UA = "parapet-blocklists/1 (+https://parapetdns.com)"

LABEL = re.compile(r"^(?!-)[a-z0-9_-]{1,63}(?<!-)$")
RESERVED = {"localhost", "local", "localdomain", "lan", "home", "internal", "invalid", "test", "example", "arpa", "onion"}
SKIP_HOSTS = {"localhost", "localhost.localdomain", "local", "broadcasthost", "ip6-localhost", "ip6-loopback", "0.0.0.0"}
CATALOG_KEYS = {"id", "name", "description", "website", "category", "kind", "source"}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def valid(d):
    if len(d) > 253 or "." not in d:
        return False
    labels = d.split(".")
    if labels[-1] in RESERVED or labels[-1].isdigit():
        return False
    return all(LABEL.match(l) for l in labels)


def parse(text):
    """Yield domains from hosts-format or plain domain lists."""
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip().lower()
        if not line:
            continue
        parts = line.split()
        if len(parts) > 1 and (parts[0] in ("0.0.0.0", "127.0.0.1", "::", "::1")):
            names = parts[1:]
        elif len(parts) == 1:
            names = parts
        else:
            continue
        for n in names:
            n = n.rstrip(".")
            if n.startswith("*."):
                n = n[2:]
            if n not in SKIP_HOSTS and valid(n):
                yield n


def read_rules(path):
    out = []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        out.append((i, line))
    return out


def check():
    errors = []
    for f in sorted(CATALOG.glob("*.json")):
        d = json.loads(f.read_text())
        if set(d) != CATALOG_KEYS:
            errors.append(f"{f.name}: keys must be {sorted(CATALOG_KEYS)}")
        if d.get("id") != f.stem:
            errors.append(f"{f.name}: id must match file name")
        if d.get("kind") not in ("block", "allow"):
            errors.append(f"{f.name}: kind must be block or allow")
        if not str(d.get("source", {}).get("url", "")).startswith("https://"):
            errors.append(f"{f.name}: source.url must be https")
    seen = {}
    for name in ("additions.txt", "exclusions.txt"):
        rules = read_rules(REC / name)
        bare = [r.removeprefix("*.") for _, r in rules]
        if name == "additions.txt" and any(r.startswith("*.") for _, r in rules):
            errors.append(f"{name}: additions already cover subdomains, drop the *.")
        for (i, r), b in zip(rules, bare):
            if b != b.lower() or not valid(b):
                errors.append(f"{name}:{i}: invalid domain {r}")
            if b in seen and seen[b] == name:
                errors.append(f"{name}:{i}: duplicate {r}")
            elif b in seen:
                errors.append(f"{name}:{i}: {b} is in both additions and exclusions")
            seen[b] = name
        if bare != sorted(bare):
            errors.append(f"{name}: keep entries sorted (LC_ALL=C sort)")
    for e in errors:
        print(e, file=sys.stderr)
    return not errors


def excluded(d, exact, wild):
    if d in exact:
        return True
    parts = d.split(".")
    return any(".".join(parts[i:]) in wild for i in range(len(parts) - 1))


def recommended_domains():
    tlds = {l.strip().lower() for l in fetch(TLDS_URL).splitlines() if l and not l.startswith("#")}
    if len(tlds) < 1000:
        sys.exit("IANA TLD list looks wrong")
    exact, wild = set(), set()
    for _, r in read_rules(REC / "exclusions.txt"):
        (wild if r.startswith("*.") else exact).add(r.removeprefix("*."))

    sources = json.loads((REC / "sources.json").read_text())["sources"]
    domains = set()
    for s in sources:
        got = set(parse(fetch(s["url"])))
        if len(got) < 1000:
            sys.exit(f"source {s['url']} returned only {len(got)} domains")
        domains |= got
    domains = {d for d in domains if d.rsplit(".", 1)[-1] in tlds and not excluded(d, exact, wild)}
    domains |= {r for _, r in read_rules(REC / "additions.txt")}
    return sources, sorted(domains)


def write_recommended(sources, out):
    header = [
        "# Parapet Recommended",
        "# https://github.com/parapetdns/blocklists",
        f"# Entries: {len(out)}",
        "# Sources: " + ", ".join(f"{s['name']} ({s['license']})" for s in sources) + ", Parapet additions",
        "# License: GPL-3.0 (derived from the sources above)",
        "# Each domain also blocks its subdomains.",
    ]
    DIST.mkdir(exist_ok=True)
    rec_path = DIST / "parapet-recommended.txt"
    old = rec_path.read_text() if rec_path.exists() else ""
    body = "\n".join(header + out) + "\n"
    changed = old.split("\n", 3)[3:] != body.split("\n", 3)[3:]
    if changed:
        rec_path.write_text(body)
    return changed


def write_catalog(count, changed):
    prev = {}
    cat_path = DIST / "catalog.json"
    if cat_path.exists():
        prev = {l["id"]: l for l in json.loads(cat_path.read_text())["lists"]}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lists = []
    for f in sorted(CATALOG.glob("*.json")):
        d = json.loads(f.read_text())
        p = prev.get(d["id"], {})
        downloaded = False  # true only if the source gave at least one name in this build
        if d["id"] == "parapet-recommended":
            entries = count
            downloaded = True  # the build has already stopped if one of its sources failed
        else:
            try:
                entries = sum(1 for _ in parse(fetch(d["source"]["url"])))
                downloaded = entries > 0
            except Exception as e:  # keep the last known count if a source is down
                print(f"warn: {d['id']}: {e}", file=sys.stderr)
                entries = p.get("entries")
        same = p.get("entries") == entries and not (d["id"] == "parapet-recommended" and changed)
        updated = p.get("updatedOn") if same else now
        row = {**d, "entries": entries, "updatedOn": updated or now}
        checked = now if downloaded else p.get("checkedOn")
        if checked:
            row["checkedOn"] = checked
        lists.append(row)
    cat_path.write_text(json.dumps({"lists": lists}, indent=2) + "\n")


def build():
    sources, out = recommended_domains()
    changed = write_recommended(sources, out)
    write_catalog(len(out), changed)
    print(f"parapet-recommended: {len(out)} domains ({'changed' if changed else 'unchanged'})")


if __name__ == "__main__":
    if not check():
        sys.exit(1)
    if "--check" not in sys.argv:
        build()
