<template>
    <section class="stage">
        <div class="canvas-wrap" ref="wrap" :style="{ cursor: cursorStyle }">
            <canvas ref="canvas" :width="canvasW" :height="canvasH" />

            <!-- HUD -->
            <div class="canvas-hud">
                <template v-if="mode === 'mimic'">
                    <div><b>Pos</b>: {{ mimicPos.x.toFixed(1) }}×{{ mimicPos.y.toFixed(1) }} mm</div>
                    <div><b>Tecla</b>: {{ lastKey || '—' }}</div>
                    <div class="sep"></div>
                </template>
                <div><b>Work</b>: {{ workMm }} mm</div>
                <div><b>Margen</b>: {{ margin }} mm</div>
                <div><b>Feed</b>: {{ feed }} mm/min</div>
            </div>

            <!-- Overlay de texto (tipo Excel) -->
            <textarea v-if="textOverlay.visible && mode === 'dibujo'" ref="textInput" class="text-overlay"
                :style="textOverlayStyle" v-model="textOverlay.value" @keydown.enter.stop.prevent="commitText"
                @blur="commitText" placeholder="Escribe y Enter…" />
        </div>
    </section>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import { dist, boxFrom, triangleFromBox } from '../composables/geometry'

/* =================== Props & Emits =================== */
const props = defineProps({
    mode: { type: String, default: 'dibujo' }, // dibujo | ia | mimic
    shapes: { type: Array, default: () => [] },

    port: { type: String, default: "" },
    baud: { type: Number, default: 115200 },

    // espacio real
    box: { type: Number, default: 65 },   // mm (placa)
    workMm: { type: Number, default: 35 }, // mm (área interna)
    margin: { type: Number, default: 0 }, // mm (clamp hacia adentro)
    steps: { type: Number, default: 8 },
    gridMm: { type: Number, default: 2 }, // preferencia de paso
    flipY: { type: Boolean, default: false },

    // velocidades (HUD)
    feed: { type: Number, default: 1200 },
    rapid: { type: Number, default: 3000 },

    // herramientas
    tool: { type: String, default: 'select' }, // select | free | line | rect | circle | triangle | text
    fontFamily: { type: String, default: 'NotoSansCJK-Regular' },
    fontSizeMm: { type: Number, default: 3 },  // tamaño en mm reales
    textAlign: { type: String, default: 'left' },
    snapGrid: { type: Boolean, default: true },
})

const emits = defineEmits(['add-shape', 'update-last-path', 'push-undo', 'mimic:update'])

/* =================== Canvas base =================== */
const canvas = ref(null)
const wrap = ref(null)
const canvasW = 782
const canvasH = 782
const LINE_MM = 0.5 // grosor físico fijo

/* =================== Escalas y rectángulos =================== */
function scale() { return Math.min(canvasW, canvasH) / props.box } // px/mm
function origin() { const bp = props.box * scale(); return { ox: (canvasW - bp) / 2, oy: (canvasH - bp) / 2 } }

const workRectMm = computed(() => {
    const pad = (props.box - props.workMm) / 2
    return { x: pad, y: pad, w: props.workMm, h: props.workMm }
})

// Área activa = workspace menos margen (si margin=0, es todo el workspace)
const activeRectMm = computed(() => {
    const wr = workRectMm.value
    const m = Math.max(0, Math.min(props.margin, Math.min(wr.w, wr.h) / 2))
    return { x: wr.x + m, y: wr.y + m, w: Math.max(0, wr.w - 2 * m), h: Math.max(0, wr.h - 2 * m) }
})

function rectPxFromMm(r) {
    const { ox, oy } = origin(), s = scale()
    return {
        x: ox + r.x * s,
        yTop: oy + (props.box - (r.y + r.h)) * s,
        w: r.w * s, h: r.h * s
    }
}
function workRectPx() { return rectPxFromMm(workRectMm.value) }
function activeRectPx() { return rectPxFromMm(activeRectMm.value) }

/* =================== Conversión coordenadas =================== */
function mmFromCanvasPx(px, py) {
    const { ox, oy } = origin(), s = scale()
    return { x: (px - ox) / s, y: props.box - ((py - oy) / s) }
}
function canvasPxFromMm(mmX, mmY) {
    const { ox, oy } = origin(), s = scale()
    return { x: ox + mmX * s, y: oy + (props.box - mmY) * s }
}

/* =================== Grid dentro del área activa =================== */
// paso auto: dentro [0.5, active.w/2]; cercano a gridMm pero ajustado para dividir exacto
function computeGridStepMm() {
    const inner = activeRectMm.value
    const min = 0.5
    let preferred = Math.max(min, Math.min(inner.w / 2, props.gridMm || min))
    let n = Math.max(1, Math.round(inner.w / preferred))
    return inner.w / n
}
function snapCoordToGridMm(val, start, step) {
    return props.snapGrid ? start + Math.round((val - start) / step) * step : val
}
function snapPointToGridMm(pt) {
    const ar = activeRectMm.value
    const step = computeGridStepMm()
    return {
        x: snapCoordToGridMm(pt.x, ar.x, step),
        y: snapCoordToGridMm(pt.y, ar.y, step),
    }
}

/* =================== Punteros y clamp =================== */
function clampToActiveMm(pt) {
    const r = activeRectMm.value
    return {
        x: Math.max(r.x, Math.min(r.x + r.w, pt.x)),
        y: Math.max(r.y, Math.min(r.y + r.h, pt.y)),
    }
}

function pointFromEventPx(e) {
    const rect = canvas.value.getBoundingClientRect()
    let x = e.clientX - rect.left
    let y = e.clientY - rect.top
    // clamp al área activa en PX
    const r = activeRectPx()
    x = Math.max(r.x, Math.min(r.x + r.w, x))
    y = Math.max(r.yTop, Math.min(r.yTop + r.h, y))
    return { x, y }
}
function pointFromEventMm(e, { snap = true } = {}) {
    const ppx = pointFromEventPx(e)
    let pm = mmFromCanvasPx(ppx.x, ppx.y)
    pm = clampToActiveMm(pm)
    if (snap) { pm = snapPointToGridMm(pm) }
    return pm
}

/* =================== Selección, hit-tests y drag =================== */
const selectedIdx = ref(-1)
const hoverIdx = ref(-1)
let isDrag = false, draggingSel = false
let startMm = null, startPx = null
let ghost = null
let dragStartMm = null
let shapeStart = null // copia de datos para mover

function hitTestAnyShapePx(e) {
    const p = pointFromEventPx(e)
    const s = scale()

    // probar de arriba hacia abajo (top-most primero)
    for (let i = props.shapes.length - 1; i >= 0; i--) {
        const sh = props.shapes[i]
        if (sh.type === 'textbox') {
            const { x, y, w, h } = sh.data
            const tl = canvasPxFromMm(x, y + h)
            if (p.x >= tl.x && p.x <= tl.x + w * s && p.y >= tl.y && p.y <= tl.y + h * s) return i
        } else if (sh.type === 'rect') {
            const { x, y, w, h } = sh.data
            const tl = canvasPxFromMm(x, y + h)
            if (p.x >= tl.x && p.x <= tl.x + w * s && p.y >= tl.y && p.y <= tl.y + h * s) return i
        } else if (sh.type === 'circle') {
            const { cx, cy, r } = sh.data
            const c = canvasPxFromMm(cx, cy)
            const dx = p.x - c.x, dy = p.y - c.y
            if (Math.hypot(dx, dy) <= r * s) return i
        } else if (sh.type === 'triangle') {
            const t = sh.data
            const A = canvasPxFromMm(t.ax, t.ay)
            const B = canvasPxFromMm(t.bx, t.by)
            const C = canvasPxFromMm(t.cx, t.cy)
            if (pointInTriangle(p, A, B, C)) return i
        } else if (sh.type === 'line' || sh.type === 'path') {
            const tol = 6 // px
            const pts = sh.type === 'line' ? sh.data : sh.data
            for (let j = 0; j < pts.length - 1; j++) {
                const a = canvasPxFromMm(pts[j].x, pts[j].y)
                const b = canvasPxFromMm(pts[j + 1].x, pts[j + 1].y)
                if (distToSegment(p, a, b) <= tol) return i
            }
        }
    }
    return -1
}
function pointInTriangle(p, A, B, C) {
    // barycentric
    const v0 = { x: C.x - A.x, y: C.y - A.y }
    const v1 = { x: B.x - A.x, y: B.y - A.y }
    const v2 = { x: p.x - A.x, y: p.y - A.y }
    const dot00 = v0.x * v0.x + v0.y * v0.y
    const dot01 = v0.x * v1.x + v0.y * v1.y
    const dot02 = v0.x * v2.x + v0.y * v2.y
    const dot11 = v1.x * v1.x + v1.y * v1.y
    const dot12 = v1.x * v2.x + v1.y * v2.y
    const invDen = 1 / (dot00 * dot11 - dot01 * dot01 || 1)
    const u = (dot11 * dot02 - dot01 * dot12) * invDen
    const v = (dot00 * dot12 - dot01 * dot02) * invDen
    return (u >= 0) && (v >= 0) && (u + v <= 1)
}
function distToSegment(p, a, b) {
    const vx = b.x - a.x, vy = b.y - a.y
    const wx = p.x - a.x, wy = p.y - a.y
    const c1 = vx * wx + vy * wy
    if (c1 <= 0) return Math.hypot(p.x - a.x, p.y - a.y)
    const c2 = vx * vx + vy * vy
    if (c2 <= c1) return Math.hypot(p.x - b.x, p.y - b.y)
    const t = c1 / c2
    const proj = { x: a.x + t * vx, y: a.y + t * vy }
    return Math.hypot(p.x - proj.x, p.y - proj.y)
}

/* =================== Cursors =================== */
const cursorStyle = ref('default')
function updateCursor(e) {
    if (props.mode !== 'dibujo') { cursorStyle.value = 'default'; return }
    if (props.tool === 'text') { cursorStyle.value = 'text'; return }
    if (['free', 'line', 'rect', 'circle', 'triangle'].includes(props.tool)) { cursorStyle.value = 'crosshair'; return }
    if (props.tool === 'select') {
        const i = hitTestAnyShapePx(e)
        hoverIdx.value = i
        cursorStyle.value = i !== -1 ? 'move' : 'default'
    }
}

/* =================== Eventos =================== */
function onDown(e) {
    if (props.mode !== 'dibujo') return

    if (props.tool === 'select') {
        const i = hitTestAnyShapePx(e)
        selectedIdx.value = i
        if (i !== -1) {
            isDrag = true
            draggingSel = true
            dragStartMm = pointFromEventMm(e, { snap: false })
            shapeStart = JSON.parse(JSON.stringify(props.shapes[i])) // copia profunda mínima
        }
        return
    }

    isDrag = true
    if (props.tool === 'text') {
        startPx = pointFromEventPx(e)
        startMm = mmFromCanvasPx(startPx.x, startPx.y)
        startMm = clampToActiveMm(startMm)
    } else {
        startMm = pointFromEventMm(e, { snap: true })
    }
    ghost = null

    if (props.tool === 'free') {
        emits('push-undo')
        emits('add-shape', { type: 'path', data: [startMm] })
    }
}

function onMove(e) {
    updateCursor(e)
    if (props.mode !== 'dibujo') return

    // drag de selección
    if (props.tool === 'select' && draggingSel && selectedIdx.value !== -1) {
        const now = pointFromEventMm(e, { snap: false })
        let dx = now.x - dragStartMm.x
        let dy = now.y - dragStartMm.y

        const ar = activeRectMm.value
        const sh = props.shapes[selectedIdx.value]

        // mover por tipo con clamp
        if (sh.type === 'textbox' || sh.type === 'rect') {
            const data = sh.data
            const base = shapeStart.data
            data.x = base.x + dx
            data.y = base.y + dy
            // clamp para que el bounding quede dentro
            data.x = Math.max(ar.x, Math.min(ar.x + ar.w - base.w, data.x))
            data.y = Math.max(ar.y, Math.min(ar.y + ar.h - base.h, data.y))
        } else if (sh.type === 'circle') {
            const d0 = shapeStart.data
            sh.data.cx = d0.cx + dx
            sh.data.cy = d0.cy + dy
            sh.data.cx = Math.max(ar.x, Math.min(ar.x + ar.w, d0.cx + dx))
            sh.data.cy = Math.max(ar.y, Math.min(ar.y + ar.h, d0.cy + dy))
        } else if (sh.type === 'triangle') {
            const t0 = shapeStart.data
            let cand = {
                ax: t0.ax + dx, ay: t0.ay + dy,
                bx: t0.bx + dx, by: t0.by + dy,
                cx: t0.cx + dx, cy: t0.cy + dy,
            }
            // clamp por bounding box
            const bb = {
                x: Math.min(cand.ax, cand.bx, cand.cx),
                y: Math.min(cand.ay, cand.by, cand.cy),
                w: Math.max(cand.ax, cand.bx, cand.cx) - Math.min(cand.ax, cand.bx, cand.cx),
                h: Math.max(cand.ay, cand.by, cand.cy) - Math.min(cand.ay, cand.by, cand.cy),
            }
            const fixDx = Math.min(0, ar.x - bb.x) + Math.max(0, (ar.x + ar.w) - (bb.x + bb.w))
            const fixDy = Math.min(0, ar.y - bb.y) + Math.max(0, (ar.y + ar.h) - (bb.y + bb.h))
            cand.ax += fixDx; cand.bx += fixDx; cand.cx += fixDx
            cand.ay += fixDy; cand.by += fixDy; cand.cy += fixDy
            sh.data = cand
        } else if (sh.type === 'line' || sh.type === 'path') {
            const pts0 = shapeStart.data
            const moved = pts0.map(p => ({ x: p.x + dx, y: p.y + dy }))
            // clamp por bounding
            const xs = moved.map(p => p.x), ys = moved.map(p => p.y)
            const bb = { x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys) }
            const fixDx = Math.min(0, ar.x - bb.x) + Math.max(0, (ar.x + ar.w) - (bb.x + bb.w))
            const fixDy = Math.min(0, ar.y - bb.y) + Math.max(0, (ar.y + ar.h) - (bb.y + bb.h))
            sh.data = moved.map(p => ({ x: p.x + fixDx, y: p.y + fixDy }))
        }

        draw(); return
    }

    if (!isDrag) return

    if (props.tool === 'free') {
        const p = pointFromEventMm(e, { snap: true })
        emits('update-last-path', p)
        draw(); return
    }

    if (props.tool === 'text') {
        const p2px = pointFromEventPx(e)
        ghost = { type: 'text', startPx, endPx: p2px }
    } else if (props.tool === 'circle') {
        // radio usando puntero RAW (sin clamp), para poder crecer más allá
        const raw = pointFromEventMmRaw(e)
        ghost = { type: 'circle', start: startMm, end: raw }
    } else if (props.tool === 'triangle') {
        // usamos el drag actual para orientar la punta
        const p2 = pointFromEventMm(e, { snap: true })
        ghost = { type: 'triangle', start: startMm, end: p2 }
    } else {
        const p2 = pointFromEventMm(e, { snap: true })
        ghost = { type: props.tool, start: startMm, end: p2 }
    }

    draw()
}

function onUp(e) {
    if (props.mode !== 'dibujo') return

    if (props.tool === 'select') {
        isDrag = false; draggingSel = false; dragStartMm = null; shapeStart = null
        draw(); return
    }

    isDrag = false
    if (props.tool === 'free') { draw(); return }
    if (!startMm) { ghost = null; return }
    emits('push-undo')

    if (props.tool === 'text') {
        const endPx = pointFromEventPx(e)
        const x1 = Math.min(startPx.x, endPx.x)
        const y1 = Math.min(startPx.y, endPx.y)
        const wPx = Math.max(20, Math.abs(endPx.x - startPx.x))
        const hPx = Math.max(24, Math.abs(endPx.y - startPx.y))

        const mmTL = mmFromCanvasPx(x1, y1)
        const mmBR = mmFromCanvasPx(x1 + wPx, y1 + hPx)
        let bbMm = { x: mmTL.x, y: mmBR.y, w: (mmBR.x - mmTL.x), h: (mmTL.y - mmBR.y) }
        // clamp del bounding al área activa
        const ar = activeRectMm.value
        bbMm.x = Math.max(ar.x, Math.min(ar.x + ar.w - bbMm.w, bbMm.x))
        bbMm.y = Math.max(ar.y, Math.min(ar.y + ar.h - bbMm.h, bbMm.y))

        showTextOverlayPx({ xPx: x1, yPx: y1, wPx, hPx, mm: bbMm })
    } else {
        const a = startMm
        const b = pointFromEventMm(e, { snap: true })
        if (props.tool === 'line') emits('add-shape', { type: 'line', data: [a, b] })
        else if (props.tool === 'rect') emits('add-shape', { type: 'rect', data: boxFrom(a, b) })
        else if (props.tool === 'circle') {
            const raw = pointFromEventMmRaw(e)
            emits('add-shape', { type: 'circle', data: { cx: a.x, cy: a.y, r: dist(a, raw) } })
        }
        else if (props.tool === 'triangle') {
            emits('add-shape', { type: 'triangle', data: orientedTriangleFromDrag(a, b) })
        }
    }
    ghost = null; startMm = null; startPx = null
    draw()
}

function onDblClick(e) {
    if (props.mode !== 'dibujo' || props.tool !== 'select') return
    const i = hitTestAnyShapePx(e)
    if (i === -1) return
    const sh = props.shapes[i]
    if (sh.type !== 'textbox') return
    selectedIdx.value = i
    const s = scale()
    const tl = canvasPxFromMm(sh.data.x, sh.data.y + sh.data.h)
    showTextOverlayPx({
        xPx: tl.x, yPx: tl.y,
        wPx: sh.data.w * s,
        hPx: sh.data.h * s,
        mm: { ...sh.data },
        _editingIndex: i,
        _initialText: sh.data.text
    })
}

/* =================== Texto overlay =================== */
const textOverlay = reactive({
    visible: false, value: '',
    xPx: 0, yPx: 0, wPx: 0, hPx: 0,
    _mm: null,
    _editingIndex: null
})
const textInput = ref(null)

const textOverlayStyle = computed(() => {
    if (!textOverlay.visible) return {}
    return {
        left: textOverlay.xPx + 'px',
        top: textOverlay.yPx + 'px',
        width: textOverlay.wPx + 'px',
        height: textOverlay.hPx + 'px',
        fontFamily: 'ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto',
        fontSize: '14px',             // pequeño y estándar (no escala con mm)
        lineHeight: '1.3',
        textAlign: 'left',
        display: 'block',
    }
})

function showTextOverlayPx({ xPx, yPx, wPx, hPx, mm, _editingIndex = null, _initialText = '' }) {
    textOverlay.xPx = xPx; textOverlay.yPx = yPx
    textOverlay.wPx = wPx; textOverlay.hPx = hPx
    textOverlay._mm = mm
    textOverlay._editingIndex = _editingIndex
    textOverlay.value = _initialText
    textOverlay.visible = true
    nextTick(() => textInput.value?.focus())
}

function commitText() {
    if (!textOverlay.visible) return
    const txt = (textOverlay.value || '').trim()
    const payload = {
        type: 'textbox',
        data: { ...textOverlay._mm, text: txt, align: props.textAlign },
        font: props.fontFamily,
        fontSizeMm: props.fontSizeMm
    }
    if (textOverlay._editingIndex != null) {
        if (txt) {
            const sh = props.shapes[textOverlay._editingIndex]
            sh.data = payload.data
            sh.font = payload.font
            sh.fontSizeMm = payload.fontSizeMm
        } else {
            props.shapes.splice(textOverlay._editingIndex, 1)
            selectedIdx.value = -1
        }
    } else {
        if (txt) emits('add-shape', payload)
    }

    textOverlay.visible = false
    textOverlay._editingIndex = null
    draw()
}
/* ==== WS ==== */
function wsUrl() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    return `${proto}://${location.hostname}:8000/ws/mimic`
}
function wsSend(obj) { try { ws.value?.readyState === 1 && ws.value.send(JSON.stringify(obj)) } catch { } }

function connectWS() {
    console.log('Conectando a WebSocket:', wsUrl())
    if (!props.port) return
    const s = new WebSocket(wsUrl())
    ws.value = s
    s.onopen = () => {
        wsReady.value = true
        wsSend({ t: 'hello', port: props.port, baud: props.baud, feed: props.feed, rapid: props.rapid })
    }
    s.onclose = () => { wsReady.value = false; ws.value = null }
    s.onerror = () => { wsReady.value = false }
    s.onmessage = (ev) => {
        // opcional: manejar acks / errores
        // console.log('WS:', ev.data)
    }
}

/* =================== Mimic =================== */
const penDown = ref(false)
const ws = ref(null)
const wsReady = ref(false)
const mimicPos = reactive({ x: 0, y: 0 })
const lastKey = ref('')
function clampMimicToActive() {
    const r = activeRectMm.value
    mimicPos.x = Math.max(r.x, Math.min(r.x + r.w, mimicPos.x))
    mimicPos.y = Math.max(r.y, Math.min(r.y + r.h, mimicPos.y))
}
function onKey(e) {
    if (props.mode !== 'mimic') return
    const step = computeGridStepMm()
    let moved = false
    if (['ArrowLeft', 'ArrowUp', 'ArrowRight', 'ArrowDown', ' '].includes(e.key)) e.preventDefault()
    switch (e.key) {
        case 'ArrowLeft': mimicPos.x -= step; moved = true; break
        case 'ArrowRight': mimicPos.x += step; moved = true; break
        case 'ArrowUp': mimicPos.y += step; moved = true; break
        case 'ArrowDown': mimicPos.y -= step; moved = true; break
        case ' ':
            penDown.value = !penDown.value
            wsSend({ t: 'pen', down: penDown.value })
            break
        case 'h': case 'H':
            wsSend({ t: 'home' })
            break
    }
    if (moved) {
        clampMimicToActive()
        console.log(`{ t: 'move', x: ${mimicPos.x}, y: ${mimicPos.y} }`)
        wsSend({ t: 'move', x: mimicPos.x, y: mimicPos.y })
        //draw()
    }
    clampMimicToActive()
    lastKey.value = e.key === ' ' ? 'Space' : e.key
    emits('mimic:update', { ...mimicPos, key: lastKey.value })
    draw()
}

/* =================== Render =================== */
function draw() {
    const el = canvas.value; if (!el) return
    const ctx = el.getContext('2d')
    const s = scale()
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
    const boxPx = props.box * s

    // caja exterior
    ctx.strokeStyle = '#2b2e36'; ctx.lineWidth = 1.5
    ctx.strokeRect(ox, oy, boxPx, boxPx)

    // workspace (borde sutil)
    const wrPx = workRectPx()
    ctx.strokeStyle = '#bfc5d1'; ctx.lineWidth = 1
    ctx.strokeRect(wrPx.x, wrPx.yTop, wrPx.w, wrPx.h)

    // grid SOLO en área activa
    const ar = activeRectMm.value
    const arPx = activeRectPx()
    const step = computeGridStepMm()
    ctx.strokeStyle = '#eaecef'; ctx.lineWidth = 1
    for (let m = ar.x; m <= ar.x + ar.w + 1e-9; m += step) {
        const top = canvasPxFromMm(m, ar.y + ar.h)
        const bot = canvasPxFromMm(m, ar.y)
        ctx.beginPath(); ctx.moveTo(top.x, top.y); ctx.lineTo(bot.x, bot.y); ctx.stroke()
    }
    for (let m = ar.y; m <= ar.y + ar.h + 1e-9; m += step) {
        const left = canvasPxFromMm(ar.x, m)
        const right = canvasPxFromMm(ar.x + ar.w, m)
        ctx.beginPath(); ctx.moveTo(left.x, left.y); ctx.lineTo(right.x, right.y); ctx.stroke()
    }

    // margen visual (punta punteada) – delimita el área NO utilizable
    if (props.margin > 0) {
        ctx.setLineDash([6, 6]); ctx.strokeStyle = '#cfd3dc'; ctx.lineWidth = 1
        ctx.strokeRect(arPx.x, arPx.yTop, arPx.w, arPx.h)
        ctx.setLineDash([])
    }

    // === DIBUJOS (CLIPPED AL ÁREA ACTIVA) ===
    const arPxForClip = activeRectPx()
    ctx.save()
    ctx.beginPath()
    ctx.rect(arPxForClip.x, arPxForClip.yTop, arPxForClip.w, arPxForClip.h)
    ctx.clip()

    const linePx = LINE_MM * s
    for (const [i, sh] of props.shapes.entries()) {
        ctx.save()
        ctx.strokeStyle = '#000'
        ctx.fillStyle = 'transparent'
        ctx.lineWidth = linePx

        if (sh.type === 'path') {
            const pts = sh.data; if (pts.length < 2) { ctx.restore(); continue }
            ctx.beginPath()
            const p0 = canvasPxFromMm(pts[0].x, pts[0].y)
            ctx.moveTo(p0.x, p0.y)
            for (let j = 1; j < pts.length; j++) {
                const p = canvasPxFromMm(pts[j].x, pts[j].y)
                ctx.lineTo(p.x, p.y)
            }
            ctx.stroke()
        }
        else if (sh.type === 'line') {
            const [a, b] = sh.data
            const ap = canvasPxFromMm(a.x, a.y), bp = canvasPxFromMm(b.x, b.y)
            ctx.beginPath(); ctx.moveTo(ap.x, ap.y); ctx.lineTo(bp.x, bp.y); ctx.stroke()
        }
        else if (sh.type === 'rect') {
            const { x, y, w, h } = sh.data
            const tl = canvasPxFromMm(x, y + h)
            ctx.strokeRect(tl.x, tl.y, w * s, h * s)
        }
        else if (sh.type === 'circle') {
            const { cx, cy, r } = sh.data
            const cpx = canvasPxFromMm(cx, cy)
            ctx.beginPath(); ctx.arc(cpx.x, cpx.y, r * s, 0, Math.PI * 2); ctx.stroke()
        }
        else if (sh.type === 'triangle') {
            const t = sh.data
            const a = canvasPxFromMm(t.ax, t.ay), b = canvasPxFromMm(t.bx, t.by), c = canvasPxFromMm(t.cx, t.cy)
            ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.lineTo(c.x, c.y); ctx.closePath(); ctx.stroke()
        }
        else if (sh.type === 'textbox') {
            const { x, y, w, h, text, align } = sh.data
            const tl = canvasPxFromMm(x, y + h)
            // guía (selección)
            if (i === selectedIdx.value) {
                ctx.setLineDash([4, 4]); ctx.strokeStyle = '#0a84ff'; ctx.lineWidth = 1
            } else {
                ctx.setLineDash([4, 4]); ctx.strokeStyle = '#cfd3dc'; ctx.lineWidth = 1
            }
            ctx.strokeRect(tl.x, tl.y, w * s, h * s)
            ctx.setLineDash([])

            const px = Math.max(10, Math.round((sh.fontSizeMm || props.fontSizeMm) * s))
            ctx.font = `${px}px ${sh.font || props.fontFamily}, ui-sans-serif`
            ctx.textBaseline = 'top'
            ctx.textAlign = align || 'left'
            ctx.lineWidth = linePx
            ctx.strokeStyle = '#000'
            const pad = 6
            const lines = wrapText(ctx, text, w * s - 2 * pad)
            const lh = px * 1.2
            let ypx = tl.y + pad
            let xpx = tl.x + pad
            if ((align || 'left') === 'center') xpx = tl.x + (w * s) / 2
            if ((align || 'left') === 'right') xpx = tl.x + (w * s) - pad
            for (const line of lines) {
                ctx.strokeText(line, xpx, ypx)
                ypx += lh
                if (ypx > tl.y + h * s) break
            }
        }

        ctx.restore()
    }
    ctx.restore() // fin clip shapes


    // Ghost (preview)
    const arPxClipG = activeRectPx()
    ctx.save()
    ctx.beginPath()
    ctx.rect(arPxClipG.x, arPxClipG.yTop, arPxClipG.w, arPxClipG.h)
    ctx.clip()

    if (ghost) {
        ctx.setLineDash([6, 6]); ctx.strokeStyle = '#8b8d97'; ctx.lineWidth = 1
        if (ghost.type === 'text') {
            const x1 = Math.min(ghost.startPx.x, ghost.endPx.x)
            const y1 = Math.min(ghost.startPx.y, ghost.endPx.y)
            const w = Math.abs(ghost.endPx.x - ghost.startPx.x)
            const h = Math.abs(ghost.endPx.y - ghost.startPx.y)
            ctx.strokeRect(x1, y1, w, h)
        } else if (ghost.type === 'line') {
            const ap = canvasPxFromMm(ghost.start.x, ghost.start.y)
            const bp = canvasPxFromMm(ghost.end.x, ghost.end.y)
            ctx.beginPath(); ctx.moveTo(ap.x, ap.y); ctx.lineTo(bp.x, bp.y); ctx.stroke()
        } else if (ghost.type === 'rect') {
            const bb = boxFrom(ghost.start, ghost.end)
            const tl = canvasPxFromMm(bb.x, bb.y + bb.h)
            const s = scale()
            ctx.strokeRect(tl.x, tl.y, bb.w * s, bb.h * s)
        } else if (ghost.type === 'circle') {
            const ap = canvasPxFromMm(ghost.start.x, ghost.start.y)
            const s = scale()
            const r = dist(ghost.start, ghost.end) * s
            ctx.beginPath(); ctx.arc(ap.x, ap.y, r, 0, Math.PI * 2); ctx.stroke()
        } else if (ghost.type === 'triangle') {
            const t = orientedTriangleFromDrag(ghost.start, ghost.end)
            const A = canvasPxFromMm(t.ax, t.ay)
            const B = canvasPxFromMm(t.bx, t.by)
            const C = canvasPxFromMm(t.cx, t.cy)
            ctx.beginPath(); ctx.moveTo(A.x, A.y); ctx.lineTo(B.x, B.y); ctx.lineTo(C.x, C.y); ctx.closePath(); ctx.stroke()
        }
    }
    ctx.restore()

    // Mimic cursor
    if (props.mode === 'mimic') {
        ctx.save()
        const p = canvasPxFromMm(mimicPos.x, mimicPos.y)
        ctx.fillStyle = '#000'
        ctx.beginPath(); ctx.arc(p.x, p.y, 4, 0, Math.PI * 2); ctx.fill()
        ctx.restore()
    }
}

function wrapText(ctx, text, maxWidth) {
    const words = (text || '').split(/\s+/); const lines = []; let line = ''
    for (const w of words) {
        const test = line ? line + ' ' + w : w
        if (ctx.measureText(test).width <= maxWidth) line = test
        else { if (line) lines.push(line); line = w }
    }
    if (line) lines.push(line)
    return lines
}

/* =================== Ciclo =================== */
function bind() {
    const el = canvas.value
    el.addEventListener('mousedown', onDown)
    el.addEventListener('mousemove', onMove)
    el.addEventListener('dblclick', onDblClick)
    window.addEventListener('mouseup', onUp)
    window.addEventListener('keydown', onKey, { passive: false })
}
function unbind() {
    const el = canvas.value
    if (!el) return
    el.removeEventListener('mousedown', onDown)
    el.removeEventListener('mousemove', onMove)
    el.removeEventListener('dblclick', onDblClick)
    window.removeEventListener('mouseup', onUp)
    window.removeEventListener('keydown', onKey)
}
function orientedTriangleFromDrag(a, b) {
    const bb = boxFrom(a, b)
    const apexDown = b.y >= a.y
    if (apexDown) {
        // punta abajo
        return {
            ax: bb.x + bb.w / 2, ay: bb.y + bb.h,
            bx: bb.x, by: bb.y,
            cx: bb.x + bb.w, cy: bb.y,
        }
    } else {
        // punta arriba
        return {
            ax: bb.x + bb.w / 2, ay: bb.y,
            bx: bb.x, by: bb.y + bb.h,
            cx: bb.x + bb.w, cy: bb.y + bb.h,
        }
    }
}
function pointFromEventPxRaw(e) {
    const rect = canvas.value.getBoundingClientRect()
    return { x: e.clientX - rect.left, y: e.clientY - rect.top }
}
function pointFromEventMmRaw(e) {
    const p = pointFromEventPxRaw(e)
    return mmFromCanvasPx(p.x, p.y)
}

onMounted(() => {
    connectWS();
    bind(); draw()
    if (document.fonts?.ready) { document.fonts.ready.then(draw) }
    document.addEventListener('fonts:ready', draw) // del loader
})
onBeforeUnmount(() => {
    try { ws.value?.close() } catch { }
    unbind()
    document.removeEventListener('fonts:ready', draw)
})

watch(
    () => [props.shapes, props.box, props.workMm, props.margin, props.gridMm, props.flipY, props.fontFamily, props.fontSizeMm, props.textAlign, props.mode, props.snapGrid],
    draw,
    { deep: true }
)
</script>

<style scoped>
.stage {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    min-height: 0;
}

.canvas-wrap {
    position: relative;
    flex: 1;
    display: flex;
    align-items: flex-start;
    justify-content: center;
    padding: 0;
    overflow: hidden;
}

canvas {
    background: #fff;
    border-radius: 12px;
    box-shadow: 0 0 0 1px var(--border) inset;
}

.canvas-hud {
    position: absolute;
    left: 12px;
    top: 12px;
    background: rgba(255, 255, 255, .92);
    color: #111;
    border: 1px solid #e5e7eb;
    border-radius: 10px;
    padding: 8px 10px;
    font-size: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    align-items: flex-start;
    flex-wrap: wrap;
}

.canvas-hud .sep {
    width: 1px;
    height: 14px;
    background: #e5e7eb
}

/* Editor tipo Excel: pequeño, estándar y claro */
.text-overlay {
    position: absolute;
    border: 2px dashed #0a84ff;
    background: rgba(255, 255, 255, 0.96);
    color: #000;
    outline: none;
    border-radius: 6px;
    padding: 4px 6px;
    resize: none;
    font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto;
    font-size: 14px;
    line-height: 1.3;
}
</style>
