<script setup>
defineProps({
    tool: String,
    fontFamily: String,
    fontSizeMm: Number,
    textAlign: String,
    snapGrid: Boolean,
    counters: { type: Object, default: () => ({ canUndo: false, canRedo: false }) },
    fonts: { type: Array, default: () => [] }
})
defineEmits(['update:tool', 'update:fontFamily', 'update:fontSizeMm', 'update:textAlign', 'update:snapGrid', 'undo', 'redo', 'clear'])
</script>

<template>
    <aside class="panel">
        <h2 class="panel-title">Herramientas de dibujo</h2>
        <div class="tool-row">
            <button :class="['tool', { active: tool === 'select' }]" @click="$emit('update:tool', 'select')">↖</button>
            <button :class="['tool', { active: tool === 'free' }]" @click="$emit('update:tool', 'free')">✏️</button>
            <button :class="['tool', { active: tool === 'line' }]" @click="$emit('update:tool', 'line')">／</button>
            <button :class="['tool', { active: tool === 'rect' }]" @click="$emit('update:tool', 'rect')">▭</button>
            <button :class="['tool', { active: tool === 'circle' }]" @click="$emit('update:tool', 'circle')">◯</button>
            <button :class="['tool', { active: tool === 'triangle' }]"
                @click="$emit('update:tool', 'triangle')">△</button>
            <button :class="['tool', { active: tool === 'text' }]" @click="$emit('update:tool', 'text')">T</button>
        </div>

        <div class="grid-3">
            <div>
                <label>Fuente</label>
                <select :value="fontFamily" @change="$emit('update:fontFamily', $event.target.value)">
                    <option v-for="f in fonts" :key="f.family" :value="f.family">{{ f.family }}</option>
                </select>
            </div>
            <div>
                <label>Tamaño texto (mm)</label>
                <input type="number" min="0.5" step="0.1" :value="fontSizeMm"
                    @input="$emit('update:fontSizeMm', +$event.target.value)" />
            </div>
            <div>
                <label>Alineación</label>
                <select :value="textAlign" @change="$emit('update:textAlign', $event.target.value)">
                    <option value="left">Izq</option>
                    <option value="center">Centro</option>
                    <option value="right">Der</option>
                </select>
            </div>
        </div>

        <div class="grid-3">
            <div>
                <label>Snapping</label>
                <label class="row">
                    <input type="checkbox" :checked="snapGrid"
                        @change="$emit('update:snapGrid', $event.target.checked)" />
                    a grilla (workspace)
                </label>
            </div>
            <div></div>
            <div></div>
        </div>

        <div class="grid-3">
            <button class="btn" @click="$emit('undo')" :disabled="!counters.canUndo">↶ Deshacer</button>
            <button class="btn" @click="$emit('redo')" :disabled="!counters.canRedo">↷ Rehacer</button>
        </div>

        <p class="muted">
            Coordenadas: (0,0) arriba-izquierda del workspace. Y hacia abajo.
        </p>
    </aside>
</template>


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

.tool-row {
    display: flex;
    gap: 8px;
    flex-wrap: wrap
}

.tool {
    min-width: 40px;
    height: 36px;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--card);
    color: #cfd3dc
}

.tool.active {
    background: var(--accent);
    color: #fff;
    border-color: transparent
}

.grid-3 {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 12px;
    align-items: end
}

.row {
    display: flex;
    align-items: center;
    gap: 8px
}

label {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin-bottom: 4px
}

input,
select {
    width: 100%;
    padding: 8px 10px;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--card);
    color: #fff
}

.muted {
    color: var(--muted);
    font-size: 13px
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
</style>
