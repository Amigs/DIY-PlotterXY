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
