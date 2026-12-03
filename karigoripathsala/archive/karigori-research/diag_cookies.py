#!/usr/bin/env python3
"""Inspect cookies.txt structure without printing cookie values."""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else "cookies.txt")
text = path.read_text(encoding="utf-8", errors="replace")
print(f"bytes={len(text.encode('utf-8', errors='replace'))} lines={text.count(chr(10)) + 1}")
print(f"starts_with={text[:40]!r}")
rows = []
for line in text.splitlines():
    if not line or line.startswith("#"):
        continue
    parts = line.split("\t")
    if len(parts) >= 7:
        domain, _flag, cpath, secure, expiry, name = parts[:6]
        rows.append((domain, cpath, secure, expiry, name))
    else:
        rows.append(("UNPARSED", "", "", "", f"fields={len(parts)}"))
print(f"cookie_rows={len(rows)}")
print("domains_top:")
for domain, count in Counter(r[0] for r in rows).most_common(15):
    print(f"  {domain}: {count}")
print("karigori_cookies:")
for domain, cpath, secure, expiry, name in rows:
    if "karigori" in domain:
        print(f"  domain={domain} path={cpath} secure={secure} expiry={expiry} name={name}")
print("token_named_anywhere:")
for domain, cpath, secure, expiry, name in rows:
    if name.lower() == "token" or "token" in name.lower():
        print(f"  domain={domain} path={cpath} secure={secure} expiry={expiry} name={name}")
