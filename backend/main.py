# -*- coding: utf-8 -*-
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional
import traceback

from gcode import (
    BOX_MM_DEFAULT, FEED_RAPID_DEFAULT, FEED_DRAW_DEFAULT, ARC_STEPS_DEFAULT,
    generate_gcode_from_text, GcodeError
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

class PolyRequest(BaseModel):
    text: str = Field(default="你好")
    font: Optional[str] = Field(default=None, description="Ruta a .ttf/.ttc en el servidor")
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

class SendRequest(GcodeRequest):
    port: str
    baud: int = Field(default=115200)
    wait_ok: bool = Field(default=True)

class SendResponse(BaseModel):
    log: List[str]

@app.get("/health")
def health():
    return {"ok": True}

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

@app.get("/ports")
def api_ports():
    try:
        import serial.tools.list_ports as lp
        ports = [p.device for p in lp.comports()]
        return {"ports": ports}
    except Exception:
        return {"ports": []}

@app.post("/send", response_model=SendResponse)
def api_send(req: SendRequest):
    # Generar gcode y enviarlo por serie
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

    try:
        import time, serial
        log: list[str] = []
        with serial.Serial(req.port, req.baud, timeout=1) as ser:
            time.sleep(2)  # reset típico Arduino
            for line in g:
                cmd = (line + "\n").encode("ascii")
                ser.write(cmd)
                if req.wait_ok:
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