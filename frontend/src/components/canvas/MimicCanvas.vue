<template>
    <section class="stage">
        <div class="canvas-wrap" ref="wrap">
            <canvas ref="canvas" :width="canvasW" :height="canvasH" />
            <div class="canvas-hud">
                <div><b>Pos</b>: {{ pos.x.toFixed(1) }}×{{ pos.y.toFixed(1) }} mm</div>
                <div><b>Tecla</b>: {{ lastKey || '—' }}</div>
                <div class="sep"></div>
                <div><b>Work</b>: {{ workMm }} mm</div>
                <div><b>Margen</b>: {{ margin }} mm</div>
                <div><b>Feed</b>: {{ feed }} mm/min</div>
            </div>
        </div>
    </section>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, watch } from 'vue'

const props = defineProps({
    box: Number, workMm: Number, margin: Number, gridMm: Number,
    feed: Number, rapid: Number
})
const emits = defineEmits(['mimic:update'])

const canvas = ref(null)
const canvasW = 782, canvasH = 782
function scale() { return Math.min(canvasW, canvasH) / props.box }
function origin() { const bp = props.box * scale(); return { ox: (canvasW - bp) / 2, oy: (canvasH - bp) / 2 } }

const workRectMm = computed(() => { const pad = (props.box - props.workMm) / 2; return { x: pad, y: pad, w: props.workMm, h: props.workMm } })
const activeRectMm = computed(() => { const wr = workRectMm.value, m = Math.max(0, Math.min(props.margin, Math.min(wr.w, wr.h) / 2)); return { x: wr.x + m, y: wr.y + m, w: Math.max(0, wr.w - 2 * m), h: Math.max(0, wr.h - 2 * m) } })

function canvasPxFromMm(x, y) { const { ox, oy } = origin(), s = scale(); return { x: ox + x * s, y: oy + (props.box - y) * s } }
function activeRectPx() { const r = activeRectMm.value, { ox, oy } = origin(), s = scale(); return { x: ox + r.x * s, yTop: oy + (props.box - (r.y + r.h)) * s, w: r.w * s, h: r.h * s } }

const pos = reactive({ x: 0, y: 0 })
const lastKey = ref('')

function clampMimicToActive() {
    const r = activeRectMm.value
    pos.x = Math.max(r.x, Math.min(r.x + r.w, pos.x))
    pos.y = Math.max(r.y, Math.min(r.y + r.h, pos.y))
}

function onKey(e) {
    const step = 1
    if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', ' '].includes(e.key)) e.preventDefault()
    switch (e.key) {
        case 'ArrowLeft': pos.x -= step; break
        case 'ArrowRight': pos.x += step; break
        case 'ArrowUp': pos.y += step; break
        case 'ArrowDown': pos.y -= step; break
        case ' ': break
    }
    clampMimicToActive()
    lastKey.value = e.key === ' ' ? 'Space' : e.key
    emits('mimic:update', { ...pos, key: lastKey.value })
    draw()
}

function draw() {
    const el = canvas.value; if (!el) return
    const ctx = el.getContext('2d'), s = scale(), dpr = window.devicePixelRatio || 1
    if (el.width !== canvasW * dpr || el.height !== canvasH * dpr) { el.width = canvasW * dpr; el.height = canvasH * dpr; el.style.width = canvasW + 'px'; el.style.height = canvasH + 'px' }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, canvasW, canvasH)
    ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, canvasW, canvasH)

    // caja + workspace + grid (ligero)
    const { ox, oy } = origin(), boxPx = props.box * s
    ctx.strokeStyle = '#2b2e36'; ctx.lineWidth = 1.5; ctx.strokeRect(ox, oy, boxPx, boxPx)
    const ar = activeRectPx(); ctx.setLineDash([6, 6]); ctx.strokeStyle = '#cfd3dc'; ctx.strokeRect(ar.x, ar.yTop, ar.w, ar.h); ctx.setLineDash([])

    // cursor
    ctx.save()
    const p = canvasPxFromMm(pos.x, pos.y)
    ctx.fillStyle = '#000'; ctx.beginPath(); ctx.arc(p.x, p.y, 4, 0, Math.PI * 2); ctx.fill()
    ctx.restore()
}

onMounted(() => { window.addEventListener('keydown', onKey, { passive: false }); draw() })
onBeforeUnmount(() => { window.removeEventListener('keydown', onKey) })
watch(() => [props.box, props.workMm, props.margin], draw, { deep: true })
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
