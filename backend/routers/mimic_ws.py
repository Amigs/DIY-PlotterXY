# -*- coding: utf-8 -*-
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from gcode import (
    FEED_RAPID_DEFAULT, FEED_DRAW_DEFAULT,
)

router = APIRouter(prefix="/mimic", tags=["mimic"])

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

@router.websocket("/ws")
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
