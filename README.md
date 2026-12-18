# a11y-proof

**v0.2** — Measure a page against WCAG 2.2 AA in a real browser instead of claiming it passes.

Ask an agent whether a page meets AA and it will tell you. It will name ratios it never computed, call
18px bold text "large" when the threshold is 18.66px, and declare a pass on text sitting over a
photograph, where no ratio exists to compute. The claim sounds exactly like a measurement.

`audit.py` opens the page in Chromium, reads the colours the browser **actually painted** and the
geometry it **actually laid out**, and computes the numbers.

## Use it

**As a Claude skill** — this repository is also an installable skill (`SKILL.md`):

```
git clone https://github.com/mvipmvv1988/a11y-proof ~/.claude/skills/a11y-proof
```

The agent then measures instead of asserting, and says which things no tool can check rather than
staying quiet about them. Works in any agent that reads `SKILL.md`.

**The audit:**

```
python audit.py https://example.com
python audit.py page.html --width 390   # a phone viewport
python audit.py https://example.com --dark
python audit.py https://example.com --json
python audit.py --selftest              # a page whose ratios are known
```

Exits non-zero when something fails, so it drops into a build step.

```
pip install playwright && python -m playwright install chromium
```

## Three answers, not two

Every piece of text comes back **pass**, **fail**, or **not measurable**.

`axe-core` has the same third answer, which it calls `incomplete`, and it covers more rules than this
does — reach for it when the project already runs npm. This exists for the other case: one Python file
and Playwright, no node toolchain, a report written to be read by a person rather than parsed, and the
unmeasurable text printed in full instead of filed away.

`getComputedStyle` reports a gradient or a photograph as `backgroundImage`, with `backgroundColor`
still `transparent`. Walk past it looking for a colour and you reach some ancestor's white, then
compute a confident `1:1` against text that is perfectly readable on the gradient in front of it. On a
real page this produced sixteen invented failures before it was fixed.

So the walk up the ancestors stops at the first element that **declares** a background image and says
so. Declared, not painted: a `url()` that 404s also stops it, which costs a "not measurable" where a
measurement was possible. Reporting a failure you cannot see is the same mistake as reporting a pass
you never computed.

## The thresholds, from the standard

All Level AA, WCAG 2.2:

| What | Threshold | Where |
|---|---|---|
| Text contrast | 4.5:1 | [1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) |
| Large text contrast | 3:1 | 1.4.3 |
| Large text means | 18pt (24px) regular, **or 14pt bold = 18.66px** | 1.4.3 |
| Target size | 24×24 CSS px | [2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) |

Three details routinely got wrong:

- **Ratios are not rounded.** 4.499:1 fails 4.5:1. The standard says so in as many words.
- **The linearisation cut is 0.04045**, not the 0.03928 most copied snippets still carry.
- **14pt bold is 18.66px**, not 18px and not 19px (`pt × 1.333`). A heading set at 18px bold is normal
  text and needs 4.5:1.

## What it measures, and what it refuses to guess

Measured: text contrast against the resolved background including alpha compositing; target size
against 24×24, with 2.5.8's inline exception honoured, so a link inside a sentence is not flagged;
whether a control has a name **at all**, from `aria-label`, `aria-labelledby`, `label[for]`, a wrapping
`<label>`, `title`, button value or child `img[alt]`; heading levels that skip; `lang`, `<title>`, `h1`
count, landmarks.

The name check is presence, not resolution: it does not compute the string a screen reader would
announce, and it counts an empty `<label>` as a name. `axe-core` implements the full ACCNAME algorithm
if you need it.

Not checked here, because the judgement is semantic: whether alt text describes the right thing,
whether focus order follows visual order, whether an error message tells the user what to do, whether
colour alone carries meaning, whether animation respects `prefers-reduced-motion` in a way that
matters. An audit silent on these is not a passing audit.

## Run both schemes and both widths

A palette that passes in light mode routinely fails in dark, because the pair that was tuned is not
the pair that renders. `--width 390` matters for 2.5.8 more than for contrast: buttons comfortable at
desktop width often collapse under 24px once a flex row wraps.

## Files

| File | What |
|---|---|
| `audit.py` | runs the browser, prints the report, exits non-zero on failures |
| `probe.js` | the measurement, running inside the page |
| `SKILL.md` | the skill itself, with the thresholds and the reasoning |
| `pack.py` | builds the single-file zip for a marketplace; not part of a run |

## Limits

This measures a rendered state: one viewport, one colour scheme, one moment. It does not open menus,
focus fields, submit forms or scroll, so a dialog that only exists after a click is not in the report.
It is AA only; AAA raises text contrast to 7:1.

A clean run means the measurable things measure clean. It is not a conformance claim and should never
be reported as one.

## Licence

MIT (see `LICENSE`). Contributions welcome.
