# -*- coding: utf-8 -*-
import time, serial, traceback
from typing import Any, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from gcode import (
    BOX_MM_DEFAULT, FEED_RAPID_DEFAULT, FEED_DRAW_DEFAULT, ARC_STEPS_DEFAULT,
    GcodeError,
    gcode_from_shapes,
)

router = APIRouter(prefix="/gcode", tags=["gcode"])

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

@router.post("/send_shapes", response_model=SendResponse)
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

def _send_serial(g: list[str], port: str, baud: int, wait_ok: bool):
    try:
        log: list[str] = []
        with serial.Serial(port, baud, timeout=1) as ser:
            time.sleep(2)  # reset Arduino

            # Drena cualquier banner de arranque
            t0 = time.time()
            while time.time() - t0 < 1.0:
                if ser.in_waiting:
                    log.append("RX: " + ser.readline().decode(errors="ignore").strip())
                else:
                    time.sleep(0.01)

            for line in g:
                ser.write((line + "\n").encode("ascii"))
                if wait_ok:
                    rx_lines = []
                    deadline = time.time() + 5.0  # timeout por comando
                    while time.time() < deadline:
                        resp = ser.readline().decode(errors="ignore").strip()
                        if not resp:
                            continue
                        rx_lines.append(resp)
                        if resp == "ok" or resp.startswith("error"):
                            break
                    log.append(f"TX: {line} | RX: {' | '.join(rx_lines) if rx_lines else '<no resp>'}")
                else:
                    log.append(f"TX: {line}")

            # Drena resto
            time.sleep(0.2)
            while ser.in_waiting:
                log.append("RX: " + ser.readline().decode(errors="ignore").strip())

        return {"log": log}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error serie: {e}")
