<template>
  <!-- No DOM adicional; maneja teclado + WS y dibuja cursor como overlay -->
</template>

<script setup>
import { inject, onMounted, onBeforeUnmount, reactive, ref, watch } from 'vue'

// Stage API
const stage = inject('stage')

// Emits (CanvasStage hace relay)
const emit = defineEmits(['mimic-update'])

// === Estado Mimic ===
const penDown = ref(false)
const ws = ref(null)
const wsReady = ref(false)
const mimicPos = reactive({ x: 0, y: 0 })
const lastKey = ref('')

/* =================== WS =================== */
function wsUrl() {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${location.hostname}:8000/ws/mimic`
}
function wsSend(obj) { try { ws.value?.readyState === 1 && ws.value.send(JSON.stringify(obj)) } catch { } }

function connectWS() {
  if (!stage.props.port) return
  const s = new WebSocket(wsUrl())
  ws.value = s
  s.onopen = () => {
    wsReady.value = true
    wsSend({ t: 'hello', port: stage.props.port, baud: stage.props.baud, feed: stage.props.feed, rapid: stage.props.rapid })
  }
  s.onclose = () => { wsReady.value = false; ws.value = null }
  s.onerror = () => { wsReady.value = false }
  s.onmessage = (ev) => {
    // opcional: manejar acks/errores
  }
}

/* =================== Geometría mimic =================== */
function clampMimicToActive() {
  const r = stage.activeRectMm.value
  mimicPos.x = Math.max(r.x, Math.min(r.x + r.w, mimicPos.x))
  mimicPos.y = Math.max(r.y, Math.min(r.y + r.h, mimicPos.y))
}

// FIX: convertir a coords de máquina con origen en el área ACTIVA
function toMachine(pt /* stage mm */) {
  const ar = stage.activeRectMm.value
  let x = pt.x - ar.x
  let y = pt.y - ar.y
  // si flipY, invertir respecto al área activa
  if (stage.props.flipY) y = ar.h - y
  return { x: +x.toFixed(3), y: +y.toFixed(3) }
}

/* =================== Teclado =================== */
function onKey(e) {
  if (stage.props.mode !== 'mimic') return
  const step = stage.computeGridStepMm()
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
    const m = toMachine(mimicPos)
    wsSend({ t: 'move', x: m.x, y: m.y })
  }
  clampMimicToActive()
  lastKey.value = e.key === ' ' ? 'Space' : e.key
  stage.setMimicHud({ x: mimicPos.x, y: mimicPos.y, key: lastKey.value })
  emit('mimic-update', { ...mimicPos, key: lastKey.value })
  stage.requestDraw()
}

/* =================== Overlay cursor =================== */
function drawOverlay(ctx) {
  ctx.save()
  const p = stage.canvasPxFromMm(mimicPos.x, mimicPos.y)
  ctx.fillStyle = '#000'
  ctx.beginPath(); ctx.arc(p.x, p.y, 4, 0, Math.PI * 2); ctx.fill()
  ctx.restore()
}

/* =================== Ciclo =================== */
let unregOverlay = null
function bind() {
  window.addEventListener('keydown', onKey, { passive: false })
}
function unbind() {
  window.removeEventListener('keydown', onKey)
}
onMounted(() => {
  // posicionar dentro del área activa (centro)
  const ar = stage.activeRectMm.value
  mimicPos.x = ar.x + ar.w / 2
  mimicPos.y = ar.y + ar.h / 2
  stage.setMimicHud({ x: mimicPos.x, y: mimicPos.y, key: '' })
  bind()
  connectWS()
  unregOverlay = stage.registerOverlayDrawer(drawOverlay)
})
onBeforeUnmount(() => {
  try { ws.value?.close() } catch { }
  unbind()
  if (unregOverlay) unregOverlay()
})

// reconectar si cambia el puerto
watch(() => stage.props.port, () => {
  try { ws.value?.close() } catch {}
  connectWS()
})
</script>
