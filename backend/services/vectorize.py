# app/services/vectorize.py
# -*- coding: utf-8 -*-
from __future__ import annotations
import base64
from typing import List, Dict, Tuple
import numpy as np
import cv2

# ---------- Utils geom ----------
def rdp(points: List[Tuple[float,float]], eps: float) -> List[Tuple[float,float]]:
    if len(points) < 3: return points[:]
    ax, ay = points[0]; bx, by = points[-1]
    def perp_dist(p, a, b):
        (px,py) = p; (ax,ay) = a; (bx,by) = b
        area2 = abs((bx-ax)*(ay-py) - (ax-px)*(by-ay))
        L = ((bx-ax)**2 + (by-ay)**2) ** 0.5 or 1.0
        return area2 / L
    idx, maxd = -1, -1.0
    for i in range(1, len(points)-1):
        d = perp_dist(points[i], (ax,ay), (bx,by))
        if d > maxd: idx, maxd = i, d
    if maxd > eps:
        left  = rdp(points[:idx+1], eps)
        right = rdp(points[idx:], eps)
        return left[:-1] + right
    else:
        return [points[0], points[-1]]

def resample(points: List[Tuple[float,float]], step: float) -> List[Tuple[float,float]]:
    if len(points) < 2: return points[:]
    out = [points[0]]
    acc = 0.0
    for i in range(1, len(points)):
        ax, ay = out[-1]; bx, by = points[i]
        dx, dy = bx-ax, by-ay
        seg = (dx*dx + dy*dy) ** 0.5
        while acc + seg >= step:
            t = (step - acc) / seg
            out.append((ax + dx*t, ay + dy*t))
            ax, ay = out[-1]
            dx, dy = bx-ax, by-ay
            seg = (dx*dx + dy*dy) ** 0.5
            acc = 0.0
        acc += seg
    if out[-1] != points[-1]:
        out.append(points[-1])
    return out

# ---------- Core ----------
def decode_image_b64(b64: str) -> np.ndarray:
    data = base64.b64decode(b64)
    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("No pude decodificar la imagen base64")
    return img  # BGR

def image_b64_to_strokes(
    b64: str,
    work_mm: float = 35.0,
    margin_mm: float = 0.0,
    flip_y: bool = False,
    # preproc
    blur: int = 3,
    canny1: int = 80,
    canny2: int = 160,
    # filtros/salida
    min_points: int = 30,         # descartar contornos muy pequeños
    simplify_eps_mm: float = 0.10,
    resample_step_mm: float = 0.20,
) -> List[Dict]:
    """
    Devuelve strokes: [{ points: [{x,y},...], closed?: bool }]
    Coordenadas en mm, normalizadas al workspace [margin, work-margin].
    """
    img = decode_image_b64(b64)
    h, w = img.shape[:2]

    # Gray + blur + canny
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if blur and blur >= 3 and blur % 2 == 1:
        gray = cv2.GaussianBlur(gray, (blur, blur), 0)
    edges = cv2.Canny(gray, threshold1=canny1, threshold2=canny2)

    # Contornos (toma todos, no solo externos; así capta detalles)
    # CHAIN_APPROX_NONE conserva todos los puntos del borde
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)

    # Escala px->mm (preservando aspect ratio), dentro del área activa
    avail = max(0.0, work_mm - 2.0*margin_mm)
    if avail <= 0:
        raise ValueError("work_mm y margin_mm invalidan el área activa (<=0).")
    sx = sy = min(avail / float(w), avail / float(h))

    # Mapping de (x_px,y_px) → (x_mm,y_mm). Origen mm en esquina inferior-izquierda.
    def px_to_mm(x_px, y_px):
        x_mm = margin_mm + x_px * sx
        y_mm = margin_mm + (h - y_px) * sy  # flip vertical
        if flip_y:
            # flip respecto al área activa [m..m+avail]
            y_mm = margin_mm + (avail - (y_mm - margin_mm))
        return (x_mm, y_mm)

    strokes: List[Dict] = []
    for cnt in contours:
        if len(cnt) < min_points:
            continue
        # cnt es Nx1x2 (int)
        pts_px = [(int(p[0][0]), int(p[0][1])) for p in cnt]
        # Mapear a mm
        pts_mm = [px_to_mm(x, y) for (x, y) in pts_px]

        # Simplificar y re-muestrear en mm
        if simplify_eps_mm and simplify_eps_mm > 0:
            pts_mm = rdp(pts_mm, simplify_eps_mm)
        if resample_step_mm and resample_step_mm > 0:
            pts_mm = resample(pts_mm, resample_step_mm)

        if len(pts_mm) >= 2:
            strokes.append({
                "points": [{"x": float(x), "y": float(y)} for (x, y) in pts_mm],
                "closed": False  # puedes estimarlo si (dist(first,last) < umbral)
            })

    return strokes
