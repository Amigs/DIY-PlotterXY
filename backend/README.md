# Backend (FastAPI)

This directory contains the **FastAPI backend** that connects the frontend with the firmware.  
It provides routes for AI prompt-to-strokes generation, G-code execution, and a WebSocket channel for mimic control.

---

## 📂 Structure

- `main.py` → FastAPI entry point.
- `routers/ai.py` → AI generation endpoints.
- `routers/gcode_router.py` → G-code execution endpoints.
- `routers/mimic_ws.py` → WebSocket for live mimic control.
- `services/openai_client.py` → Integration with OpenAI.
- `services/vectorize.py` → Convert images to vector strokes.
- `core/settings.py` → Configuration (API keys, ports, etc.).
- `fonts/` → Supported fonts for text rendering.

---

## 📡 API

### REST Endpoints
- `POST /ai/prompt_to_strokes` → Input a text prompt, returns vector strokes.
- `POST /gcode/execute` → Send G-code commands to firmware.

### WebSocket
- `WS /mimic` → Real-time control channel for Mimic mode.

⚠️ Some parts still rely on HTTP REST and will later migrate to WebSocket.

---

## ▶️ Run the backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
````

By default, the server runs at `http://localhost:8000`.

---

## 🔮 Roadmap

* [ ] Full WebSocket integration (AI + G-code).
* [ ] Authentication / API key protection.
* [ ] Persistent logging of executed jobs.

