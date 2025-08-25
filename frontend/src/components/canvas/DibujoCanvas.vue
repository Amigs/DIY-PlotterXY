<template>
    <!-- No renderiza UI; se engancha al canvas del Stage por inject -->
</template>

<script setup>
import { inject, onMounted, onBeforeUnmount, ref } from 'vue'
import {
    dist, boxFrom, orientedTriangleFromDrag
} from '../../composables/geometry'

// === Stage API inyectada ===
const stage = inject('stage')

// Emits hacia arriba (CanvasStage hace relay a su padre original)
const emit = defineEmits(['add-shape', 'update-last-path', 'push-undo'])

// === Estado interno del modo dibujo ===
const hoverIdx = ref(-1)
let isDrag = false, draggingSel = false
let startMm = null, startPx = null
let ghost = null
let dragStartMm = null
let shapeStart = null // snapshot para mover

function hitTestAnyShapePx(e) {
  const p = stage.pointFromEventPx(e)
  const s = stage.scale()

  // top-most primero
  for (let i = stage.props.shapes.length - 1; i >= 0; i--) {
    const sh = stage.props.shapes[i]
    if (sh.type === 'textbox') {
      const { x, y, w, h } = sh.data
      const tl = stage.canvasPxFromMm(x, y + h)
      if (p.x >= tl.x && p.x <= tl.x + w * s && p.y >= tl.y && p.y <= tl.y + h * s) return i
    } else if (sh.type === 'rect') {
      const { x, y, w, h } = sh.data
      const tl = stage.canvasPxFromMm(x, y + h)
      if (p.x >= tl.x && p.x <= tl.x + w * s && p.y >= tl.y && p.y <= tl.y + h * s) return i
    } else if (sh.type === 'circle') {
      const { cx, cy, r } = sh.data
      const c = stage.canvasPxFromMm(cx, cy)
      const dx = p.x - c.x, dy = p.y - c.y
      if (Math.hypot(dx, dy) <= r * s) return i
    } else if (sh.type === 'triangle') {
      const t = sh.data
      const A = stage.canvasPxFromMm(t.ax, t.ay)
      const B = stage.canvasPxFromMm(t.bx, t.by)
      const C = stage.canvasPxFromMm(t.cx, t.cy)
      if (pointInTriangle(p, A, B, C)) return i
    } else if (sh.type === 'line' || sh.type === 'path') {
      const tol = 6 // px
      const pts = sh.data
      for (let j = 0; j < pts.length - 1; j++) {
        const a = stage.canvasPxFromMm(pts[j].x, pts[j].y)
        const b = stage.canvasPxFromMm(pts[j + 1].x, pts[j + 1].y)
        if (distToSegment(p, a, b) <= tol) return i
      }
    }
  }
  return -1
}

// === Cursor ===
function updateCursor(e) {
    if (stage.props.mode !== 'dibujo') { stage.setCursor('default'); return }
    if (stage.props.tool === 'text') { stage.setCursor('text'); return }
    if (['free', 'line', 'rect', 'circle', 'triangle'].includes(stage.props.tool)) { stage.setCursor('crosshair'); return }
    if (stage.props.tool === 'select') {
        const i = hitTestAnyShapePx(e)
        hoverIdx.value = i
        stage.setCursor(i !== -1 ? 'move' : 'default')
    }
}

// === Eventos mouse ===
function onDown(e) {
    if (stage.props.mode !== 'dibujo') return

    if (stage.props.tool === 'select') {
        const i = hitTestAnyShapePx(e)
        stage.selectedIdx.value = i
        if (i !== -1) {
            isDrag = true
            draggingSel = true
            dragStartMm = stage.pointFromEventMm(e, { snap: false })
            shapeStart = JSON.parse(JSON.stringify(stage.props.shapes[i])) // copia mínima
        }
        return
    }

    isDrag = true
    if (stage.props.tool === 'text') {
        startPx = stage.pointFromEventPxRaw(e)
        startMm = stage.mmFromCanvasPx(startPx.x, startPx.y)
        startMm = stage.clampToActiveMm(startMm)
    } else {
        startMm = stage.pointFromEventMm(e, { snap: true })
    }
    ghost = null

    if (stage.props.tool === 'free') {
        emit('push-undo')
        emit('add-shape', { type: 'path', data: [startMm] })
    }
}

function onMove(e) {
    updateCursor(e)
    if (stage.props.mode !== 'dibujo') return

    // drag de selección
    if (stage.props.tool === 'select' && draggingSel && stage.selectedIdx.value !== -1) {
        const now = stage.pointFromEventMm(e, { snap: false })
        let dx = now.x - dragStartMm.x
        let dy = now.y - dragStartMm.y

        const ar = stage.activeRectMm.value
        const sh = stage.props.shapes[stage.selectedIdx.value]

        // mover por tipo con clamp
        if (sh.type === 'textbox' || sh.type === 'rect') {
            const data = sh.data
            const base = shapeStart.data
            data.x = base.x + dx
            data.y = base.y + dy
            data.x = Math.max(ar.x, Math.min(ar.x + ar.w - base.w, data.x))
            data.y = Math.max(ar.y, Math.min(ar.y + ar.h - base.h, data.y))
        } else if (sh.type === 'circle') {
            const d0 = shapeStart.data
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
            const xs = moved.map(p => p.x), ys = moved.map(p => p.y)
            const bb = { x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys) }
            const fixDx = Math.min(0, ar.x - bb.x) + Math.max(0, (ar.x + ar.w) - (bb.x + bb.w))
            const fixDy = Math.min(0, ar.y - bb.y) + Math.max(0, (ar.y + ar.h) - (bb.y + bb.h))
            sh.data = moved.map(p => ({ x: p.x + fixDx, y: p.y + fixDy }))
        }

        stage.requestDraw(); return
    }

    if (!isDrag) return

    if (stage.props.tool === 'free') {
        const p = stage.pointFromEventMm(e, { snap: true })
        emit('update-last-path', p)
        stage.requestDraw(); return
    }

    if (stage.props.tool === 'text') {
        const p2px = stage.pointFromEventPxRaw(e)
        ghost = { type: 'text', startPx, endPx: p2px }
    } else if (stage.props.tool === 'circle') {
        const raw = stage.pointFromEventMmRaw(e)
        ghost = { type: 'circle', start: startMm, end: raw }
    } else if (stage.props.tool === 'triangle') {
        const p2 = stage.pointFromEventMm(e, { snap: true })
        ghost = { type: 'triangle', start: startMm, end: p2 }
    } else {
        const p2 = stage.pointFromEventMm(e, { snap: true })
        ghost = { type: stage.props.tool, start: startMm, end: p2 }
    }

    stage.requestDraw()
}

function onUp(e) {
    if (stage.props.mode !== 'dibujo') return

    if (stage.props.tool === 'select') {
        isDrag = false; draggingSel = false; dragStartMm = null; shapeStart = null
        stage.requestDraw(); return
    }

    isDrag = false
    if (stage.props.tool === 'free') { stage.requestDraw(); return }
    if (!startMm) { ghost = null; return }
    emit('push-undo')

    if (stage.props.tool === 'text') {
        const endPx = stage.pointFromEventPxRaw(e)
        const x1 = Math.min(startPx.x, endPx.x)
        const y1 = Math.min(startPx.y, endPx.y)
        const wPx = Math.max(20, Math.abs(endPx.x - startPx.x))
        const hPx = Math.max(24, Math.abs(endPx.y - startPx.y))

        const mmTL = stage.mmFromCanvasPx(x1, y1)
        const mmBR = stage.mmFromCanvasPx(x1 + wPx, y1 + hPx)
        let bbMm = { x: mmTL.x, y: mmBR.y, w: (mmBR.x - mmTL.x), h: (mmTL.y - mmBR.y) }
        // clamp del bounding al área activa
        const ar = stage.activeRectMm.value
        bbMm.x = Math.max(ar.x, Math.min(ar.x + ar.w - bbMm.w, bbMm.x))
        bbMm.y = Math.max(ar.y, Math.min(ar.y + ar.h - bbMm.h, bbMm.y))

        stage.showTextOverlayPx({ xPx: x1, yPx: y1, wPx, hPx, mm: bbMm })
    } else {
        const a = startMm
        const b = stage.pointFromEventMm(e, { snap: true })
        if (stage.props.tool === 'line') emit('add-shape', { type: 'line', data: [a, b] })
        else if (stage.props.tool === 'rect') emit('add-shape', { type: 'rect', data: boxFrom(a, b) })
        else if (stage.props.tool === 'circle') {
            const raw = stage.pointFromEventMmRaw(e)
            emit('add-shape', { type: 'circle', data: { cx: a.x, cy: a.y, r: dist(a, raw) } })
        }
        else if (stage.props.tool === 'triangle') {
            emit('add-shape', { type: 'triangle', data: orientedTriangleFromDrag(a, b) })
        }
    }
    ghost = null; startMm = null; startPx = null
    stage.requestDraw()
}

function onDblClick(e) {
    if (stage.props.tool !== 'select') return
    const i = hitTestAnyShapePx(e)
    if (i === -1) return
    const sh = stage.props.shapes[i]
    if (sh.type !== 'textbox') return
    stage.selectedIdx.value = i
    const s = stage.scale()
    const tl = stage.canvasPxFromMm(sh.data.x, sh.data.y + sh.data.h)
    stage.showTextOverlayPx({
        xPx: tl.x, yPx: tl.y,
        wPx: sh.data.w * s,
        hPx: sh.data.h * s,
        mm: { ...sh.data },
        _editingIndex: i,
        _initialText: sh.data.text
    })
}

// === Ghost overlay drawer ===
function drawOverlay(ctx) {
    if (!ghost) return

    const s = stage.scale()
    ctx.save()
    // clip en área activa
    const arPx = stage.activeRectPx()
    ctx.beginPath()
    ctx.rect(arPx.x, arPx.yTop, arPx.w, arPx.h)
    ctx.clip()

    ctx.setLineDash([6, 6]); ctx.strokeStyle = '#8b8d97'; ctx.lineWidth = 1
    if (ghost.type === 'text') {
        const x1 = Math.min(ghost.startPx.x, ghost.endPx.x)
        const y1 = Math.min(ghost.startPx.y, ghost.endPx.y)
        const w = Math.abs(ghost.endPx.x - ghost.startPx.x)
        const h = Math.abs(ghost.endPx.y - ghost.startPx.y)
        ctx.strokeRect(x1, y1, w, h)
    } else if (ghost.type === 'line') {
        const ap = stage.canvasPxFromMm(ghost.start.x, ghost.start.y)
        const bp = stage.canvasPxFromMm(ghost.end.x, ghost.end.y)
        ctx.beginPath(); ctx.moveTo(ap.x, ap.y); ctx.lineTo(bp.x, bp.y); ctx.stroke()
    } else if (ghost.type === 'rect') {
        const bb = boxFrom(ghost.start, ghost.end)
        const tl = stage.canvasPxFromMm(bb.x, bb.y + bb.h)
        ctx.strokeRect(tl.x, tl.y, bb.w * s, bb.h * s)
    } else if (ghost.type === 'circle') {
        const ap = stage.canvasPxFromMm(ghost.start.x, ghost.start.y)
        const r = dist(ghost.start, ghost.end) * s
        ctx.beginPath(); ctx.arc(ap.x, ap.y, r, 0, Math.PI * 2); ctx.stroke()
    } else if (ghost.type === 'triangle') {
        const t = orientedTriangleFromDrag(ghost.start, ghost.end)
        const A = stage.canvasPxFromMm(t.ax, t.ay)
        const B = stage.canvasPxFromMm(t.bx, t.by)
        const C = stage.canvasPxFromMm(t.cx, t.cy)
        ctx.beginPath(); ctx.moveTo(A.x, A.y); ctx.lineTo(B.x, B.y); ctx.lineTo(C.x, C.y); ctx.closePath(); ctx.stroke()
    }
    ctx.restore()
}

/* =================== Ciclo =================== */
let unregOverlay = null
function bind() {
    const el = stage.canvas.value
    el.addEventListener('mousedown', onDown)
    el.addEventListener('mousemove', onMove)
    el.addEventListener('dblclick', onDblClick)
    window.addEventListener('mouseup', onUp)
}
function unbind() {
    const el = stage.canvas.value
    if (!el) return
    el.removeEventListener('mousedown', onDown)
    el.removeEventListener('mousemove', onMove)
    el.removeEventListener('dblclick', onDblClick)
    window.removeEventListener('mouseup', onUp)
}

onMounted(() => {
    bind()
    unregOverlay = stage.registerOverlayDrawer(drawOverlay)
})
onBeforeUnmount(() => {
    unbind()
    if (unregOverlay) unregOverlay()
})
</script>
