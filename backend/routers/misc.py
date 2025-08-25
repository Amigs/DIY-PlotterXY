# -*- coding: utf-8 -*-
import os
from fastapi import APIRouter, Request
import serial.tools.list_ports as lp

from core.settings import FONTS_DIR

router = APIRouter(prefix="/misc", tags=["misc"])

@router.get("/health")
def health():
    return {"ok": True}

@router.get("/fonts")
def list_fonts(request: Request):
    out = []
    base = str(request.base_url).rstrip("/")  # p.ej. http://localhost:8000
    for fn in os.listdir(FONTS_DIR):
        low = fn.lower()
        if low.endswith((".ttf", ".otf", ".woff", ".woff2", ".ttc")):
            family = os.path.splitext(fn)[0]
            url = f"{base}/static/fonts/{fn}"
            fmt = "truetype" if low.endswith(".ttf") else (
                "opentype" if low.endswith(".otf") else ("woff2" if low.endswith(".woff2") else "woff")
            )
            out.append({"family": family, "url": url, "format": fmt})
    return {"fonts": out}

@router.get("/ports")
def api_ports():
    try:
        ports = [p.device for p in lp.comports()]
        return {"ports": ports}
    except Exception:
        return {"ports": []}

