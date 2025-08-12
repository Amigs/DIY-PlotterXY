<template>
    <div class="drawer" :class="{ open: modelValue }" @click.self="$emit('update:modelValue', false)">
        <aside class="drawer-panel white" role="dialog" aria-modal="true" aria-labelledby="drawer-title">
            <header class="drawer-header">
                <h3 id="drawer-title">Configuración</h3>
                <button class="icon" @click="$emit('update:modelValue', false)" aria-label="Cerrar">✕</button>
            </header>
            <section class="drawer-body">
                <div class="grid-2">
                    <div>
                        <label>Puerto</label>
                        <select v-model="cfg.port">
                            <option v-for="p in cfg.ports" :key="p" :value="p">{{ p }}</option>
                        </select>
                    </div>
                    <div>
                        <label>Baud</label>
                        <input type="number" v-model.number="cfg.baud" />
                    </div>
                    <div>
                        <label>Box (mm)</label>
                        <input type="number" min="35" step="1" v-model.number="cfg.box" />
                    </div>
                    <div>
                        <label>WorkSpace (mm)</label>
                        <input type="number" min="10" :max="cfg.box" step="1" v-model.number="cfg.workMm" />
                    </div>
                    <div>
                        <label>Margen (mm)</label>
                        <input type="number" min="0" step="0.5" v-model.number="cfg.margin" />
                    </div>
                    <div>
                        <label>Grid (mm)</label>
                        <input type="number" min="1" step="1" v-model.number="cfg.gridMm" />
                    </div>
                    <div>
                        <label>Curvas (steps)</label>
                        <input type="number" min="1" max="64" v-model.number="cfg.steps" />
                    </div>
                    <div class="row">
                        <label class="row"><input type="checkbox" v-model="cfg.flipY" /> Flip Y</label>
                    </div>
                    <div>
                        <label>Feed G1 (mm/min)</label>
                        <input type="number" min="50" step="50" v-model.number="cfg.feed" />
                    </div>
                    <div>
                        <label>Feed G0 (mm/min)</label>
                        <input type="number" min="200" step="100" v-model.number="cfg.rapid" />
                    </div>
                </div>
            </section>
            <footer class="drawer-footer">
                <small class="muted">Los cambios se reflejan al cerrar.</small>
            </footer>
        </aside>
    </div>
</template>

<script setup>
const modelValue = defineModel({ type: Boolean, default: false })
const cfg = defineModel('cfg', { type: Object, default: () => ({}) })
</script>

<style scoped>
.drawer {
    position: fixed;
    inset: 0;
    display: none;
    background: rgba(0, 0, 0, .35);
    backdrop-filter: saturate(120%) blur(2px);
    z-index: 50
}

.drawer.open {
    display: block
}

.drawer-panel.white {
    position: absolute;
    right: 0;
    top: 0;
    height: 100%;
    width: 520px;
    background: #fff;
    color: #101114;
    display: flex;
    flex-direction: column;
    box-shadow: -8px 0 30px rgba(0, 0, 0, .25);
    animation: slideIn .18s ease-out;
    border-left: 1px solid #e5e7eb
}

.drawer-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 16px;
    border-bottom: 1px solid #e5e7eb
}

.drawer-body {
    padding: 16px;
    overflow: auto;
    flex: 1
}

.drawer-footer {
    padding: 12px 16px;
    border-top: 1px solid #e5e7eb;
    display: flex;
    justify-content: flex-end
}

.grid-2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    align-items: end
}

label {
    display: block;
    font-size: 12px;
    color: #6b7280;
    margin-bottom: 4px
}

input,
select {
    width: 100%;
    padding: 10px;
    border-radius: 10px;
    border: 1px solid #e5e7eb;
    background: #f8fafc;
    color: #111
}

.icon {
    appearance: none;
    border: none;
    background: transparent;
    color: #111;
    font-size: 20px;
    cursor: pointer
}

.muted {
    color: #6b7280
}

@keyframes slideIn {
    from {
        transform: translateX(8%);
        opacity: 0
    }

    to {
        transform: none;
        opacity: 1
    }
}

@media (max-width:560px) {
    .drawer-panel.white {
        width: 100%
    }
}
</style>
