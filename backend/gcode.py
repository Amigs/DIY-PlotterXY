# -*- coding: utf-8 -*-
"""
Utilidades: texto -> polilíneas -> mm -> G-code
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")  # backend no interactivo (servidor)
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from matplotlib.path import Path as MplPath

BOX_MM_DEFAULT = 35.0
FEED_RAPID_DEFAULT = 3000.0
FEED_DRAW_DEFAULT = 1200.0
ARC_STEPS_DEFAULT = 8

class GcodeError(Exception):
    pass

def _ensure_font(font_path: str | None) -> str:
    """Devuelve una ruta de fuente válida o levanta error claro."""
    # Preferencia: fuente explícita
    if font_path and os.path.isfile(font_path):
        return font_path
    # Buscar en ./fonts/
    guess = os.path.join(os.path.dirname(__file__), "fonts", "NotoSansCJK-Regular.ttc")
    if os.path.isfile(guess):
        return guess
    # Fallback muy básico: DejaVu (no cubre CJK completo)
    try:
        from matplotlib import font_manager
        for f in font_manager.findSystemFonts(fontpaths=None, fontext='ttf'):
            base = os.path.basename(f).lower()
            if 'dejavu' in base and 'sans' in base:
                return f
    except Exception:
        pass
    raise GcodeError("No se encontró una fuente válida. Pasa --font o coloca una .ttc/.ttf en backend/fonts/")


def text_to_polylines(text: str, font_path: str, glyph_size: float = 1.0, steps: int = ARC_STEPS_DEFAULT):
    """Convierte texto a lista de polilíneas (cada una Nx2) en unidades de fuente."""
    fp = FontProperties(fname=font_path)
    tp = TextPath((0, 0), text, size=glyph_size, prop=fp)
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


def maybe_flip_y(polys_mm: list[np.ndarray], box_mm: float, flip_y: bool):
    if not flip_y:
        return polys_mm
    out = []
    for p in polys_mm:
        q = p.copy()
        q[:, 1] = box_mm - q[:, 1]
        out.append(q)
    return out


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


def generate_gcode_from_text(text: str, font_path: str | None, size_mm: float, box_mm: float,
                              margin_mm: float, steps: int, feed: float, rapid: float,
                              flip_y: bool = False, decimals: int = 2):
    font = _ensure_font(font_path)
    # 1) Texto -> polilíneas en unidades de fuente
    polys = text_to_polylines(text, font, glyph_size=1.0, steps=steps)

    # 2) Escalado aproximado a size_mm
    if polys:
        all_pts = np.vstack(polys)
        w = float(all_pts[:, 0].max() - all_pts[:, 0].min())
        h = float(all_pts[:, 1].max() - all_pts[:, 1].min())
        if max(w, h) > 0:
            s1 = size_mm / max(w, h)
            polys = [p * s1 for p in polys]

    # 3) Fit final y centrado en box
    polys_mm = scale_fit_center_mm(polys, box_mm=box_mm, margin_mm=margin_mm)
    polys_mm = maybe_flip_y(polys_mm, box_mm=box_mm, flip_y=flip_y)

    # 4) G-code
    gcode = polylines_to_gcode(polys_mm, feed_draw=feed, feed_rapid=rapid, decimals=decimals)
    return polys_mm, gcode