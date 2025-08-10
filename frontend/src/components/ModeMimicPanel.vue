<template>
    <aside class="panel">
        <h2 class="panel-title">Mimic</h2>
        <div class="stack">
            <div class="info">
                <div><b>Posición</b>: {{ pos.x.toFixed(1) }} × {{ pos.y.toFixed(1) }} mm</div>
                <div><b>Tecla</b>: {{ key || '—' }}</div>
            </div>
            <p class="muted">Usa ← ↑ → ↓ para moverte en pasos de 1mm. Espacio reservado para marcar acción futura.</p>
        </div>
    </aside>
</template>

<script setup>
defineProps({ pos: { type: Object, default: () => ({ x: 0, y: 0 }) }, key: String })
</script>

<style scoped>
.panel {
    min-height: 0;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    overflow: auto
}

.panel-title {
    margin: 0 0 6px 0;
    font-size: 16px
}

.stack {
    display: flex;
    flex-direction: column;
    gap: 8px
}

.info {
    background: rgba(255, 255, 255, .06);
    border: 1px solid var(--border);
    padding: 10px;
    border-radius: 10px
}

.muted {
    color: var(--muted);
    font-size: 13px
}
</style>
