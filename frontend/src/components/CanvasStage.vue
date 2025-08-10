<template>
    <section class="stage">
        <div class="canvas-wrap" ref="wrap">
            <canvas ref="canvas" :width="canvasW" :height="canvasH" />

            <!-- HUD en canvas (todos los modos) -->
            <div class="canvas-hud">
                <template v-if="mode === 'mimic'">
                    <div><b>Pos</b>: {{ mimicPos.x.toFixed(1) }}×{{ mimicPos.y.toFixed(1) }} mm</div>
                    <div><b>Tecla</b>: {{ lastKey || '—' }}</div>
                    <div class="sep"></div>
                </template>
                <!-- <div><b>Box</b>: {{ box }} mm</div> -->
                <div><b>Work</b>: {{ workMm }} mm</div>
                <div><b>Margen</b>: {{ margin }} mm</div>
                <div><b>Feed</b>: {{ feed }} mm/min</div>
            </div>

            <!-- overlay de texto (solo en dibujo) -->
            <input v-if="textOverlay.visible && mode === 'dibujo'" ref="textInput" class="text-overlay"
                :style="textOverlayStyle" v-model="textOverlay.value" @keydown.enter.stop.prevent="commitText"
                @blur="commitText" placeholder="Escribe y Enter…" />
        </div>
    </section>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import { dist, boxFrom, triangleFromBox } from '../composables/geometry'

const props = defineProps({
    mode: { type: String, default: 'dibujo' }, // dibujo | ia | mimic
    shapes: { type: Array, default: () => [] },

    // dimensiones y guías
    box: { type: Number, default: 65 }, // mm (fijo: 65 mm)
    workMm: { type: Number, default: 35 }, // mm (área interna)
    margin: { type: Number, default: 5 },
    steps: { type: Number, default: 8 },
    gridMm: { type: Number, default: 5 },
    flipY: { type: Boolean, default: false },

    // velocidades (HUD)
    feed: { type: Number, default: 1200 },
    rapid: { type: Number, default: 3000 },

    // herramientas
    tool: { type: String, default: 'select' }, // select | free | line | rect | circle | triangle | text
    fontFamily: { type: String, default: 'NotoSansCJK-Regular' },
    fontSizePx: { type: Number, default: 28 },
    textAlign: { type: String, default: 'left' },
    snapGrid: { type: Boolean, default: true },
})

const emits = defineEmits(['add-shape', 'update-last-path', 'push-undo', 'mimic:update'])

const canvas = ref(null)
const wrap = ref(null)
const canvasW = 782
const canvasH = 782

const LINE_MM = 0.5 // grosor físico fijo

/* ================= Escalas y rectángulos ================= */
function scale() { return Math.min(canvasW, canvasH) / props.box } // px/mm
function origin() { const bp = props.box * scale(); return { ox: (canvasW - bp) / 2, oy: (canvasH - bp) / 2 } }

const workRectMm = computed(() => {
    const pad = (props.box - props.workMm) / 2
    return { x: pad, y: pad, w: props.workMm, h: props.workMm }
})
function clampToWorkMm(pt) {
    const r = workRectMm.value
    return {
        x: Math.max(r.x, Math.min(r.x + r.w, pt.x)),
        y: Math.max(r.y, Math.min(r.y + r.h, pt.y)),
    }
}
function workRectPx() {
    const { ox, oy } = origin(), s = scale(), r = workRectMm.value
    return {
        x: ox + r.x * s,
        yTop: oy + (props.box - (r.y + r.h)) * s,
        w: r.w * s,
        h: r.h * s
    }
}

/* ================= Conversión de coordenadas ================= */
function mmFromCanvasPx(px, py) { // px -> mm (coords plotter, origen abajo)
    const { ox, oy } = origin(), s = scale()
    const mmx = (px - ox) / s
    const mmy = props.box - ((py - oy) / s)
    return { x: mmx, y: mmy }
}
function canvasPxFromMm(mmX, mmY) { // mm -> px (y hacia abajo)
    const { ox, oy } = origin(), s = scale()
    const px = ox + mmX * s
    const py = oy + (props.box - mmY) * s
    return { x: px, y: py }
}

/* ================= Apuntadores de interacción ================= */
let isDrag = false, startMm = null, startPx = null
let ghost = null // {type,start,end} mm | {type:'text', startPx:{x,y}, endPx:{x,y}}

function pointFromEventPx(e) {
    const rect = canvas.value.getBoundingClientRect()
    let x = e.clientX - rect.left
    let y = e.clientY - rect.top
    // clamp al workRect en PX
    const r = workRectPx()
    x = Math.max(r.x, Math.min(r.x + r.w, x))
    y = Math.max(r.yTop, Math.min(r.yTop + r.h, y))
    return { x, y }
}

function pointFromEventMm(e, { snap = true } = {}) {
    // deriva de px, pero vuelve a mm y clamp a workRect en MM
    const ppx = pointFromEventPx(e)
    let pm = mmFromCanvasPx(ppx.x, ppx.y)
    if (snap) {
        pm = {
            x: props.snapGrid ? Math.round(pm.x / props.gridMm) * props.gridMm : pm.x,
            y: props.snapGrid ? Math.round(pm.y / props.gridMm) * props.gridMm : pm.y,
        }
    }
    return clampToWorkMm(pm)
}

/* ================= Eventos de mouse/teclado ================= */
function onDown(e) {
    if (props.mode !== 'dibujo') return
    isDrag = true
    if (props.tool === 'text') {
        startPx = pointFromEventPx(e)         // texto: bloqueamos a píxeles exactos
        startMm = mmFromCanvasPx(startPx.x, startPx.y)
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
    if (props.mode !== 'dibujo' || !isDrag) return
    if (props.tool === 'free') {
        const p = pointFromEventMm(e, { snap: true })
        emits('update-last-path', p)
        draw(); return
    }

    if (props.tool === 'text') {
        const p2px = pointFromEventPx(e)
        ghost = { type: 'text', startPx, endPx: p2px } // ghost en PX
    } else {
        const p2 = pointFromEventMm(e, { snap: true })
        ghost = { type: props.tool, start: startMm, end: p2 } // ghost en MM
    }
    draw()
}

function onUp(e) {
    if (props.mode !== 'dibujo') return
    isDrag = false

    if (props.tool === 'free') { draw(); return }
    if (!startMm) { ghost = null; return }
    emits('push-undo')

    if (props.tool === 'text') {
        // overlay EXACTO en píxeles del drag
        const endPx = pointFromEventPx(e)
        const x1 = Math.min(startPx.x, endPx.x)
        const y1 = Math.min(startPx.y, endPx.y)
        const w = Math.max(20, Math.abs(endPx.x - startPx.x))
        const h = Math.max(24, Math.abs(endPx.y - startPx.y))

        // mm para commit (cuando se confirme)
        const mmTopLeft = mmFromCanvasPx(x1, y1)
        const mmBR = mmFromCanvasPx(x1 + w, y1 + h)
        const bbMm = { x: mmTopLeft.x, y: mmBR.y, w: (mmBR.x - mmTopLeft.x), h: (mmTopLeft.y - mmBR.y) }

        showTextOverlayPx({ xPx: x1, yPx: y1, wPx: w, hPx: h, mm: bbMm })
    } else {
        const a = startMm
        const b = pointFromEventMm(e, { snap: true })
        if (props.tool === 'line') emits('add-shape', { type: 'line', data: [a, b] })
        else if (props.tool === 'rect') emits('add-shape', { type: 'rect', data: boxFrom(a, b) })
        else if (props.tool === 'circle') emits('add-shape', { type: 'circle', data: { cx: a.x, cy: a.y, r: dist(a, b) } })
        else if (props.tool === 'triangle') emits('add-shape', { type: 'triangle', data: triangleFromBox(boxFrom(a, b)) })
    }
    ghost = null; startMm = null; startPx = null
    draw()
}

/* ================= Texto overlay (bloqueado a PX) ================= */
const textOverlay = reactive({ visible: false, value: '', xPx: 0, yPx: 0, wPx: 0, hPx: 0, _mm: null })
const textInput = ref(null)

const textOverlayStyle = computed(() => textOverlay.visible ? {
    left: textOverlay.xPx + 'px', top: textOverlay.yPx + 'px',
    width: textOverlay.wPx + 'px', height: textOverlay.hPx + 'px',
    fontFamily: props.fontFamily, fontSize: props.fontSizePx + 'px', textAlign: props.textAlign
} : {})

function showTextOverlayPx({ xPx, yPx, wPx, hPx, mm }) {
    textOverlay.xPx = xPx; textOverlay.yPx = yPx
    textOverlay.wPx = wPx; textOverlay.hPx = hPx
    textOverlay._mm = mm
    textOverlay.value = ''
    textOverlay.visible = true
    nextTick(() => textInput.value?.focus())
}

function commitText() {
    if (!textOverlay.visible) return
    const txt = (textOverlay.value || '').trim()
    if (txt) {
        emits('add-shape', {
            type: 'textbox',
            data: { ...textOverlay._mm, text: txt, align: props.textAlign },
            font: props.fontFamily, fontSizePx: props.fontSizePx
        })
    }
    textOverlay.visible = false
    draw()
}

/* ================= Mimic ================= */
const mimicPos = reactive({ x: 0, y: 0 })
const lastKey = ref('')
function clampMimicToWork() {
    const r = workRectMm.value
    mimicPos.x = Math.max(r.x, Math.min(r.x + r.w, mimicPos.x))
    mimicPos.y = Math.max(r.y, Math.min(r.y + r.h, mimicPos.y))
}
function onKey(e) {
    if (props.mode !== 'mimic') return
    const step = 1 // mm
    if (['ArrowLeft', 'ArrowUp', 'ArrowRight', 'ArrowDown', ' '].includes(e.key)) e.preventDefault()
    switch (e.key) {
        case 'ArrowLeft': mimicPos.x -= step; break
        case 'ArrowRight': mimicPos.x += step; break
        case 'ArrowUp': mimicPos.y += step; break
        case 'ArrowDown': mimicPos.y -= step; break
        case ' ': /* marcador futuro */ break
    }
    clampMimicToWork()
    lastKey.value = e.key === ' ' ? 'Space' : e.key
    emits('mimic:update', { ...mimicPos, key: lastKey.value })
    draw()
}

/* ================= Render ================= */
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

    // grid general
    ctx.strokeStyle = '#eaecef'; ctx.lineWidth = 1
    for (let m = props.gridMm; m < props.box; m += props.gridMm) {
        const x = ox + m * s, y = oy + m * s
        ctx.beginPath(); ctx.moveTo(x, oy); ctx.lineTo(x, oy + boxPx); ctx.stroke()
        ctx.beginPath(); ctx.moveTo(ox, y); ctx.lineTo(ox + boxPx, y); ctx.stroke()
    }

    // margen (guía)
    if (props.margin > 0) {
        ctx.setLineDash([6, 6]); ctx.strokeStyle = '#cfd3dc'
        const m = (props.workMm + props.margin)* s
        ctx.strokeRect(ox + m, oy + m, boxPx - 2 * m, boxPx - 2 * m)
        ctx.setLineDash([])
    }

    // área de trabajo interna (35 mm) con puntos
    const wr = workRectMm.value
    const wrPx = workRectPx()
    // borde sutil
    ctx.strokeStyle = '#bfc5d1'; ctx.lineWidth = 1
    ctx.strokeRect(wrPx.x, wrPx.yTop, wrPx.w, wrPx.h)
    // puntos
    ctx.fillStyle = '#d7dbe5'
    const dotStepMm = 5
    const dotR = Math.max(1, Math.round(0.4 * s)) // radio visual mínimo
    for (let i = wr.x + dotStepMm; i < wr.x + wr.w; i += dotStepMm) {
        for (let j = wr.y + dotStepMm; j < wr.y + wr.h; j += dotStepMm) {
            const p = canvasPxFromMm(i, j)
            ctx.beginPath(); ctx.arc(p.x, p.y, dotR, 0, Math.PI * 2); ctx.fill()
        }
    }

    // trazo físico fijo
    const linePx = LINE_MM * s

    // dibujos (negro, sin fill)
    for (const sh of props.shapes) {
        ctx.save()
        ctx.strokeStyle = '#000'
        ctx.fillStyle = 'transparent'
        ctx.lineWidth = linePx

        if (sh.type === 'path') {
            const pts = sh.data
            if (pts.length < 2) { ctx.restore(); continue }
            ctx.beginPath()
            const p0 = pts[0]
            const p0px = canvasPxFromMm(p0.x, p0.y)
            ctx.moveTo(p0px.x, p0px.y)
            for (let i = 1; i < pts.length; i++) {
                const p = pts[i]; const ppx = canvasPxFromMm(p.x, p.y)
                ctx.lineTo(ppx.x, ppx.y)
            }
            ctx.stroke()
        } else if (sh.type === 'line') {
            const [a, b] = sh.data
            const ap = canvasPxFromMm(a.x, a.y), bp = canvasPxFromMm(b.x, b.y)
            ctx.beginPath(); ctx.moveTo(ap.x, ap.y); ctx.lineTo(bp.x, bp.y); ctx.stroke()
        } else if (sh.type === 'rect') {
            const { x, y, w, h } = sh.data
            const rx = wrPx.x + (x - wr.x) * s
            const ry = wrPx.yTop + (wr.h - h * s / s - (y - wr.y) * s) // mapeo directo; alternativa abajo
            const rpx = canvasPxFromMm(x, y + h) // top-left px
            ctx.strokeRect(rpx.x, rpx.y, w * s, h * s)
        } else if (sh.type === 'circle') {
            const { cx, cy, r } = sh.data
            const cpx = canvasPxFromMm(cx, cy)
            ctx.beginPath()
            ctx.arc(cpx.x, cpx.y, r * s, 0, Math.PI * 2)
            ctx.stroke()
        } else if (sh.type === 'triangle') {
            const t = sh.data
            const a = canvasPxFromMm(t.ax, t.ay), b = canvasPxFromMm(t.bx, t.by), c = canvasPxFromMm(t.cx, t.cy)
            ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.lineTo(c.x, c.y); ctx.closePath(); ctx.stroke()
        } else if (sh.type === 'textbox') {
            const { x, y, w, h, text, align } = sh.data
            const tl = canvasPxFromMm(x, y + h) // top-left
            // guía
            ctx.setLineDash([4, 4]); ctx.strokeStyle = '#cfd3dc'; ctx.lineWidth = 1; ctx.strokeRect(tl.x, tl.y, w * s, h * s); ctx.setLineDash([])
            // texto
            ctx.font = `${sh.fontSizePx || props.fontSizePx}px ${sh.font || props.fontFamily}, ui-sans-serif`
            ctx.textBaseline = 'top'
            ctx.textAlign = align || 'left'
            ctx.lineWidth = linePx
            ctx.strokeStyle = '#000'
            const lines = wrapText(ctx, text, w * s - 12)
            const lh = (sh.fontSizePx || props.fontSizePx) * 1.2
            let ypx = tl.y + 6
            let xpx = tl.x + 6
            if (align === 'center') xpx = tl.x + (w * s) / 2
            if (align === 'right') xpx = tl.x + (w * s) - 6
            for (const line of lines) {
                ctx.strokeText(line, xpx, ypx)
                ypx += lh
                if (ypx > tl.y + h * s) break
            }
        }
        ctx.restore()
    }

    // ghost
    if (ghost) {
        ctx.save()
        ctx.setLineDash([6, 6]); ctx.strokeStyle = '#8b8d97'; ctx.lineWidth = 1
        if (ghost.type === 'text') {
            const x1 = Math.min(ghost.startPx.x, ghost.endPx.x)
            const y1 = Math.min(ghost.startPx.y, ghost.endPx.y)
            const w = Math.abs(ghost.endPx.x - ghost.startPx.x)
            const h = Math.abs(ghost.endPx.y - ghost.startPx.y)
            ctx.strokeRect(x1, y1, w, h)
        } else {
            const a = ghost.start, b = ghost.end
            if (ghost.type === 'line') {
                const ap = canvasPxFromMm(a.x, a.y), bp = canvasPxFromMm(b.x, b.y)
                ctx.beginPath(); ctx.moveTo(ap.x, ap.y); ctx.lineTo(bp.x, bp.y); ctx.stroke()
            } else if (ghost.type === 'rect') {
                const bb = boxFrom(a, b); const tl = canvasPxFromMm(bb.x, bb.y + bb.h)
                ctx.strokeRect(tl.x, tl.y, bb.w * s, bb.h * s)
            } else if (ghost.type === 'circle') {
                const ap = canvasPxFromMm(a.x, a.y)
                ctx.beginPath(); ctx.arc(ap.x, ap.y, dist(a, b) * s, 0, Math.PI * 2); ctx.stroke()
            } else if (ghost.type === 'triangle') {
                const t = triangleFromBox(boxFrom(a, b))
                const A = canvasPxFromMm(t.ax, t.ay), B = canvasPxFromMm(t.bx, t.by), C = canvasPxFromMm(t.cx, t.cy)
                ctx.beginPath(); ctx.moveTo(A.x, A.y); ctx.lineTo(B.x, B.y); ctx.lineTo(C.x, C.y); ctx.closePath(); ctx.stroke()
            }
        }
        ctx.restore()
    }

    // Mimic cursor dentro del área de trabajo
    if (props.mode === 'mimic') {
        ctx.save()
        const p = canvasPxFromMm(mimicPos.x, mimicPos.y)
        ctx.fillStyle = '#000'
        ctx.beginPath(); ctx.arc(p.x, p.y, 4, 0, Math.PI * 2); ctx.fill()
        ctx.restore()
    }
}

function wrapText(ctx, text, maxWidth) {
    const words = text.split(/\s+/); const lines = []; let line = ''
    for (const w of words) {
        const test = line ? line + ' ' + w : w
        if (ctx.measureText(test).width <= maxWidth) line = test
        else { if (line) lines.push(line); line = w }
    }
    if (line) lines.push(line); return lines
}

/* ================= ciclo ================= */
function bind() {
    const el = canvas.value
    el.addEventListener('mousedown', onDown)
    el.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    window.addEventListener('keydown', onKey, { passive: false })
}
function unbind() {
    const el = canvas.value
    if (!el) return
    el.removeEventListener('mousedown', onDown)
    el.removeEventListener('mousemove', onMove)
    window.removeEventListener('mouseup', onUp)
    window.removeEventListener('keydown', onKey)
}

onMounted(() => { bind(); draw() })
onBeforeUnmount(() => unbind())
watch(() => [props.shapes, props.box, props.workMm, props.margin, props.gridMm, props.flipY, props.fontFamily, props.fontSizePx, props.textAlign, props.mode], draw, { deep: true })
</script>

<style scoped>
.stage {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    min-height: 0
}

.canvas-wrap {
    position: relative;
    flex: 1;
    display: flex;
    align-items: flex-start;
    justify-content: center;
    padding: 0;
    overflow: hidden
}

canvas {
    background: #fff;
    border-radius: 12px;
    box-shadow: 0 0 0 1px var(--border) inset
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

.text-overlay {
    position: absolute;
    border: 2px dashed #0a84ff;
    background: rgba(255, 255, 255, 0.9);
    color: #000;
    outline: none;
    border-radius: 8px;
    padding: 6px 8px
}
</style>
