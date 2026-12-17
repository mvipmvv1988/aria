#!/usr/bin/env python3
"""Build dist/wcag-measured.zip for a marketplace.

A packaged script is written to a temp file and run on its own, so audit.py
cannot read a sibling probe.js. This inlines the probe and rewrites the two
places in SKILL.md that name a file the buyer will not have.
"""
import pathlib
import re
import zipfile

HERE = pathlib.Path(__file__).parent
DIST = HERE / "dist"

TABLE = """| File | What |
|---|---|
| audit.py | runs the browser, prints the report, exits non-zero on failures |
| probe.js | the measurement, running inside the page |
| pack.py | builds the single-file zip for a marketplace; not part of a run |"""

NEW_TABLE = """| File | What |
|---|---|
| audit.py | everything: the in-page measurement, the browser run, the report, and a non-zero exit on failures |"""


def build():
    probe = (HERE / "probe.js").read_text(encoding="utf-8")
    src = (HERE / "audit.py").read_text(encoding="utf-8")

    load = re.search(r'PROBE = \(HERE / "probe\.js"\)\.read_text\(encoding="utf-8"\)\n',
                     src)
    assert load, "the PROBE line in audit.py has changed; pack.py has to be updated"
    src = src.replace(load.group(0), 'PROBE = r"""' + probe + '"""\n')
    assert "probe.js" not in src, "a path to probe.js survived the inlining"

    doc = (HERE / "SKILL.md").read_text(encoding="utf-8")
    assert TABLE in doc, "the Files table in SKILL.md has changed; update pack.py"
    doc = doc.replace(TABLE, NEW_TABLE)
    assert "probe.js" not in doc, "SKILL.md still names probe.js somewhere else"

    DIST.mkdir(exist_ok=True)
    out = DIST / "wcag-measured.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("wcag-measured/SKILL.md", doc)
        z.writestr("wcag-measured/audit.py", src)
    print(f"{out}  ({out.stat().st_size // 1024 or 1} KB)")
    for name in ("SKILL.md", "audit.py"):
        body = zipfile.ZipFile(out).read(f"wcag-measured/{name}").decode("utf-8")
        assert "probe.js" not in body, name


if __name__ == "__main__":
    build()
