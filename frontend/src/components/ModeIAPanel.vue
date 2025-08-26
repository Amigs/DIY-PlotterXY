<template>
    <aside class="panel">
        <h2 class="panel-title">IA generativa</h2>
        <div class="stack">
            <label>¿Qué quieres que la IA genere?</label>
            <textarea rows="6" v-model="modelValue.prompt"
                placeholder="Ej: zorro geométrico en trazo continuo minimalista"></textarea>
        </div>
        <div class="grid-3">
            <div>
                <label>Modelo</label>
                <select v-model="modelValue.model">
                    <option>dall-e-3</option>
                    <option>stable-diffusion</option>
                    <option>flux</option>
                </select>
            </div>
            <div>
                <label>Semilla</label>
                <input type="number" v-model.number="modelValue.seed" placeholder="aleatoria" />
            </div>
            <div>
                <label>Variantes</label>
                <input type="number" min="1" max="4" v-model.number="modelValue.variants" />
            </div>
        </div>
        <div class="mode-pill" @click="validate()">Genera con IA</div>
    </aside>
</template>

<script setup>
const modelValue = defineModel({ type: Object, default: () => ({ prompt: '', model: 'dall-e-3', seed: undefined, variants: 1 }) })
const emit = defineEmits(['generate'])

function validate() {
    console.log(modelValue.prompt)
    if (!modelValue.value.prompt) {
        alert('El prompt no puede estar vacío')
        return;
    }
    emit('generate', { prompt: modelValue.value.prompt, model: modelValue.value.model })
}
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

.grid-3 {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 12px;
    align-items: end
}

.stack {
    display: flex;
    flex-direction: column;
    gap: 8px
}

label {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin-bottom: 4px
}

input,
select,
textarea {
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

.mode-pill {
    width: fit-content;
    height: fit-content;
    margin-left: 8px;
    margin-top: 12px;
    padding: 12px 20px;
    border-radius: 999px;
    font-size: 15px;
    background: linear-gradient(90deg, var(--accent), var(--accent-2));
    color: #fff;
    cursor: pointer;
}
</style>
