#!/usr/bin/env python3
"""Measure a page against WCAG 2.2 AA instead of claiming it passes.

  python audit.py https://example.com
  python audit.py page.html --width 390        a phone viewport
  python audit.py https://example.com --dark   with prefers-color-scheme: dark
  python audit.py https://example.com --json   machine readable

Exits non-zero when something fails, so it drops into a build step.
Needs: pip install playwright && python -m playwright install chromium
"""
import json
import os
import pathlib
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = pathlib.Path(__file__).parent
PROBE = (HERE / "probe.js").read_text(encoding="utf-8")

# Level AA, WCAG 2.2. Every threshold here is quoted in SKILL.md with its
# Understanding page, because an agent that recites them from memory gets the
# large-text cut-off wrong more often than it gets it right.
AA = {"normal": 4.5, "large": 3.0, "target_px": 24}


def run(url, width=1280, height=900, dark=False, wait=1200):
    from playwright.sync_api import sync_playwright
    if not url.startswith(("http://", "https://")):
        p = pathlib.Path(url).resolve()
        if not p.exists():
            sys.exit(f"No such page: {url}")
        url = p.as_uri()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": width, "height": height},
                            color_scheme="dark" if dark else "light")
        pg = ctx.new_page()
        pg.goto(url, wait_until="networkidle", timeout=45000)
        pg.wait_for_timeout(wait)          # webfonts and late CSS change colours
        data = pg.evaluate(PROBE)
        b.close()
    data["url"] = url
    data["viewport"] = f"{width}x{height}"
    data["scheme"] = "dark" if dark else "light"
    return data


def failures(d):
    """The number report() would print, without printing anything."""
    p = d["page"]
    page_bad = sum(1 for ok in (p["lang"], p["title"], p["h1"] == 1,
                                p["landmarks"] > 0) if not ok)
    return (sum(1 for c in d["contrast"] if c["pass"] is False)
            + len(d["names"]) + len(d["targets"]) + len(d["headings"])
            + page_bad)


def report(d):
    fails = [c for c in d["contrast"] if c["pass"] is False]
    unknown = [c for c in d["contrast"] if c["unknown"]]
    print(f"\n{d['url']}\n  {d['viewport']}, prefers-color-scheme: {d['scheme']}\n"
          + "=" * 70)

    print(f"\n1.4.3 Contrast (AA)   "
          f"{len(d['contrast']) - len(fails) - len(unknown)} pass, "
          f"{len(fails)} fail, {len(unknown)} not measurable")
    for c in sorted(fails, key=lambda c: c["got"])[:25]:
        kind = "large" if c["large"] else "normal"
        print(f"  FAIL {c['got']}:1  needs {c['need']}:1 ({kind} text, "
              f"{c['px']}px/{c['weight']})\n"
              f"       {c['sel']}   {c['fg']} on {c['bg']}\n"
              f"       \"{c['text']}\"")
    if len(fails) > 25:
        print(f"  ... and {len(fails) - 25} more")
    # Not a pass and not a fail. A person has to look at these, and saying so
    # is the only honest answer: the text sits on a gradient or a photograph,
    # which getComputedStyle reports as an image with no colour behind it.
    for c in unknown[:8]:
        print(f"  ?    sits on {c['unknown']}...\n"
              f"       {c['sel']}   {c['fg']}   \"{c['text']}\"\n"
              f"       no colour to measure against. Look at it.")
    if len(unknown) > 8:
        print(f"  ... and {len(unknown) - 8} more on images or gradients")

    print(f"\n4.1.2 / 1.1.1 Name    {len(d['names'])} without an accessible name")
    for n in d["names"][:15]:
        print(f"  FAIL <{n['tag']}> {n['sel']}: {n['why']}")
    if len(d["names"]) > 15:
        print(f"  ... and {len(d['names']) - 15} more")

    print(f"\n2.5.8 Target size     {len(d['targets'])} under "
          f"{AA['target_px']}x{AA['target_px']} CSS px")
    for t in d["targets"][:15]:
        print(f"  FAIL {t['w']}x{t['h']}  {t['sel']}  \"{t['text']}\"")
    if len(d["targets"]) > 15:
        print(f"  ... and {len(d['targets']) - 15} more")

    print(f"\n1.3.1 Heading order   {len(d['headings'])} skipped levels")
    for h in d["headings"]:
        print(f"  FAIL h{h['from']} -> h{h['to']}  {h['sel']}  \"{h['text']}\"")

    p = d["page"]
    print("\nPage level")
    for ok, line in (
        (p["lang"], f"3.1.1 lang attribute: {p['lang'] or 'MISSING on <html>'}"),
        (p["title"], f"2.4.2 title: {p['title'] or 'MISSING'}"),
        (p["h1"] == 1, f"1.3.1 h1 count: {p['h1']} (one is the usual answer)"),
        (p["landmarks"] > 0, f"1.3.1 landmarks: {p['landmarks']}"),
    ):
        print(("  ok   " if ok else "  FAIL ") + line)

    total = failures(d)
    print("\n" + "=" * 70)
    print(f"  {total} measured failure(s)." if total else "  Nothing failed.")
    print("\n  Measured, not claimed: colours are read from what the browser"
          "\n  painted, sizes from real geometry. What no tool can measure is"
          "\n  whether alt text says the right thing, whether the focus order"
          "\n  makes sense, or whether an error message is understandable."
          "\n  Those still need a person.\n")
    return total


def _selftest():
    """Build a page whose answers are known, then measure it."""
    import tempfile
    html = """<!doctype html><html lang="en"><title>t</title><body>
    <main>
      <h1>One</h1>
      <p style="color:#777;background:#fff">A grey on white, 4.48:1, fails</p>
      <p style="color:#595959;background:#fff">B darker grey, 7:1, passes</p>
      <p style="color:#999;background:#fff;font-size:24px">C 24px grey, 2.85:1, large but still fails</p>
      <p style="color:#888;background:#fff;font-size:30px">D 30px grey, 3.54:1, passes as large</p>
      <img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=">
      <button style="width:16px;height:16px"></button>
      <h3>skipped h2</h3>
    </main></body></html>"""
    f = pathlib.Path(tempfile.gettempdir()) / "_wcag_selftest.html"
    f.write_text(html, encoding="utf-8")
    d = run(str(f))
    # Each paragraph starts with its own letter, so a reworded fixture cannot
    # silently stop matching the way a text slice did.
    by = {c["text"][0]: c for c in d["contrast"] if c["text"][0] in "ABCD"}
    assert not by["A"]["pass"] and 4.4 < by["A"]["got"] < 4.5, by["A"]
    assert by["B"]["pass"] and by["B"]["got"] >= 4.5, by["B"]
    assert by["C"]["large"] and not by["C"]["pass"], by["C"]
    assert by["D"]["large"] and by["D"]["pass"], by["D"]
    assert any(n["tag"] == "img" for n in d["names"]), d["names"]
    assert any(n["tag"] == "button" for n in d["names"]), d["names"]
    assert any(t["w"] < 24 for t in d["targets"]), d["targets"]
    assert d["headings"] and d["headings"][0] == {
        **d["headings"][0], "from": 1, "to": 3}, d["headings"]
    assert d["page"]["lang"] == "en" and d["page"]["h1"] == 1
    f.unlink()
    print("ok")


def main():
    a = sys.argv[1:]
    if a and a[0] == "--selftest":
        return _selftest()
    if not a:
        sys.exit(__doc__)
    url = a[0]
    w = int(a[a.index("--width") + 1]) if "--width" in a else 1280
    d = run(url, width=w, height=900, dark="--dark" in a)
    if "--json" in a:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        sys.exit(1 if failures(d) else 0)
    sys.exit(1 if report(d) else 0)


if __name__ == "__main__":
    main()
