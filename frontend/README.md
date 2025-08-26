# Frontend (Vue 3)

This directory contains the **Vue 3 web application** that provides the user interface to control the XY plotter.  
It implements three modes: **Drawing**, **AI**, and **Mimic**.

---

## 📂 Structure

- `App.vue` → Main layout (mode tabs + panel sidebar).
- `components/CanvasStage.vue` → Canvas orchestrator (renders DibujoCanvas, IACanvas, MimicCanvas).
- `components/ModeDibujoPanel.vue` → Drawing mode panel.
- `components/ModeIAPanel.vue` → AI mode panel.
- `components/ModeMimicPanel.vue` → Mimic mode panel.
- `components/DrawerConfig.vue` → Global configuration sidebar.
- `components/PlotterBar.vue` → Bottom bar (serial port, send/clear).
- `components/DibujoCanvas.vue` → Drawing canvas logic.
- `components/IACanvas.vue` → AI canvas logic.
- `components/MimicCanvas.vue` → Mimic canvas logic.
- `composables/geometry.js` → Geometry helper functions.
- `composables/useHistory.js` → Undo/redo composable.
- `assets/` → Icons and styles.
- `main.js` → Application entry point.

---

## ▶️ Run the frontend

```bash
cd frontend
npm install
npm run dev
````

The app will be available at `http://localhost:5173` (Vite default).

---

## ✨ Features

* **Canvas in millimeters**: visual workspace matches real physical size.
* **Drawing mode**: vector tools (lines, rectangles, circles, text).
* **AI mode**: generate vector strokes from AI prompts.
* **Mimic mode**: manual head control via keyboard input.
* **Undo/Redo**: local editing history.
* **Serial connection UI**: select available ports and send G-code.

---

## 🔮 Roadmap

* [ ] Global loader for AI generation / G-code execution.
* [ ] Replace REST calls with WebSocket for real-time feedback.
* [ ] Responsive UI improvements.
* [ ] Export SVG directly from frontend.
