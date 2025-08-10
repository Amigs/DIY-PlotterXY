<template>
    <div class="app">
        <!-- Topbar -->
        <header class="topbar">
            <div class="brand">
                <span class="logo" aria-hidden="true">🖊️</span>
                <strong>Plotter XY</strong>
            </div>

            <nav class="tabs" role="tablist" aria-label="Modo">
                <button :class="['tab', { active: mode === 'dibujo' }]" @click="mode = 'dibujo'">Dibujo</button>
                <button :class="['tab', { active: mode === 'ia' }]" @click="mode = 'ia'">IA</button>
                <button :class="['tab', { active: mode === 'mimic' }]" @click="mode = 'mimic'">Mimic</button>
            </nav>

            <div class="mode-pill" :data-mode="mode">MODO: {{ mode.toUpperCase() }}</div>

            <div class="spacer" />
            <button class="btn ghost" @click="drawerOpen = true" aria-label="Abrir configuración">⚙️ Config</button>
        </header>

        <!-- Main layout (fixed height) -->
        <main class="layout">
            <!-- Center stage -->
            <section class="stage">
                <div class="canvas-wrap">
                    <canvas ref="canvas" :width="canvasW" :height="canvasH" aria-label="Área de dibujo" />
                    <!-- Overlay input for text box -->
                    <input v-if="textOverlay.visible" ref="textInput" class="text-overlay" :style="textOverlayStyle"
                        v-model="textOverlay.value" @keydown.enter.stop.prevent="commitTextOverlay"
                        @blur="commitTextOverlay" placeholder="Escribe y Enter…" />
                </div>
                <footer class="status">
                    <div>Box: {{ box }}mm · Margen: {{ margin }}mm · Grid: {{ gridMm }}mm · Steps: {{ steps }}</div>
                    <div>FlipY: {{ flipY ? 'Sí' : 'No' }} · Feed: {{ feed }} · Rapid: {{ rapid }}</div>
                </footer>
            </section>

            <!-- Right panel varies per mode -->
            <aside class="panel" aria-live="polite">
                <h2 class="panel-title">
                    <span v-if="mode === 'dibujo'">Herramientas de dibujo</span>
                    <span v-else-if="mode === 'ia'">IA generativa</span>
                    <span v-else>Mimic</span>
                </h2>

                <!-- DIBUJO -->
                <template v-if="mode === 'dibujo'">
                    <div class="tool-row">
                        <button :class="['tool', { active: tool === 'select' }]" @click="tool = 'select'"
                            title="Seleccionar">↖</button>
                        <button :class="['tool', { active: tool === 'free' }]" @click="tool = 'free'"
                            title="Libre">✏️</button>
                        <button :class="['tool', { active: tool === 'line' }]" @click="tool = 'line'" title="Línea">／</button>
                        <button :class="['tool', { active: tool === 'rect' }]" @click="tool = 'rect'"
                            title="Rectángulo">▭</button>
                        <button :class="['tool', { active: tool === 'circle' }]" @click="tool = 'circle'"
                            title="Círculo">◯</button>
                        <button :class="['tool', { active: tool === 'triangle' }]" @click="tool = 'triangle'"
                            title="Triángulo">△</button>
                        <button :class="['tool', { active: tool === 'text' }]" @click="tool = 'text'" title="Texto">T</button>
                    </div>

                    <div class="grid-3">
                        <div>
                            <label>Grosor (px)</label>
                            <input type="range" min="1" max="8" v-model.number="stroke" />
                            <div class="hint">{{ stroke }}</div>
                        </div>
                        <div>
                            <label>Color trazo</label>
                            <input type="color" v-model="strokeColor" />
                        </div>
                        <div>
                            <label>Fuente</label>
                            <select v-model="drawFont">
                                <option value="ui-sans-serif">Sistema</option>
                                <option value="Roboto">Roboto</option>
                                <option value="Inter">Inter</option>
                                <option value="Noto Sans">Noto Sans</option>
                                <option value="Noto Serif">Noto Serif</option>
                                <option value="Courier New">Courier</option>
                            </select>
                        </div>
                    </div>

                    <div class="grid-3">
                        <div>
                            <label>Tamaño texto (px)</label>
                            <input type="number" min="10" step="1" v-model.number="drawFontSizePx" />
                        </div>
                        <div>
                            <label>Alineación</label>
                            <select v-model="textAlign">
                                <option value="left">Izq</option>
                                <option value="center">Centro</option>
                                <option value="right">Der</option>
                                <option value="justify">Justificar</option>
                            </select>
                        </div>
                        <div>
                            <label>Snapping</label>
                            <label class="row"><input type="checkbox" v-model="snapGrid" /> a grilla</label>
                        </div>
                    </div>

                    <div class="grid-3">
                        <button class="btn" @click="undo" :disabled="undoStack.length === 0">↶ Deshacer</button>
                        <button class="btn" @click="redo" :disabled="redoStack.length === 0">↷ Rehacer</button>
                        <button class="btn danger" @click="clearAll" :disabled="shapes.length === 0">🗑️ Limpiar</button>
                    </div>

                    <p class="muted">Consejo: con <b>Texto</b> arrastra para definir la caja y escribe. Enter para
                        confirmar.</p>
                </template>

                <!-- IA -->
                <template v-else-if="mode === 'ia'">
                    <div class="stack">
                        <label>¿Qué quieres que la IA genere?</label>
                        <textarea rows="6" v-model="iaPrompt"
                            placeholder="Ej: zorro geométrico en trazo continuo minimalista"></textarea>
                        <div class="grid-3">
                            <div>
                                <label>Modelo</label>
                                <select v-model="iaModel">
                                    <option>stable-diffusion</option>
                                    <option>sdxl</option>
                                    <option>flux</option>
                                </select>
                            </div>
                            <div>
                                <label>Semilla</label>
                                <input type="number" v-model.number="iaSeed" placeholder="aleatoria" />
                            </div>
                            <div>
                                <label>Variantes</label>
                                <input type="number" min="1" max="4" v-model.number="iaVariants" />
                            </div>
                        </div>
                        <p class="muted">El canvas central permanece igual; esta vista solo define la petición.</p>
                    </div>
                </template>

                <!-- MIMIC -->
                <template v-else>
                    <div class="stack">
                        <p class="muted">Mimic llegará pronto. Deja este espacio limpio por ahora.</p>
                    </div>
                </template>
            </aside>
        </main>

        <!-- Bottom Plotter bar -->
        <div class="plotterbar">
            <div class="left">
                <span class="dot" :class="{ ok: !!port }"></span>
                <span class="muted">Puerto:</span>
                <strong>{{ port || '—' }}</strong>
                <span class="muted">· Baud:</span>
                <strong>{{ baud }}</strong>
            </div>
            <div class="right">
                <button class="btn" @click="refreshPreview">Actualizar</button>
                <button class="btn primary" @click="sendToPlotter">Enviar a plotter</button>
            </div>
        </div>

        <!-- Drawer blanco: Configuración -->
        <div class="drawer" :class="{ open: drawerOpen }" @click.self="drawerOpen = false">
            <aside class="drawer-panel white" role="dialog" aria-modal="true" aria-labelledby="drawer-title">
                <header class="drawer-header">
                    <h3 id="drawer-title">Configuración</h3>
                    <button class="icon" @click="drawerOpen = false" aria-label="Cerrar">✕</button>
                </header>
                <section class="drawer-body">
                    <div class="grid-2">
                        <div>
                            <label>Puerto</label>
                            <select v-model="port">
                                <option v-for="p in ports" :key="p" :value="p">{{ p }}</option>
                            </select>
                        </div>
                        <div>
                            <label>Baud</label>
                            <input type="number" v-model.number="baud" />
                        </div>
                        <div>
                            <label>Box (mm)</label>
                            <input type="number" min="50" step="1" v-model.number="box" />
                        </div>
                        <div>
                            <label>Margen (mm)</label>
                            <input type="number" min="0" step="0.5" v-model.number="margin" />
                        </div>
                        <div>
                            <label>Curvas (steps)</label>
                            <input type="number" min="1" max="64" v-model.number="steps" />
                        </div>
                        <div>
                            <label>Grid (mm)</label>
                            <input type="number" min="1" step="1" v-model.number="gridMm" />
                        </div>
                        <div>
                            <label>Flip Y</label>
                            <label class="row"><input type="checkbox" v-model="flipY" /> invertir Y</label>
                        </div>
                        <div>
                            <label>Feed G1 (mm/min)</label>
                            <input type="number" min="50" step="50" v-model.number="feed" />
                        </div>
                        <div>
                            <label>Feed G0 (mm/min)</label>
                            <input type="number" min="200" step="100" v-model.number="rapid" />
                        </div>
                    </div>
                </section>
                <footer class="drawer-footer">
                    <small class="muted">Los cambios se reflejan al cerrar.</small>
                </footer>
            </aside>
        </div>
    </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, nextTick } from 'vue'

/** ======= Estado base ======= */
const mode = ref('dibujo')
const canvas = ref(null)
const canvasW = 900
const canvasH = 900

// Config global (drawer)
const box = ref(200)      // mm
const margin = ref(5)     // mm
const steps = ref(8)
const gridMm = ref(5)
const flipY = ref(false)
const feed = ref(1200)
const rapid = ref(3000)
const ports = ref(['COM3', 'COM4', '/dev/ttyUSB0'])
const port = ref('COM3')
const baud = ref(115200)

// Dibujo (solo stroke, sin fill)
const tool = ref('select') // select | free | line | rect | circle | triangle | text
const stroke = ref(2)
const strokeColor = ref('#0a84ff')
const drawFont = ref('Inter')
const drawFontSizePx = ref(28)
const textAlign = ref('left')
const snapGrid = ref(true)

// Scena de shapes
const shapes = reactive([]) // {type, data, stroke, color, font, fontSizePx, align}
const undoStack = reactive([])
const redoStack = reactive([])

// Drawer
const drawerOpen = ref(false)

// IA (UI)
const iaPrompt = ref('')
const iaModel = ref('stable-diffusion')
const iaSeed = ref()
const iaVariants = ref(1)

// Texto overlay
const textOverlay = reactive({ visible: false, value: '', xPx: 0, yPx: 0, wPx: 0, hPx: 0 })

/** ======= Util ======= */
const modeName = computed(() => mode.value.toUpperCase())
function mmToPxScale() { return Math.min(canvasW, canvasH) / box.value }
function toPx(mm) { return mm * mmToPxScale() }
function toMm(px) { return px / mmToPxScale() }
function origin() { // centra box en el canvas
    const s = mmToPxScale()
    const bp = box.value * s
    return { ox: (canvasW - bp) / 2, oy: (canvasH - bp) / 2 }
}
function snap(valMm) {
    return snapGrid.value ? Math.round(valMm / gridMm.value) * gridMm.value : valMm
}
function pushUndo() {
    undoStack.push(JSON.stringify(shapes))
    redoStack.length = 0
}
function restoreFrom(stack) {
    if (!stack.length) return
    const state = JSON.parse(stack.pop())
    shapes.length = 0
    for (const sh of state) shapes.push(sh)
}

/** ======= Dibujo: interacción ======= */
let isDragging = false
let startMm = null
let ghost = null // preview shape

function canvasPointToMm(evt) {
    const rect = canvas.value.getBoundingClientRect()
    const x = evt.clientX - rect.left
    const y = evt.clientY - rect.top
    const { ox, oy } = origin()
    const s = mmToPxScale()
    // clamp dentro de la caja
    const cx = Math.max(ox, Math.min(ox + box.value * s, x))
    const cy = Math.max(oy, Math.min(oy + box.value * s, y))
    const mmx = snap(toMm(cx - ox))
    const mmy = snap(toMm(cy - oy))
    return { x: mmx, y: flipY.value ? mmy : (box.value - mmy) } // trabajo en coords “plotter”
}

function onDown(e) {
    if (mode.value !== 'dibujo') return
    const p = canvasPointToMm(e)
    startMm = p
    isDragging = true
    ghost = null

    if (tool.value === 'free') {
        pushUndo()
        shapes.push({ type: 'path', data: [p], stroke: stroke.value, color: strokeColor.value })
    } else if (tool.value === 'text') {
        // arrastrar definirá la caja; el input aparece en mouseup
    }
}

function onMove(e) {
    if (mode.value !== 'dibujo') return
    const p = canvasPointToMm(e)
    if (!isDragging) {
        // hover…
        return
    }
    if (tool.value === 'free') {
        const path = shapes[shapes.length - 1]
        path.data.push(p)
        draw()
        return
    }
    // preview para el resto
    ghost = { type: tool.value, start: startMm, end: p }
    draw()
}

function onUp(e) {
    if (mode.value !== 'dibujo') return
    const p = canvasPointToMm(e)
    isDragging = false

    if (tool.value === 'free') { draw(); return }

    if (!startMm) { ghost = null; return }
    const a = startMm, b = p
    pushUndo()

    if (tool.value === 'line') {
        shapes.push({ type: 'line', data: [a, b], stroke: stroke.value, color: strokeColor.value })
    } else if (tool.value === 'rect') {
        shapes.push({ type: 'rect', data: boxFrom(a, b), stroke: stroke.value, color: strokeColor.value })
    } else if (tool.value === 'circle') {
        const r = distMm(a, b)
        shapes.push({ type: 'circle', data: { cx: a.x, cy: a.y, r }, stroke: stroke.value, color: strokeColor.value })
    } else if (tool.value === 'triangle') {
        const bb = boxFrom(a, b)
        const t = triangleFromBox(bb)
        shapes.push({ type: 'triangle', data: t, stroke: stroke.value, color: strokeColor.value })
    } else if (tool.value === 'text') {
        // crear overlay input en la caja arrastrada
        const bb = boxFrom(a, b)
        showTextOverlay(bb)
        // el commit del texto inserta el shape
    }

    ghost = null
    startMm = null
    draw()
}

function distMm(a, b) { const dx = a.x - b.x, dy = a.y - b.y; return Math.hypot(dx, dy) }
function boxFrom(a, b) {
    const x = Math.min(a.x, b.x), y = Math.min(a.y, b.y)
    const w = Math.abs(a.x - b.x), h = Math.abs(a.y - b.y)
    return { x, y, w, h }
}
function triangleFromBox(bb) {
    // tri isósceles
    return {
        ax: bb.x + bb.w / 2, ay: bb.y + bb.h,
        bx: bb.x, by: bb.y,
        cx: bb.x + bb.w, cy: bb.y
    }
}

/** ======= Texto overlay ======= */
const textInput = ref(null)
const textOverlayStyle = computed(() => {
    if (!textOverlay.visible) return {}
    return {
        left: textOverlay.xPx + 'px',
        top: textOverlay.yPx + 'px',
        width: textOverlay.wPx + 'px',
        height: textOverlay.hPx + 'px',
        fontFamily: drawFont.value,
        fontSize: drawFontSizePx.value + 'px',
        textAlign: textAlign.value
    }
})
function showTextOverlay(bbMm) {
    const { ox, oy } = origin()
    const s = mmToPxScale()
    // convertir coords “plotter” -> canvas (Y abajo)
    const x1 = ox + bbMm.x * s
    const yTop = oy + (box.value - (bbMm.y + bbMm.h)) * s
    textOverlay.xPx = x1
    textOverlay.yPx = yTop
    textOverlay.wPx = Math.max(20, bbMm.w * s)
    textOverlay.hPx = Math.max(22, bbMm.h * s)
    textOverlay.value = ''
    textOverlay.visible = true
    nextTick(() => textInput.value?.focus())
    // guarda la caja en mm para el commit
    textOverlay._mm = bbMm
}
function commitTextOverlay() {
    if (!textOverlay.visible) return
    const txt = (textOverlay.value || '').trim()
    if (txt) {
        const bb = textOverlay._mm
        shapes.push({
            type: 'textbox',
            data: { ...bb, text: txt, align: textAlign.value },
            stroke: stroke.value, color: strokeColor.value, font: drawFont.value, fontSizePx: drawFontSizePx.value
        })
        pushUndo()
    }
    textOverlay.visible = false
    draw()
}

/** ======= Dibujo: render ======= */
function draw() {
    const el = canvas.value; if (!el) return
    const ctx = el.getContext('2d')
    const s = mmToPxScale()
    const dpr = window.devicePixelRatio || 1
    if (el.width !== canvasW * dpr || el.height !== canvasH * dpr) {
        el.width = canvasW * dpr; el.height = canvasH * dpr
        el.style.width = canvasW + 'px'; el.style.height = canvasH + 'px'
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

    // fondo
    ctx.clearRect(0, 0, canvasW, canvasH)
    ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, canvasW, canvasH)

    const { ox, oy } = origin()
    const boxPx = box.value * s

    // box
    ctx.strokeStyle = '#2b2e36'; ctx.lineWidth = 1.5
    ctx.strokeRect(ox, oy, boxPx, boxPx)

    // grid
    ctx.strokeStyle = '#eaecef'; ctx.lineWidth = 1
    for (let m = gridMm.value; m < box.value; m += gridMm.value) {
        const x = ox + m * s, y = oy + m * s
        ctx.beginPath(); ctx.moveTo(x, oy); ctx.lineTo(x, oy + boxPx); ctx.stroke()
        ctx.beginPath(); ctx.moveTo(ox, y); ctx.lineTo(ox + boxPx, y); ctx.stroke()
    }

    // margen
    if (margin.value > 0) {
        ctx.setLineDash([6, 6]); ctx.strokeStyle = '#cfd3dc'
        const m = margin.value * s
        ctx.strokeRect(ox + m, oy + m, boxPx - 2 * m, boxPx - 2 * m)
        ctx.setLineDash([])
    }

    // dibujar shapes (coords en mm, y “plotter” con origen inferior)
    for (const sh of shapes) {
        ctx.save()
        ctx.lineWidth = sh.stroke ?? stroke.value
        ctx.strokeStyle = sh.color ?? strokeColor.value
        ctx.fillStyle = 'transparent' // sin fill
        if (sh.type === 'path') {
            const pts = sh.data
            if (pts.length < 2) { ctx.restore(); continue }
            ctx.beginPath()
            const p0 = pts[0]
            ctx.moveTo(ox + p0.x * s, oy + (box.value - p0.y) * s)
            for (let i = 1; i < pts.length; i++) {
                const p = pts[i]
                ctx.lineTo(ox + p.x * s, oy + (box.value - p.y) * s)
            }
            ctx.stroke()
        } else if (sh.type === 'line') {
            const [a, b] = sh.data
            ctx.beginPath()
            ctx.moveTo(ox + a.x * s, oy + (box.value - a.y) * s)
            ctx.lineTo(ox + b.x * s, oy + (box.value - b.y) * s)
            ctx.stroke()
        } else if (sh.type === 'rect') {
            const { x, y, w, h } = sh.data
            const rx = ox + x * s, ry = oy + (box.value - (y + h)) * s
            ctx.strokeRect(rx, ry, w * s, h * s)
        } else if (sh.type === 'circle') {
            const { cx, cy, r } = sh.data
            ctx.beginPath()
            ctx.arc(ox + cx * s, oy + (box.value - cy) * s, r * s, 0, Math.PI * 2)
            ctx.stroke()
        } else if (sh.type === 'triangle') {
            const { ax, ay, bx, by, cx, cy } = sh.data
            ctx.beginPath()
            ctx.moveTo(ox + ax * s, oy + (box.value - ay) * s)
            ctx.lineTo(ox + bx * s, oy + (box.value - by) * s)
            ctx.lineTo(ox + cx * s, oy + (box.value - cy) * s)
            ctx.closePath(); ctx.stroke()
        } else if (sh.type === 'textbox') {
            const { x, y, w, h, text, align } = sh.data
            const rx = ox + x * s, ryTop = oy + (box.value - (y + h)) * s
            // dibujar caja guía suave
            ctx.setLineDash([4, 4]); ctx.strokeStyle = '#cfd3dc'; ctx.strokeRect(rx, ryTop, w * s, h * s); ctx.setLineDash([])
            // texto stroke
            ctx.font = `${sh.fontSizePx || drawFontSizePx.value}px ${sh.font || drawFont.value}`
            ctx.textBaseline = 'top'
            ctx.textAlign = align || 'left'
            const lines = wrapText(ctx, text, w * s)
            const lh = (sh.fontSizePx || drawFontSizePx.value) * 1.2
            let ypx = ryTop + 6
            let xpx = rx + 6
            if ((align || 'left') === 'center') xpx = rx + (w * s) / 2
            if ((align || 'left') === 'right') xpx = rx + (w * s) - 6
            ctx.lineWidth = sh.stroke ?? stroke.value
            ctx.strokeStyle = sh.color ?? strokeColor.value
            for (const line of lines) {
                if (align === 'justify' && line.trim().includes(' ') && line !== lines[lines.length - 1]) {
                    drawJustifiedStrokeText(ctx, line, rx + 6, ypx, w * s - 12)
                } else {
                    ctx.strokeText(line, xpx, ypx)
                }
                ypx += lh
                if (ypx > ryTop + h * s) break
            }
        }
        ctx.restore()
    }

    // ghost
    if (ghost) {
        ctx.save()
        ctx.setLineDash([6, 6]); ctx.strokeStyle = '#8b8d97'; ctx.lineWidth = 1
        const a = ghost.start, b = ghost.end
        if (ghost.type === 'line') {
            ctx.beginPath()
            ctx.moveTo(ox + a.x * s, oy + (box.value - a.y) * s)
            ctx.lineTo(ox + b.x * s, oy + (box.value - b.y) * s)
            ctx.stroke()
        } else if (ghost.type === 'rect') {
            const bb = boxFrom(a, b)
            const rx = ox + bb.x * s, ry = oy + (box.value - (bb.y + bb.h)) * s
            ctx.strokeRect(rx, ry, bb.w * s, bb.h * s)
        } else if (ghost.type === 'circle') {
            const r = distMm(a, b)
            ctx.beginPath()
            ctx.arc(ox + a.x * s, oy + (box.value - a.y) * s, r * s, 0, Math.PI * 2)
            ctx.stroke()
        } else if (ghost.type === 'triangle') {
            const bb = boxFrom(a, b)
            const t = triangleFromBox(bb)
            ctx.beginPath()
            ctx.moveTo(ox + t.ax * s, oy + (box.value - t.ay) * s)
            ctx.lineTo(ox + t.bx * s, oy + (box.value - t.by) * s)
            ctx.lineTo(ox + t.cx * s, oy + (box.value - t.cy) * s)
            ctx.closePath(); ctx.stroke()
        } else if (ghost.type === 'text') {
            const bb = boxFrom(a, b)
            const rx = ox + bb.x * s, ry = oy + (box.value - (bb.y + bb.h)) * s
            ctx.strokeRect(rx, ry, bb.w * s, bb.h * s)
        }
        ctx.restore()
    }
}

/** ======= Texto: helpers ======= */
function wrapText(ctx, text, maxWidth) {
    const words = text.split(/\s+/)
    const lines = []
    let line = ''
    for (const w of words) {
        const test = line ? (line + ' ' + w) : w
        if (ctx.measureText(test).width <= maxWidth) line = test
        else { if (line) lines.push(line); line = w }
    }
    if (line) lines.push(line)
    return lines
}
function drawJustifiedStrokeText(ctx, text, x, y, width) {
    const words = text.trim().split(/\s+/)
    if (words.length <= 1) { ctx.strokeText(text, x, y); return }
    const total = words.reduce((acc, w) => acc + ctx.measureText(w).width, 0)
    const gaps = words.length - 1
    const space = (width - total) / gaps
    let cur = x
    for (let i = 0; i < words.length; i++) {
        const w = words[i]
        ctx.strokeText(w, cur, y)
        cur += ctx.measureText(w).width + space
    }
}

/** ======= Plotter actions (UI) ======= */
function refreshPreview() { draw() }
function sendToPlotter() {
    alert('Enviar a plotter: UI lista.\nConecta aquí tu llamada al backend cuando quieras.')
}

/** ======= Undo/Redo/Clear ======= */
function undo() { restoreFrom(undoStack); draw() }
function redo() { restoreFrom(redoStack); draw() } // (si quieres, empuja undo antes)
function clearAll() { pushUndo(); shapes.length = 0; draw() }

/** ======= Mount & events ======= */
onMounted(async () => {
    await nextTick()
    const el = canvas.value
    el.addEventListener('mousedown', onDown)
    el.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    draw()
})
</script>

<style>
:root {
    --bg: #0b0c0f;
    --panel: #101114;
    --card: #171a20;
    --border: #2b2f39;
    --muted: #8b8d97;
    --text: #eef1f7;
    --accent: #0a84ff;
    --accent-2: #7aa7ff;
}

* {
    box-sizing: border-box
}

html,
body,
#app,
.app {
    height: 100%
}

body {
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: Inter, ui-sans-serif, system-ui
}

.app {
    display: flex;
    flex-direction: column
}

/* Topbar */
.topbar {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 14px;
    border-bottom: 1px solid var(--border);
    position: sticky;
    top: 0;
    z-index: 10;
    backdrop-filter: saturate(120%) blur(6px);
    background: rgba(16, 17, 20, 0.7)
}

.brand {
    display: flex;
    align-items: center;
    gap: 8px
}

.logo {
    font-size: 18px
}

.tabs {
    display: flex;
    gap: 6px
}

.tab {
    border: none;
    background: transparent;
    color: var(--muted);
    padding: 8px 12px;
    border-radius: 10px;
    cursor: pointer;
    position: relative
}

.tab.active {
    color: #fff;
    background: var(--card);
    border: 1px solid var(--border)
}

.tab.active::after {
    content: '';
    position: absolute;
    left: 10px;
    right: 10px;
    bottom: -8px;
    height: 3px;
    background: var(--accent);
    border-radius: 4px
}

.mode-pill {
    margin-left: 8px;
    padding: 6px 10px;
    border-radius: 999px;
    font-size: 12px;
    background: linear-gradient(90deg, var(--accent), var(--accent-2));
    color: #fff
}

.spacer {
    flex: 1
}

.btn {
    appearance: none;
    border: 1px solid var(--border);
    background: var(--card);
    color: #fff;
    padding: 8px 12px;
    border-radius: 10px;
    cursor: pointer
}

.btn.ghost {
    background: transparent
}

.btn.primary {
    background: var(--accent);
    border-color: transparent
}

.btn.danger {
    background: #cc2b2b;
    border-color: transparent
}

.btn:disabled {
    opacity: 0.5;
    cursor: not-allowed
}

/* Layout */
.layout {
    flex: 1;
    display: grid;
    grid-template-columns: 1fr 360px;
    gap: 16px;
    padding: 16px;
    overflow: hidden
}

.stage {
    min-height: 0;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    display: flex;
    flex-direction: column
}

.canvas-wrap {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 12px;
    overflow: hidden
}

canvas {
    background: #fff;
    border-radius: 12px;
    box-shadow: 0 0 0 1px var(--border) inset
}

.text-overlay {
    position: absolute;
    border: 2px dashed #0a84ff;
    outline: none;
    background: rgba(255, 255, 255, 0.85);
    color: #000;
    padding: 6px 8px;
    border-radius: 8px
}

.status {
    display: flex;
    justify-content: space-between;
    padding: 10px 12px;
    border-top: 1px solid var(--border);
    background: var(--card);
    border-radius: 0 0 16px 16px;
    color: var(--muted);
    font-size: 12px
}

/* Right panel */
.panel {
    min-height: 0;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    overflow: auto
}

.panel-title {
    margin: 0 0 6px 0;
    font-size: 16px
}

.tool-row {
    display: flex;
    gap: 8px;
    flex-wrap: wrap
}

.tool {
    min-width: 40px;
    height: 36px;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--card);
    color: #cfd3dc;
    cursor: pointer
}

.tool.active {
    background: var(--accent);
    color: #fff;
    border-color: transparent
}

.grid-3 {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 12px;
    align-items: end
}

.grid-2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    align-items: end
}

.row {
    display: flex;
    align-items: center;
    gap: 8px
}

.stack {
    display: flex;
    flex-direction: column;
    gap: 8px
}

label {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin-bottom: 4px
}

input,
select,
textarea {
    width: 100%;
    padding: 8px 10px;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--card);
    color: #fff
}

textarea {
    resize: vertical
}

.hint {
    font-size: 12px;
    color: var(--muted)
}

.muted {
    color: var(--muted);
    font-size: 13px
}

/* Plotter bar */
.plotterbar {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 10px 16px;
    background: rgba(16, 17, 20, 0.75);
    backdrop-filter: saturate(120%) blur(6px);
    border-top: 1px solid var(--border)
}

.dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #555;
    display: inline-block;
    margin-right: 6px
}

.dot.ok {
    background: #2ecc71
}

.left {
    display: flex;
    align-items: center;
    gap: 8px
}

.right {
    display: flex;
    gap: 8px
}

/* Drawer blanco */
.drawer {
    position: fixed;
    inset: 0;
    display: none;
    background: rgba(0, 0, 0, .35);
    backdrop-filter: saturate(120%) blur(2px)
}

.drawer.open {
    display: block
}

.drawer-panel.white {
    position: absolute;
    right: 0;
    top: 0;
    height: 100%;
    width: 440px;
    background: #fff;
    color: #101114;
    display: flex;
    flex-direction: column;
    box-shadow: -8px 0 30px rgba(0, 0, 0, .25);
    animation: slideIn .18s ease-out
}

.drawer-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 12px 14px;
    border-bottom: 1px solid #e5e7eb
}

.drawer-body {
    padding: 14px;
    overflow: auto;
    flex: 1
}

.drawer-footer {
    padding: 12px 14px;
    border-top: 1px solid #e5e7eb;
    display: flex;
    justify-content: flex-end
}

.drawer-panel.white input,
.drawer-panel.white select {
    background: #f8fafc;
    border: 1px solid #e5e7eb;
    color: #111;
    border-radius: 10px
}

.icon {
    appearance: none;
    border: none;
    background: transparent;
    color: #111;
    font-size: 18px;
    cursor: pointer
}

@keyframes slideIn {
    from {
        transform: translateX(8%);
        opacity: 0
    }

    to {
        transform: none;
        opacity: 1
    }
}

/* Responsive */
@media (max-width: 1040px) {
    .layout {
        grid-template-columns: 1fr;
        gap: 12px
    }

    .plotterbar {
        position: sticky
    }
}
</style>
