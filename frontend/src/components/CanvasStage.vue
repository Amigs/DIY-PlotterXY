<template>
  <section class="stage">
    <div class="canvas-wrap" ref="wrap" :style="{ cursor: cursorStyle }">
      <canvas ref="canvas" :width="canvasW" :height="canvasH" />

      <!-- HUD -->
      <div class="canvas-hud">
        <template v-if="mode === 'mimic'">
          <div><b>Pos</b>: {{ mimicHud.pos.x.toFixed(1) }}×{{ mimicHud.pos.y.toFixed(1) }} mm</div>
          <div><b>Tecla</b>: {{ mimicHud.lastKey || '—' }}</div>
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

    <!-- Router por modo (no renderiza DOM visual, solo engancha lógica) -->
    <component :is="activeComponent" ref="activeRef" @add-shape="(p) => $emit('add-shape', p)"
      @update-last-path="(p) => $emit('update-last-path', p)" @push-undo="() => $emit('push-undo')"
      @mimic-update="(p) => $emit('mimic:update', p)" />

    <!-- Overlay loading -->
    <div v-if="aiBusy" class="ai-overlay">
      <div class="ai-box">
        <div class="spinner"></div>
        <span>Generando...</span>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, watch, nextTick, provide } from 'vue'
import DibujoCanvas from './canvas/DibujoCanvas.vue'
import MimicCanvas from './canvas/MimicCanvas.vue'
import IACanvas from './canvas/IACanvas.vue'

/* =================== Props & Emits (misma API externa) =================== */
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

  // IA
  aiRequest: { type: Object, default: null },
})

const emit = defineEmits(['add-shape', 'update-last-path', 'push-undo', 'mimic:update'])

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
function pointFromEventPxRaw(e) {
  const rect = canvas.value.getBoundingClientRect()
  return { x: e.clientX - rect.left, y: e.clientY - rect.top }
}
function pointFromEventMmRaw(e) {
  const p = pointFromEventPxRaw(e)
  return mmFromCanvasPx(p.x, p.y)
}

/* =================== Estado compartido p/ modos =================== */
const selectedIdx = ref(-1)        // para resaltar textbox en render base (modo dibujo)
const cursorStyle = ref('default') // visible en el wrapper
function setCursor(v) { cursorStyle.value = v }

/* =================== Overlay de texto (lo usa solo Dibujo) =================== */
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
    fontSize: '14px',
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
    if (txt) emit('add-shape', payload)
  }
  textOverlay.visible = false
  textOverlay._editingIndex = null
  requestDraw()
}

/* =================== Mimic HUD controlado por modo Mimic =================== */
const mimicHud = reactive({ pos: { x: 0, y: 0 }, lastKey: '' })
function setMimicHud({ x, y, key }) {
  mimicHud.pos.x = x; mimicHud.pos.y = y; mimicHud.lastKey = key || ''
}

/* =================== Render base + overlay del modo =================== */
let overlayDrawer = null
function registerOverlayDrawer(fn) { overlayDrawer = fn; requestDraw(); return () => { if (overlayDrawer === fn) overlayDrawer = null } }

function requestDraw() { draw() }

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

  // margen visual
  if (props.margin > 0) {
    ctx.setLineDash([6, 6]); ctx.strokeStyle = '#cfd3dc'; ctx.lineWidth = 1
    ctx.strokeRect(arPx.x, arPx.yTop, arPx.w, arPx.h)
    ctx.setLineDash([])
  }

  // === DIBUJOS (CLIP área activa) ===
  const arPxClip = activeRectPx()
  ctx.save()
  ctx.beginPath()
  ctx.rect(arPxClip.x, arPxClip.yTop, arPxClip.w, arPxClip.h)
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

  // === Overlay del modo (ghost, cursor mimic, imagen IA, etc.) ===
  if (overlayDrawer) { overlayDrawer(ctx) }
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

/* =================== Modo IA =================== */
const activeRef = ref(null)
const aiBusy = ref(false)

/* =================== Provide para los subcomponentes =================== */
provide('stage', {
  // refs
  canvas, wrap,
  // props (lectura + mutación sobre shapes si así lo requieren)
  props,
  // estado compartido
  selectedIdx,
  setCursor,
  // overlays
  registerOverlayDrawer,
  requestDraw,
  // geometría & conversiones
  scale, origin,
  workRectMm, activeRectMm, activeRectPx, rectPxFromMm,
  mmFromCanvasPx, canvasPxFromMm,
  computeGridStepMm, snapCoordToGridMm, snapPointToGridMm, clampToActiveMm,
  pointFromEventPx, pointFromEventMm, pointFromEventPxRaw, pointFromEventMmRaw,
  LINE_MM,
  // texto overlay
  showTextOverlayPx,
  // mimic HUD
  setMimicHud,
  // IA Generation
  aiBusy,
  // relay de eventos hacia el CanvasStage (que a su vez re-emite al padre externo)
  relay: {
    addShape: (p) => emit('add-shape', p),
    updateLastPath: (p) => emit('update-last-path', p),
    pushUndo: () => emit('push-undo'),
    mimicUpdate: (p) => emit('mimic:update', p),
  }
})

/* =================== Ciclo =================== */
const activeComponent = computed(() => {
  if (props.mode === 'mimic') return MimicCanvas
  if (props.mode === 'ia') return IACanvas
  return DibujoCanvas
})

onMounted(() => {
  requestDraw()
  if (document.fonts?.ready) { document.fonts.ready.then(requestDraw) }
  document.addEventListener('fonts:ready', requestDraw)
})
onBeforeUnmount(() => {
  document.removeEventListener('fonts:ready', requestDraw)
})

watch(
  () => [props.shapes, props.box, props.workMm, props.margin, props.gridMm, props.flipY, props.fontFamily, props.fontSizeMm, props.textAlign, props.mode, props.snapGrid],
  requestDraw,
  { deep: true }
)

watch(
  () => props.aiRequest && props.aiRequest.ts,
  async (ts) => {
    if (!ts) return
    if (props.mode !== 'ia') return
    const child = activeRef.value
    if (!child || typeof child.runGenerate !== 'function') return

    try {
      aiBusy.value = true
      await child.runGenerate(props.aiRequest)
    } finally {
      aiBusy.value = false
    }
  }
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

.ai-overlay {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, .25);
  pointer-events: none;
  gap: .5rem;
  font-weight: 600;
  color: white;
}

.ai-box {
  position: absolute;
  left: calc(50% - 270px);
  display: flex;
  align-items: center;
  gap: .5rem;
  background: rgba(0, 0, 0, .6);
  padding: 1rem 1.5rem;
  border-radius: 12px;
}

.spinner {
  width: 18px;
  height: 18px;
  border: 3px solid #fff;
  border-right-color: transparent;
  border-radius: 50%;
  animation: spin .8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
