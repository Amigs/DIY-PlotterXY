<script setup>
import { inject } from 'vue'
const stage = inject('stage')
const emit = defineEmits(['add-shape'])

async function promptToStrokes(prompt, model = 'dall-e-3') {
  const body = {
    prompt,
    size: "1024x1024",
    model,
    style: "vivid",
    quality: "standard",
    work_mm: stage.props.workMm,
    margin_mm: stage.props.margin,
    flip_y: stage.props.flipY,
    simplify_eps_mm: 0.10,
    resample_step_mm: 0.20,
    canny1: 80,
    canny2: 160
  }
  const res = await fetch("http://localhost:8000/ai/prompt_to_strokes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  })
  if (!res.ok) {
    const { detail } = await res.json().catch(() => ({ detail: "error" }))
    throw new Error(detail || "AI prompt_to_strokes failed")
  }
  const { strokes } = await res.json()
  const ar = stage.activeRectMm.value
  for (const s of strokes) {
    const pts = s.points.map(p => ({
      x: ar.x + p.x,   // <-- suma offset X del área activa
      y: ar.y + p.y    // <-- suma offset Y del área activa
    }))
    emit('add-shape', { type: 'path', data: pts })
  }
  stage.requestDraw()
}

async function runGenerate(payload) {
  const norm = typeof payload === 'string' ? { prompt: payload } : (payload || {})
  const { prompt, model } = norm
  if (!prompt) throw new Error('Falta prompt')
  await promptToStrokes(prompt, model || 'dall-e-3')
}
defineExpose({ runGenerate })
</script>

<template></template>