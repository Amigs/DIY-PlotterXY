<template>
    <div class="plotterbar">
        <div class="left">
            <span class="dot" :class="{ ok: !!port }"></span>
            <span class="muted">Puerto:</span>
            <strong>{{ port || '—' }}</strong>
            <span class="muted">· Baud:</span>
            <strong>{{ baud }}</strong>
        </div>
        <div class="right">
            <button class="btn danger" @click="$emit('clear')" :disabled="!canClean">Limpiar plotter</button>
            <button class="btn primary" @click="$emit('send')">Enviar a plotter</button>
        </div>
    </div>
</template>

<script setup>
defineProps({ port: String, baud: Number, canClean: Boolean })
defineEmits(['clear', 'send'])
</script>

<style scoped>
.plotterbar {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 10px 16px;
    background: rgba(16, 17, 20, 0.8);
    backdrop-filter: saturate(120%) blur(6px);
    border-top: 1px solid var(--border);
    z-index: 40
}

.dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #555;
    display: inline-block;
    margin-right: 6px
}

.dot.ok {
    background: #2ecc71
}

.left {
    display: flex;
    align-items: center;
    gap: 8px
}

.right {
    display: flex;
    gap: 8px
}

.btn {
    appearance: none;
    border: 1px solid var(--border);
    background: var(--card);
    color: #fff;
    padding: 8px 12px;
    border-radius: 10px
}
.btn:disabled {
    opacity: .5;
    cursor: not-allowed
}
.btn.primary {
    background: var(--accent);
    border-color: transparent
}

.btn.danger {
    background: #cc2b2b;
    border-color: transparent
}
</style>
