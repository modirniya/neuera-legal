#!/usr/bin/env python3
"""Change the date of a version that is prepared but not yet published.

    python3 tools/redate.py 2026-12-30 2026-12-31 odometer/privacy data

Moves each document named (a folder with index.html, archive.html and versions/) from the old date
to the new one, everywhere the date appears: the current page, the version history, the dated copy
(renamed), its entry in _data/policies.json, the /legal/ hub and sitemap.xml. Other documents that
happen to carry the same date are left alone. Never use it on a version that is already live.
"""

import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def long_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d:%B} {d.day}, {d.year}"


def main(old, new, docs):
    def swap(text):
        return text.replace(old, new).replace(long_date(old), long_date(new))

    def swap_after(text, anchor, stop):
        """Swap dates only between `anchor` and the next `stop`."""
        i = text.index(anchor)
        j = text.index(stop, i)
        return text[:i] + swap(text[i:j]) + text[j:]

    for doc in docs:
        live = subprocess.run(["git", "cat-file", "-e", f"origin/main:{doc}/versions/{old}.html"],
                              cwd=ROOT, capture_output=True)
        if live.returncode == 0:
            sys.exit(f"{doc} {old} is already on main, so it is published. Nothing changed.")
        if not (ROOT / doc / "versions" / f"{old}.html").exists():
            sys.exit(f"{doc} has no version {old}. Nothing changed.")
        if (ROOT / doc / "versions" / f"{new}.html").exists():
            sys.exit(f"{doc} already has a version {new}. Nothing changed.")

    hub, sitemap, data = (ROOT / p for p in ("legal/index.html", "sitemap.xml", "_data/policies.json"))
    policies = data.read_text()
    for doc in docs:
        folder = ROOT / doc
        copy = folder / "versions" / f"{old}.html"
        for page in (folder / "index.html", folder / "archive.html", copy):
            page.write_text(swap(page.read_text()))
        copy.rename(copy.with_name(f"{new}.html"))

        hub.write_text(swap_after(hub.read_text(), f'<a href="/{doc}/" class="doc-row__title">', "</div>"))

        text = sitemap.read_text()
        for page in ("", "archive.html", f"versions/{old}.html"):
            text = swap_after(text, f"<loc>https://legal.neuera.app/{doc}/{page}</loc>", "</url>")
        sitemap.write_text(text.replace(f"/{doc}/versions/{old}.html", f"/{doc}/versions/{new}.html"))

        # The data file nests documents as product > document; the Charter sits under "neuera".
        product, kind = ("neuera", "data_charter") if doc == "data" else doc.split("/")
        start = policies.index(f'"{kind}": {{', policies.index(f'\n  "{product}": {{'))
        end = re.compile(r"\n {8}\}").search(policies, start).end()
        policies = policies[:start] + swap(policies[start:end]) + policies[end:]
    json.loads(policies)
    data.write_text(policies)
    print(f"{', '.join(docs)}: {old} -> {new}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
