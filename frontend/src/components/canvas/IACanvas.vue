<template>
  <!-- Overlay mínimo para IA: si hay imagen (prop src), la ajusta al área activa.
       Si no, no dibuja nada (o podrías mostrar guías propias aquí). -->
</template>

<script setup>
import { inject, onMounted, onBeforeUnmount } from 'vue'

const stage = inject('stage')

// props opcional: imagen a encajar (si aún no está integrada en el proyecto, este overlay es no-op)
const props = defineProps({
  src: { type: String, default: '' }
})

let img = null
let unregOverlay = null

function drawOverlay(ctx) {
  if (!img) return
  const ar = stage.activeRectMm.value
  const arPx = stage.rectPxFromMm(ar)
  const iw = img.naturalWidth, ih = img.naturalHeight
  if (!iw || !ih) return

  // fit dentro de arPx
  const scale = Math.min(arPx.w / iw, arPx.h / ih)
  const w = iw * scale
  const h = ih * scale
  const x = arPx.x + (arPx.w - w) / 2
  const y = arPx.yTop + (arPx.h - h) / 2

  ctx.save()
  ctx.globalAlpha = 0.9
  ctx.drawImage(img, x, y, w, h)
  ctx.restore()
}

onMounted(() => {
  if (props.src) {
    img = new Image()
    img.onload = () => stage.requestDraw()
    img.src = props.src
  }
  unregOverlay = stage.registerOverlayDrawer(drawOverlay)
})
onBeforeUnmount(() => {
  if (unregOverlay) unregOverlay()
})
</script>
