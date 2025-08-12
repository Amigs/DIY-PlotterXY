# -*- coding: utf-8 -*-
"""
Texto y shapes -> polilíneas (mm) -> G-code
"""
import os
import numpy as np
import math
import matplotlib
matplotlib.use("Agg")  # backend no interactivo (servidor)
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from matplotlib.path import Path as MplPath

BOX_MM_DEFAULT = 35.0
FEED_RAPID_DEFAULT = 3000.0
FEED_DRAW_DEFAULT = 1200.0
ARC_STEPS_DEFAULT = 24

class GcodeError(Exception):
    pass


# ===================== Fonts =====================
FONTS_DIR = os.path.join(os.path.dirname(__file__), "fonts")

def _font_path_from_family(family: str | None) -> str | None:
    if not family:
        return None
    # Busca archivo por nombre base (sin extensión) en backend/fonts
    for fn in os.listdir(FONTS_DIR):
        base, ext = os.path.splitext(fn)
        if base == family and ext.lower() in (".ttf", ".otf", ".woff", ".woff2", ".ttc"):
            return os.path.join(FONTS_DIR, fn)
    return None

def _ensure_font(font_path_or_family: str | None) -> str:
    """Devuelve ruta válida a una fuente; acepta family (sin extensión) o ruta completa."""
    # Si es ruta válida
    if font_path_or_family and os.path.isfile(font_path_or_family):
        return font_path_or_family
    # Si es family, buscarla
    cand = _font_path_from_family(font_path_or_family)
    if cand and os.path.isfile(cand):
        return cand
    # Fallback: buscar Noto/Dancing/Bitcount o DejaVu en el sistema
    for want in ("NotoSansCJK-Regular", "DancingScript", "BitcountPropDouble"):
        cand = _font_path_from_family(want)
        if cand and os.path.isfile(cand):
            return cand
    try:
        from matplotlib import font_manager
        for f in font_manager.findSystemFonts(fontpaths=None, fontext='ttf'):
            base = os.path.basename(f).lower()
            if 'dejavu' in base and 'sans' in base:
                return f
    except Exception:
        pass
    raise GcodeError("No se encontró una fuente válida. Pon .ttf/.otf en backend/fonts o especifica 'font'.")


# ===================== Texto a polilíneas =====================
def text_to_polylines(text: str, font_path: str, glyph_size_mm: float = 1.0, steps: int = ARC_STEPS_DEFAULT):
    """Convierte texto a lista de polilíneas (cada una Nx2) en mm."""
    fp = FontProperties(fname=font_path)
    tp = TextPath((0, 0), text, size=glyph_size_mm, prop=fp)
    path = MplPath(tp.vertices, tp.codes).interpolated(steps=steps)
    verts = path.vertices
    codes = path.codes

    polylines: list[np.ndarray] = []
    cur: list[list[float]] = []
    for v, c in zip(verts, codes):
        if c == MplPath.MOVETO:
            if cur:
                polylines.append(np.array(cur, dtype=float))
                cur = []
            cur.append(v.tolist())
        elif c == MplPath.LINETO:
            cur.append(v.tolist())
        elif c == MplPath.CLOSEPOLY:
            if cur:
                cur.append(cur[0])  # cerrar
                polylines.append(np.array(cur, dtype=float))
                cur = []
    if cur:
        polylines.append(np.array(cur, dtype=float))
    return polylines

def measure_text_mm(text: str, font_path: str, glyph_size_mm: float):
    if not text:
        return 0.0, 0.0
    fp = FontProperties(fname=font_path)
    tp = TextPath((0, 0), text, size=glyph_size_mm, prop=fp)
    verts = tp.vertices
    if verts.size == 0:
        return 0.0, 0.0
    minx, miny = verts.min(axis=0)
    maxx, maxy = verts.max(axis=0)
    return float(maxx - minx), float(maxy - miny)


# ===================== Geometría/transform =====================
def translate_polys(polys: list[np.ndarray], dx: float, dy: float):
    out = []
    for p in polys:
        q = p.copy()
        q[:, 0] += dx
        q[:, 1] += dy
        out.append(q)
    return out

def scale_fit_center_mm(polylines: list[np.ndarray], box_mm: float = BOX_MM_DEFAULT, margin_mm: float = 1.5):
    """Escala y centra polilíneas dentro de un cuadro box_mm con margen (mm)."""
    if not polylines:
        return []
    all_pts = np.vstack(polylines)
    minx, miny = all_pts.min(axis=0)
    maxx, maxy = all_pts.max(axis=0)
    w, h = (maxx - minx), (maxy - miny)
    if w <= 0 or h <= 0:
        return []
    usable = max(0.0, box_mm - 2 * margin_mm)
    s = min(usable / w, usable / h) if (w > 0 and h > 0) else 1.0
    tx = margin_mm + (usable - w * s) / 2.0 - minx * s
    ty = margin_mm + (usable - h * s) / 2.0 - miny * s

    out = []
    for p in polylines:
        q = p * s
        q[:, 0] += tx
        q[:, 1] += ty
        out.append(q)
    return out

def _box_to_work(polys_mm: list[np.ndarray], box_mm: float, work_mm: float) -> list[np.ndarray]:
    """Traslada coordenadas absolutas de la placa (box) al sistema del workspace:
       origen en la esquina inferior-izquierda del workspace."""
    pad = (box_mm - work_mm) / 2.0
    return translate_polys(polys_mm, dx=-pad, dy=-pad)

def maybe_flip_y(polys_mm: list[np.ndarray], height_mm: float, flip_y: bool) -> list[np.ndarray]:
    """Invierte Y respecto a 'height_mm' (no siempre es box_mm: si normalizas, es work_mm)."""
    if not flip_y:
        return polys_mm
    out = []
    for p in polys_mm:
        q = p.copy()
        q[:, 1] = height_mm - q[:, 1]
        out.append(q)
    return out


# ===================== G-code =====================
def polylines_to_gcode(polys_mm: list[np.ndarray], feed_draw: float = FEED_DRAW_DEFAULT,
                        feed_rapid: float = FEED_RAPID_DEFAULT, decimals: int = 2) -> list[str]:
    g: list[str] = []
    g += ["G21", "G90", "G28", "M5"]
    for poly in polys_mm:
        if len(poly) < 2:
            continue
        x0, y0 = poly[0]
        g.append(f"G0 X{round(float(x0),decimals)} Y{round(float(y0),decimals)} F{int(feed_rapid)}")
        g.append("M3")
        first = True
        for x, y in poly[1:]:
            if first:
                g.append(f"G1 X{round(float(x),decimals)} Y{round(float(y),decimals)} F{int(feed_draw)}")
                first = False
            else:
                g.append(f"G1 X{round(float(x),decimals)} Y{round(float(y),decimals)}")
        g.append("M5")
    g += ["G0 X0 Y0"]
    return g


# ===================== Texto (bloque) para textbox =====================
def textblock_to_polylines_mm(text: str, font_family_or_path: str, font_size_mm: float,
                              x: float, y: float, w: float, h: float,
                              align: str = "left", line_spacing: float = 1.2, steps: int = ARC_STEPS_DEFAULT):
    """Render multi-línea simple dentro de [x,y,w,h] (y = bottom-left)."""
    if not text:
        return []
    font = _ensure_font(font_family_or_path)
    # Wrap por palabras según ancho (medido en mm con el size dado)
    words = text.split()
    if not words:
        return []
    lines = []
    cur = ""
    while words:
        w0 = words.pop(0)
        test = (cur + " " + w0).strip() if cur else w0
        tw, _ = measure_text_mm(test, font, glyph_size_mm=font_size_mm)
        if tw <= w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w0
    if cur:
        lines.append(cur)

    line_h = font_size_mm * line_spacing
    block_h = line_h * len(lines)
    scale = 1.0
    if block_h > h and block_h > 0:
        scale = h / block_h
        line_h *= scale

    out: list[np.ndarray] = []
    # y_top es y + h, dibujamos descendiendo
    y_top = y + h
    for i, ln in enumerate(lines):
        polys = text_to_polylines(ln, font, glyph_size_mm=font_size_mm * scale, steps=steps)
        if not polys:
            continue
        # ancho de la línea para alinear
        all_pts = np.vstack(polys)
        minx, _miny = all_pts.min(axis=0)
        maxx, maxy = all_pts.max(axis=0)
        lw = float(maxx - minx)
        # posición base
        if align == "center":
            x0 = x + (w - lw) / 2.0
        elif align == "right":
            x0 = x + (w - lw)
        else:
            x0 = x
        y_base = y_top - (i + 1) * line_h  # baseline aproximada
        out.extend(translate_polys(polys, dx=x0 - minx, dy=y_base - 0.0))
    return out


# ===================== Shapes -> polilíneas =====================
def shapes_to_polylines(shapes: list[dict], circle_steps: int, text_steps: int, box_mm: float) -> list[np.ndarray]:
    polys: list[np.ndarray] = []
    for sh in shapes:
        t = sh.get("type")
        d = sh.get("data", {})
        if t == "line":
            if isinstance(sh.get("data"), list) and len(sh["data"]) >= 2:
                a, b = sh["data"][0], sh["data"][1]
                polys.append(np.array([[float(a["x"]), float(a["y"])],
                                    [float(b["x"]), float(b["y"])]], dtype=float))
        elif t == "rect":
            x, y, w, h = d["x"], d["y"], d["w"], d["h"]
            poly = np.array([[x, y], [x+w, y], [x+w, y+h], [x, y+h], [x, y]], dtype=float)
            polys.append(poly)
        elif t == "circle":
            cx, cy, r = d["cx"], d["cy"], d["r"]
            n = max(24, int(circle_steps))
            th = np.linspace(0.0, 2.0*math.pi, n, endpoint=False)
            pts = np.stack([cx + r*np.cos(th), cy + r*np.sin(th)], axis=1)
            pts = np.vstack([pts, pts[:1]])
            polys.append(pts.astype(float))
        elif t == "triangle":
            ax, ay = d["ax"], d["ay"]
            bx, by = d["bx"], d["by"]
            cx, cy = d["cx"], d["cy"]
            pts = np.array([[ax, ay], [bx, by], [cx, cy], [ax, ay]], dtype=float)
            polys.append(pts)
        elif t == "path":
            pts = sh["data"]
            if isinstance(pts, list) and len(pts) >= 2:
                arr = np.array([[float(p["x"]), float(p["y"])] for p in pts if "x" in p and "y" in p], dtype=float)
                if len(arr) >= 2:
                    polys.append(arr)
        elif t == "textbox":
            x, y, w, h = d["x"], d["y"], d["w"], d["h"]
            txt = d.get("text", "")
            align = d.get("align", "left")
            font = sh.get("font") or None
            fs = float(sh.get("fontSizeMm") or 3.0)
            polys.extend(textblock_to_polylines_mm(txt, font, fs, x, y, w, h, align=align, steps=text_steps))
        else:
            # ignorado / no soportado
            pass
    return polys


# ===================== Pipelines =====================
def generate_gcode_from_text(text: str, font_path: str | None, size_mm: float, box_mm: float,
                              margin_mm: float, steps: int, feed: float, rapid: float,
                              flip_y: bool = False, decimals: int = 2):
    font = _ensure_font(font_path)
    # 1) Texto -> polilíneas (mm) con altura aprox size_mm
    polys = text_to_polylines(text, font, glyph_size_mm=size_mm, steps=steps)

    # 2) Fit y centro en box
    polys_mm = scale_fit_center_mm(polys, box_mm=box_mm, margin_mm=margin_mm)
    polys_mm = maybe_flip_y(polys_mm, box_mm=box_mm, flip_y=flip_y)

    # 3) G-code
    gcode = polylines_to_gcode(polys_mm, feed_draw=feed, feed_rapid=rapid, decimals=decimals)
    return polys_mm, gcode


def gcode_from_shapes(shapes: list[dict], feed_draw: float, feed_rapid: float, decimals: int,
                      circle_steps: int, text_steps: int, flip_y: bool,
                      box_mm: float, work_mm: float, margin_mm: float, fit_to_work: bool):

    polys = shapes_to_polylines(shapes, circle_steps=circle_steps, text_steps=text_steps, box_mm=box_mm)

    # 1) Normalización al workspace opcional
    height_for_flip = box_mm
    if fit_to_work:
        polys = _box_to_work(polys, box_mm=box_mm, work_mm=work_mm)
        height_for_flip = work_mm

    # 2) RECORTE a área activa (workspace - margen) en el espacio actual
    xmin, xmax, ymin, ymax = _active_rect(box_mm=box_mm, work_mm=work_mm, margin_mm=margin_mm, fit_to_work=fit_to_work)
    polys = _clip_polylines_to_rect(polys, xmin, xmax, ymin, ymax)

    # 3) Flip opcional respecto a la altura correcta
    polys = maybe_flip_y(polys, height_mm=height_for_flip, flip_y=flip_y)

    # 4) A G-code
    g = polylines_to_gcode(polys, feed_draw=feed_draw, feed_rapid=feed_rapid, decimals=decimals)
    return g


# --- NUEVO: clipping de segmentos (Liang–Barsky) y polilíneas ---
def _clip_segment_to_rect(x0, y0, x1, y1, xmin, xmax, ymin, ymax, eps=1e-9):
    dx, dy = x1 - x0, y1 - y0
    p = [-dx, dx, -dy, dy]
    q = [x0 - xmin, xmax - x0, y0 - ymin, ymax - y0]
    u1, u2 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if abs(pi) < eps:
            if qi < 0:  # paralelo y fuera
                return None
        else:
            t = qi / pi
            if pi < 0:
                if t > u2: return None
                if t > u1: u1 = t
            else:
                if t < u1: return None
                if t < u2: u2 = t
    sx, sy = x0 + u1 * dx, y0 + u1 * dy
    ex, ey = x0 + u2 * dx, y0 + u2 * dy
    return sx, sy, ex, ey

def _clip_polyline_to_rect(poly: np.ndarray, xmin, xmax, ymin, ymax, eps=1e-9):
    """Devuelve lista de sub-polilíneas recortadas al rectángulo."""
    out = []
    cur = []
    for i in range(len(poly) - 1):
        x0, y0 = float(poly[i, 0]), float(poly[i, 1])
        x1, y1 = float(poly[i+1, 0]), float(poly[i+1, 1])
        clipped = _clip_segment_to_rect(x0, y0, x1, y1, xmin, xmax, ymin, ymax)
        if clipped is None:
            if len(cur) >= 2:
                out.append(np.array(cur, dtype=float))
            cur = []
            continue
        sx, sy, ex, ey = clipped
        if not cur:
            cur.append([sx, sy])
        else:
            lx, ly = cur[-1]
            if abs(lx - sx) > eps or abs(ly - sy) > eps:
                cur.append([sx, sy])
        cur.append([ex, ey])
    if len(cur) >= 2:
        out.append(np.array(cur, dtype=float))
    return out

def _clip_polylines_to_rect(polys: list[np.ndarray], xmin, xmax, ymin, ymax):
    out = []
    for p in polys:
        out.extend(_clip_polyline_to_rect(p, xmin, xmax, ymin, ymax))
    return out

def _active_rect(box_mm: float, work_mm: float, margin_mm: float, fit_to_work: bool):
    """xmin, xmax, ymin, ymax en el **mismo espacio** que 'polys' se encuentren."""
    if fit_to_work:
        # ya estamos en workspace [0..work]
        return (margin_mm, work_mm - margin_mm, margin_mm, work_mm - margin_mm)
    else:
        pad = (box_mm - work_mm) / 2.0
        xmin = pad + margin_mm
        xmax = pad + work_mm - margin_mm
        ymin = pad + margin_mm
        ymax = pad + work_mm - margin_mm
        return (xmin, xmax, ymin, ymax)
