<template>
  <section class="stage">
    <div class="canvas-wrap">
      <canvas ref="canvas" :width="782" :height="782" />
      <div class="canvas-hud">
        <div><b>Work</b>: {{ workMm }} mm</div>
        <div><b>Margen</b>: {{ margin }} mm</div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, onMounted } from 'vue'
const props = defineProps({ box:Number, workMm:Number, margin:Number })
const canvas = ref(null)
onMounted(()=>{ const ctx=canvas.value.getContext('2d'); ctx.fillStyle='#fff'; ctx.fillRect(0,0,782,782) })
</script>
