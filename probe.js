// Runs inside the page. Everything here is measured from what the browser
// actually painted: computed styles, real geometry, the resolved background
// behind each piece of text. Nothing is inferred from the markup.
() => {
  const out = {contrast: [], names: [], targets: [], headings: [], page: {}};

  // --- colour ------------------------------------------------------------
  // WCAG 2.2 uses 0.04045 as the linearisation cut, not the 0.03928 that most
  // copies of this snippet still carry. The difference never changes a verdict,
  // but the standard says 0.04045, so that is what this uses.
  const lin = c => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
  const lum = ([r, g, b]) =>
    0.2126 * lin(r / 255) + 0.7152 * lin(g / 255) + 0.0722 * lin(b / 255);
  const ratio = (a, b) => {
    const [l1, l2] = [lum(a), lum(b)].sort((x, y) => y - x);
    return (l1 + 0.05) / (l2 + 0.05);
  };
  const parse = s => {
    const m = (s || '').match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(/[,\s/]+/).filter(Boolean).map(Number);
    return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1];
  };
  const over = (fg, bg) => {         // alpha composite, fg over opaque bg
    const a = fg[3];
    return [0, 1, 2].map(i => Math.round(fg[i] * a + bg[i] * (1 - a)));
  };

  // The background behind an element is whatever the first non-transparent
  // ancestor paints. A page that sets its colour on <body> only still has a
  // real background, and a half-transparent card changes the answer.
  // A gradient or a photograph is a background that getComputedStyle reports
  // only as backgroundImage, with backgroundColor still transparent. Walking
  // past it reaches some ancestor's white and reports a confident "1:1" that
  // is simply wrong. So stop there and say the number cannot be measured.
  // Claiming a failure you cannot see is the same mistake as claiming a pass.
  const bgOf = el => {
    let acc = null, n = el;
    while (n) {
      const s = getComputedStyle(n);
      if (s.backgroundImage && s.backgroundImage !== 'none') {
        return {rgb: acc || [255, 255, 255], unknown: s.backgroundImage.slice(0, 40)};
      }
      const c = parse(s.backgroundColor);
      if (c && c[3] > 0) {
        acc = acc ? over(acc.concat(1), c.slice(0, 3)) : c.slice(0, 3);
        if (c[3] === 1) return {rgb: acc};
      }
      n = n.parentElement;
    }
    return {rgb: acc || [255, 255, 255]};   // the canvas, when nothing paints
  };

  const sel = el => {
    if (el.id) return '#' + el.id;
    const cls = (el.className || '').toString().trim().split(/\s+/)[0];
    return el.tagName.toLowerCase() + (cls ? '.' + cls : '');
  };
  const vis = el => {
    const s = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return s.visibility !== 'hidden' && s.display !== 'none' &&
      Number(s.opacity) > 0 && r.width > 0 && r.height > 0;
  };

  // --- 1.4.3 contrast ----------------------------------------------------
  // Only elements holding their own text: a wrapper inherits colour but paints
  // nothing, and counting it reports the same failure a dozen times.
  for (const el of document.querySelectorAll('body *')) {
    const own = [...el.childNodes]
      .filter(n => n.nodeType === 3 && n.textContent.trim())
      .map(n => n.textContent.trim()).join(' ');
    if (!own || !vis(el)) continue;
    const s = getComputedStyle(el);
    const fg = parse(s.color);
    if (!fg) continue;
    const b = bgOf(el);
    const bg = b.rgb;
    const px = parseFloat(s.fontSize);
    const w = parseInt(s.fontWeight) || 400;
    // Large text: 18pt (24px) regular, or 14pt bold, which is 14 * 1.333.
    const large = px >= 24 || (w >= 700 && px >= 18.66);
    const need = large ? 3 : 4.5;
    const got = ratio(fg[3] < 1 ? over(fg, bg) : fg.slice(0, 3), bg);
    out.contrast.push({
      sel: sel(el), text: own.slice(0, 60), px: Math.round(px * 10) / 10,
      weight: w, large, need, got: Math.round(got * 100) / 100,
      fg: s.color, bg: `rgb(${bg.join(', ')})`,
      unknown: b.unknown || null,
      pass: b.unknown ? null : got >= need
    });
  }

  // --- 4.1.2 / 1.1.1 accessible names ------------------------------------
  const named = el => {
    const lbl = el.getAttribute('aria-label');
    if (lbl && lbl.trim()) return true;
    const by = el.getAttribute('aria-labelledby');
    if (by && by.split(/\s+/).some(id => document.getElementById(id))) return true;
    if (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) return true;
    if (el.closest('label')) return true;
    if (el.title && el.title.trim()) return true;
    if (el.tagName === 'INPUT' && ['submit', 'button', 'reset'].includes(el.type))
      return !!(el.value || '').trim();
    if (el.tagName === 'IMG') return el.hasAttribute('alt');
    return !!el.textContent.trim() ||
      [...el.querySelectorAll('img[alt]')].some(i => i.alt.trim());
  };
  for (const el of document.querySelectorAll(
    'a[href], button, input, select, textarea, img, [role="button"], [role="link"]')) {
    if (!vis(el) && el.tagName !== 'INPUT') continue;
    if (el.tagName === 'INPUT' && el.type === 'hidden') continue;
    if (!named(el)) {
      out.names.push({
        sel: sel(el), tag: el.tagName.toLowerCase(),
        why: el.tagName === 'IMG' ? 'no alt attribute at all'
          : 'nothing gives it a name: no text, no aria-label, no label'
      });
    }
  }

  // --- 2.5.8 target size (AA in WCAG 2.2): 24 x 24 CSS px ----------------
  for (const el of document.querySelectorAll(
    'a[href], button, input:not([type="hidden"]), select, [role="button"]')) {
    if (!vis(el)) continue;
    // The inline exception: a link inside a sentence is sized by line-height.
    const p = el.parentElement;
    const inline = p && getComputedStyle(el).display === 'inline' &&
      p.textContent.trim().length > el.textContent.trim().length + 10;
    if (inline) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 24 || r.height < 24) {
      out.targets.push({
        sel: sel(el), w: Math.round(r.width), h: Math.round(r.height),
        text: el.textContent.trim().slice(0, 30)
      });
    }
  }

  // --- 1.3.1 heading order, 3.1.1 page language --------------------------
  let last = 0;
  for (const h of document.querySelectorAll('h1,h2,h3,h4,h5,h6')) {
    const lvl = +h.tagName[1];
    if (last && lvl > last + 1) {
      out.headings.push({sel: sel(h), from: last, to: lvl,
                         text: h.textContent.trim().slice(0, 40)});
    }
    last = lvl;
  }
  out.page = {
    lang: document.documentElement.getAttribute('lang') || null,
    title: (document.title || '').trim() || null,
    h1: document.querySelectorAll('h1').length,
    landmarks: document.querySelectorAll(
      'main, [role="main"], nav, [role="navigation"]').length
  };
  return out;
}
