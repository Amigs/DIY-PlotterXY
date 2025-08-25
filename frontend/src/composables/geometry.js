/* ===========================
 * geometry.js (frontend)
 * Utilidades puras y reusables
 * =========================== */

/* --- Distancias y cajas básicas --- */
export function dist(a, b) {
  const dx = a.x - b.x, dy = a.y - b.y;
  return Math.hypot(dx, dy);
}

export function boxFrom(a, b) {
  const x = Math.min(a.x, b.x), y = Math.min(a.y, b.y);
  const w = Math.abs(a.x - b.x), h = Math.abs(a.y - b.y);
  return { x, y, w, h };
}

export function triangleFromBox(bb) {
  return {
    ax: bb.x + bb.w / 2, ay: bb.y + bb.h,
    bx: bb.x,             by: bb.y,
    cx: bb.x + bb.w,      cy: bb.y
  };
}

/* --- Offset de líneas/polilíneas (preview) --- */
export function offsetLine(a, b, d) {
  const vx = b.x - a.x, vy = b.y - a.y;
  const L  = Math.hypot(vx, vy) || 1;
  const nx = -vy / L, ny = vx / L; // normal
  return [
    [{ x: a.x + nx*d, y: a.y + ny*d }, { x: b.x + nx*d, y: b.y + ny*d }],
    [{ x: a.x - nx*d, y: a.y - ny*d }, { x: b.x - nx*d, y: b.y - ny*d }],
  ];
}

export function offsetPolyline(pts, d) {
  if (pts.length < 2) return [pts, pts];
  const dirs = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const a = pts[i], b = pts[i + 1];
    const vx = b.x - a.x, vy = b.y - a.y;
    const L  = Math.hypot(vx, vy) || 1;
    dirs.push({ nx: -vy / L, ny: vx / L });
  }
  const off = (sign) => pts.map((p, i) => {
    let nx = 0, ny = 0;
    if (i > 0) { nx += dirs[i - 1].nx; ny += dirs[i - 1].ny; }
    if (i < dirs.length) { nx += dirs[i].nx; ny += dirs[i].ny; }
    const L = Math.hypot(nx, ny) || 1;
    nx /= L; ny /= L;
    return { x: p.x + sign * d * nx, y: p.y + sign * d * ny };
  });
  return [off(+1), off(-1)];
}

/* --- Primitivas de hit-test / selección --- */
export function pointInTriangle(p, A, B, C) {
  const v0 = { x: C.x - A.x, y: C.y - A.y };
  const v1 = { x: B.x - A.x, y: B.y - A.y };
  const v2 = { x: p.x - A.x, y: p.y - A.y };
  const dot00 = v0.x * v0.x + v0.y * v0.y;
  const dot01 = v0.x * v1.x + v0.y * v1.y;
  const dot02 = v0.x * v2.x + v0.y * v2.y;
  const dot11 = v1.x * v1.x + v1.y * v1.y;
  const dot12 = v1.x * v2.x + v1.y * v2.y;
  const invDen = 1 / (dot00 * dot11 - dot01 * dot01 || 1);
  const u = (dot11 * dot02 - dot01 * dot12) * invDen;
  const v = (dot00 * dot12 - dot01 * dot02) * invDen;
  return (u >= 0) && (v >= 0) && (u + v <= 1);
}

export function distToSegment(p, a, b) {
  const vx = b.x - a.x, vy = b.y - a.y;
  const wx = p.x - a.x, wy = p.y - a.y;
  const c1 = vx * wx + vy * wy;
  if (c1 <= 0) return Math.hypot(p.x - a.x, p.y - a.y);
  const c2 = vx * vx + vy * vy;
  if (c2 <= c1) return Math.hypot(p.x - b.x, p.y - b.y);
  const t = c1 / c2;
  const proj = { x: a.x + t * vx, y: a.y + t * vy };
  return Math.hypot(p.x - proj.x, p.y - proj.y);
}

/* --- Helpers de dibujo --- */
export function orientedTriangleFromDrag(a, b) {
  const bb = boxFrom(a, b);
  const apexDown = b.y >= a.y;
  return apexDown
    ? { ax: bb.x + bb.w / 2, ay: bb.y + bb.h, bx: bb.x, by: bb.y, cx: bb.x + bb.w, cy: bb.y }
    : { ax: bb.x + bb.w / 2, ay: bb.y,       bx: bb.x, by: bb.y + bb.h, cx: bb.x + bb.w, cy: bb.y + bb.h };
}

/* --- Bounds, transformaciones y utilidades varias --- */
export function boundsOfPoints(pts) {
  if (!pts?.length) return { x: 0, y: 0, w: 0, h: 0 };
  const xs = pts.map(p => p.x), ys = pts.map(p => p.y);
  const minx = Math.min(...xs), maxx = Math.max(...xs);
  const miny = Math.min(...ys), maxy = Math.max(...ys);
  return { x: minx, y: miny, w: maxx - minx, h: maxy - miny };
}

export function translatePolyline(pts, dx, dy) {
  return pts.map(p => ({ x: p.x + dx, y: p.y + dy }));
}

export function scalePolyline(pts, sx, sy, ox = 0, oy = 0) {
  return pts.map(p => ({ x: ox + (p.x - ox) * sx, y: oy + (p.y - oy) * sy }));
}

/* --- Simplificación (Ramer–Douglas–Peucker) --- */
export function simplifyPolyline(pts, eps = 0.05) {
  if (pts.length <= 2) return pts.slice();
  const keep = new Array(pts.length).fill(false);
  keep[0] = keep[pts.length - 1] = true;

  function perpDist(p, a, b) {
    const area2 = Math.abs((b.x - a.x)*(a.y - p.y) - (a.x - p.x)*(b.y - a.y));
    const L = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    return area2 / L;
  }

  function rdp(i, j) {
    let idx = -1, maxd = -1;
    for (let k = i + 1; k < j; k++) {
      const d = perpDist(pts[k], pts[i], pts[j]);
      if (d > maxd) { maxd = d; idx = k; }
    }
    if (maxd > eps) {
      keep[idx] = true;
      rdp(i, idx); rdp(idx, j);
    }
  }

  rdp(0, pts.length - 1);
  return pts.filter((_, i) => keep[i]);
}

/* --- Re-muestreo a paso fijo --- */
export function resamplePolyline(pts, step = 0.2) {
  if (pts.length < 2) return pts.slice();
  const out = [pts[0]];
  let acc = 0;
  for (let i = 1; i < pts.length; i++) {
    const a = out[out.length - 1], b = pts[i];
    let seg = dist(a, b);
    while (acc + seg >= step) {
      const t = (step - acc) / seg;
      out.push({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
      seg -= (step - acc);
      acc = 0;
    }
    acc += seg;
  }
  if (dist(out[out.length - 1], pts[pts.length - 1]) > 1e-6) out.push(pts[pts.length - 1]);
  return out;
}

/* --- Conversión a coords de máquina (para Mimic y G-code preview) --- */
export function toMachine(pt /* {x,y} en coords de stage (mm) */, activeRect /* {x,y,w,h} */, flipY = false) {
  let x = pt.x - activeRect.x;
  let y = pt.y - activeRect.y;
  if (flipY) y = activeRect.h - y;
  return { x: +x.toFixed(3), y: +y.toFixed(3) };
}

/* --- Fitting de imagen en rectángulo (para IA overlay) --- */
export function fitSizeInto(iw, ih, W, H) {
  const s = Math.min(W / iw, H / ih);
  return { w: iw * s, h: ih * s, scale: s };
}

/* --- Hit-test genérico por shape (en píxeles) --- */
export function hitTestShapePx(sh, pointPx, s /* px por mm */, canvasPxFromMm) {
  if (sh.type === 'textbox' || sh.type === 'rect') {
    const { x, y, w, h } = sh.data;
    const tl = canvasPxFromMm(x, y + h);
    return (pointPx.x >= tl.x && pointPx.x <= tl.x + w * s && pointPx.y >= tl.y && pointPx.y <= tl.y + h * s);
  } else if (sh.type === 'circle') {
    const { cx, cy, r } = sh.data;
    const c = canvasPxFromMm(cx, cy);
    return Math.hypot(pointPx.x - c.x, pointPx.y - c.y) <= r * s;
  } else if (sh.type === 'triangle') {
    const t = sh.data;
    const A = canvasPxFromMm(t.ax, t.ay);
    const B = canvasPxFromMm(t.bx, t.by);
    const C = canvasPxFromMm(t.cx, t.cy);
    return pointInTriangle(pointPx, A, B, C);
  } else if (sh.type === 'line' || sh.type === 'path') {
    const tol = 6;
    const pts = sh.data;
    for (let j = 0; j < pts.length - 1; j++) {
      const a = canvasPxFromMm(pts[j].x, pts[j].y);
      const b = canvasPxFromMm(pts[j + 1].x, pts[j + 1].y);
      if (distToSegment(pointPx, a, b) <= tol) return true;
    }
  }
  return false;
}
