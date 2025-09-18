# Firmware (Arduino Uno)

This directory contains the **Arduino Uno firmware** that drives the XY plotter.  
The firmware receives **G-code commands** from the backend and controls stepper motors accordingly.

---

## 📂 Structure

- `platform.ini` → PlatformIO configuration.
- `src/` → Firmware source code.

---

## 🛠️ Functionality

- Interpret **G-code commands** over serial.
- Drive stepper motors for XY motion.
- Manage feed rate, rapid moves, and workspace limits.

⚠️ Low-level details (timers, stepper library, acceleration ramps) → **TODO: document here**.

---

## ▶️ Upload to Arduino

1. Install [PlatformIO](https://platformio.org/) (VSCode extension or CLI).
2. Connect Arduino Uno via USB.
3. From `firmware/arduino_uno` run:

```bash
pio run --target upload
````

---

## 🔮 Roadmap

* [ ] Optimize serial communication for higher throughput.
* [ ] Implement acceleration / deceleration profiles.
