# -*- coding: utf-8 -*-
import os
import traceback
from typing import List, Optional, Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from gcode import (
    BOX_MM_DEFAULT, FEED_RAPID_DEFAULT, FEED_DRAW_DEFAULT, ARC_STEPS_DEFAULT,
    GcodeError,
    generate_gcode_from_text,
    gcode_from_shapes,
)

app = FastAPI(title="PlotterXY API")

# CORS para dev (Vite por defecto 5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# === Static de fuentes ===
FONTS_DIR = os.path.join(os.path.dirname(__file__), "fonts")
os.makedirs(FONTS_DIR, exist_ok=True)
# Servimos archivos font en /static/fonts/...
app.mount("/static/fonts", StaticFiles(directory=FONTS_DIR), name="static-fonts")


class PolyRequest(BaseModel):
    text: str = Field(default="你好")
    font: Optional[str] = Field(default=None, description="Nombre de la fuente (archivo .ttf en backend/fonts)")
    size: float = Field(default=33.0)
    box: float = Field(default=BOX_MM_DEFAULT)
    margin: float = Field(default=1.5)
    steps: int = Field(default=ARC_STEPS_DEFAULT, ge=1, le=64)
    flip_y: bool = Field(default=False)


class PolyResponse(BaseModel):
    polylines: List[List[List[float]]]
    box: float


class GcodeRequest(PolyRequest):
    feed: float = Field(default=FEED_DRAW_DEFAULT)
    rapid: float = Field(default=FEED_RAPID_DEFAULT)
    decimals: int = Field(default=2, ge=0, le=4)


class GcodeResponse(BaseModel):
    gcode: List[str]


class ShapeItem(BaseModel):
    type: str
    data: Any
    font: Optional[str] = None
    fontSizeMm: Optional[float] = None

class ShapesRequest(BaseModel):
    shapes: List[ShapeItem]
    box: float = Field(default=BOX_MM_DEFAULT)
    work_mm: float = Field(default=BOX_MM_DEFAULT)
    margin_mm: float = Field(default=0)
    fit_to_work: bool = Field(default=False)

    feed: float = Field(default=FEED_DRAW_DEFAULT)
    rapid: float = Field(default=FEED_RAPID_DEFAULT)
    decimals: int = Field(default=2)
    circle_steps: int = Field(default=ARC_STEPS_DEFAULT)
    text_steps: int = Field(default=1)
    flip_y: bool = Field(default=False)


class SendRequest(ShapesRequest):
    port: str
    baud: int = Field(default=115200)
    wait_ok: bool = Field(default=True)


class SendResponse(BaseModel):
    log: List[str]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/fonts")
def list_fonts(request: Request):
    FONTS_DIR = os.path.join(os.path.dirname(__file__), "fonts")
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


@app.post("/polylines", response_model=PolyResponse)
def api_polylines(req: PolyRequest):
    try:
        polys, _ = generate_gcode_from_text(
            text=req.text, font_path=req.font, size_mm=req.size,
            box_mm=req.box, margin_mm=req.margin, steps=req.steps,
            feed=FEED_DRAW_DEFAULT, rapid=FEED_RAPID_DEFAULT,
            flip_y=req.flip_y, decimals=2
        )
        polys_list = [p.tolist() for p in polys]
        return {"polylines": polys_list, "box": req.box}
    except GcodeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Error generando polilíneas")


@app.post("/gcode", response_model=GcodeResponse)
def api_gcode(req: GcodeRequest):
    try:
        polys, g = generate_gcode_from_text(
            text=req.text, font_path=req.font, size_mm=req.size,
            box_mm=req.box, margin_mm=req.margin, steps=req.steps,
            feed=req.feed, rapid=req.rapid, flip_y=req.flip_y, decimals=req.decimals
        )
        return {"gcode": g}
    except GcodeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Error generando G-code")


@app.post("/gcode_from_shapes", response_model=GcodeResponse)
def api_gcode_from_shapes(req: ShapesRequest):
    try:
        g = gcode_from_shapes(
            shapes=[s.dict() for s in req.shapes],
            feed_draw=req.feed,
            feed_rapid=req.rapid,
            decimals=req.decimals,
            circle_steps=req.circle_steps,
            text_steps=req.text_steps,
            flip_y=req.flip_y,
            box_mm=req.box,
            work_mm=req.work_mm,
            margin_mm=req.margin_mm, 
            fit_to_work=req.fit_to_work,
        )
        return {"gcode": g}
    except GcodeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Error generando G-code desde shapes")


@app.get("/ports")
def api_ports():
    try:
        import serial.tools.list_ports as lp
        ports = [p.device for p in lp.comports()]
        return {"ports": ports}
    except Exception:
        return {"ports": []}


@app.post("/send", response_model=SendResponse)
def api_send_text(req: GcodeRequest):
    # Compat: envío basada en texto (se mantiene)
    try:
        _, g = generate_gcode_from_text(
            text=req.text, font_path=req.font, size_mm=req.size,
            box_mm=req.box, margin_mm=req.margin, steps=req.steps,
            feed=req.feed, rapid=req.rapid, flip_y=req.flip_y, decimals=req.decimals
        )
    except GcodeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Error generando G-code")

    return _send_serial(g, req.port, req.baud, req.wait_ok)


@app.post("/send_shapes", response_model=SendResponse)
def api_send_shapes(req: SendRequest):
    try:
        g = gcode_from_shapes(
            shapes=[s.dict() for s in req.shapes],
            feed_draw=req.feed,
            feed_rapid=req.rapid,
            decimals=req.decimals,
            circle_steps=req.circle_steps,
            text_steps=req.text_steps,
            flip_y=req.flip_y,
            box_mm=req.box,
            work_mm=req.work_mm,
            margin_mm=req.margin_mm,
            fit_to_work=req.fit_to_work,
        )
    except GcodeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Error generando G-code")

    return _send_serial(g, req.port, req.baud, req.wait_ok)


def _send_serial(g: List[str], port: str, baud: int, wait_ok: bool):
    try:
        import time, serial
        log: list[str] = []
        with serial.Serial(port, baud, timeout=1) as ser:
            time.sleep(2)  # reset típico Arduino
            for line in g:
                cmd = (line + "\n").encode("ascii")
                ser.write(cmd)
                if wait_ok:
                    resp = ser.readline().decode(errors="ignore").strip()
                    log.append(f"TX: {line} | RX: {resp}")
                else:
                    log.append(f"TX: {line}")
            time.sleep(0.2)
            while ser.in_waiting:
                log.append("RX: " + ser.readline().decode(errors="ignore").strip())
        return {"log": log}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error serie: {e}")

# main.py (añadir)
from fastapi import WebSocket, WebSocketDisconnect
import json

# --- Puente serie simple para teleop ---
class SerialBridge:
    def __init__(self):
        self.ser = None
        self.port = None
        self.baud = 115200

    def open(self, port: str, baud: int = 115200):
        if self.ser and self.ser.is_open and self.port == port and self.baud == baud:
            return
        if self.ser and self.ser.is_open:
            try: self.ser.close()
            except: pass
        import serial, time
        self.ser = serial.Serial(port, baud, timeout=1)
        self.port = port; self.baud = baud
        time.sleep(2)  # reset típico Arduino

    def send(self, line: str, wait_ok: bool = True) -> str:
        if not self.ser: raise Exception("Serial no abierto")
        self.ser.write((line + "\n").encode("ascii"))
        if wait_ok:
            return self.ser.readline().decode(errors="ignore").strip()
        return ""

    def close(self):
        if self.ser:
            try: self.ser.close()
            except: pass
        self.ser = None

bridge = SerialBridge()

@app.websocket("/ws/mimic")
async def ws_mimic(ws: WebSocket):
    await ws.accept()
    feed = FEED_DRAW_DEFAULT
    rapid = FEED_RAPID_DEFAULT
    try:
        while True:
            msg = await ws.receive_json()
            t = msg.get("t")
            if t == "hello":
                port = msg.get("port")
                baud = int(msg.get("baud") or 115200)
                feed = int(msg.get("feed") or FEED_DRAW_DEFAULT)
                rapid = int(msg.get("rapid") or FEED_RAPID_DEFAULT)
                bridge.open(port, baud)
                bridge.send("G21", wait_ok=False)
                bridge.send("G90", wait_ok=False)
                bridge.send("M5",  wait_ok=False)
                await ws.send_json({"t": "ready"})
            elif t == "home":
                bridge.send("G28")
                await ws.send_json({"t":"ack","cmd":"G28"})
            elif t == "pen":
                down = bool(msg.get("down"))
                bridge.send("M3" if down else "M5")
                await ws.send_json({"t":"ack","pen":down})
            elif t == "move":
                x = float(msg["x"]); y = float(msg["y"])
                draw = bool(msg.get("draw", False))
                if draw:
                    bridge.send(f"G1 X{round(x,3)} Y{round(y,3)} F{int(feed)}")
                else:
                    bridge.send(f"G0 X{round(x,3)} Y{round(y,3)} F{int(rapid)}")
                await ws.send_json({"t":"ack","x":x,"y":y})
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await ws.send_json({"t":"error","detail":str(e)})
        except:
            pass
