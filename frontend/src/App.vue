<script setup>
import { reactive, ref, computed, onMounted } from 'vue'
import CanvasStage from './components/CanvasStage.vue'
import ModeDibujoPanel from './components/ModeDibujoPanel.vue'
import ModeIAPanel from './components/ModeIAPanel.vue'
import ModeMimicPanel from './components/ModeMimicPanel.vue'
import DrawerConfig from './components/DrawerConfig.vue'
import PlotterBar from './components/PlotterBar.vue'
import { createHistory } from './composables/useHistory'
import { getFonts, getPorts, sendShapes } from './api'
import { loadFontFaces } from './composables/useFonts'

const mode = ref('dibujo')
const currentPanel = computed(() =>
    mode.value === 'dibujo' ? ModeDibujoPanel
        : mode.value === 'ia' ? ModeIAPanel
            : ModeMimicPanel
)

// === Config global
const fonts = ref([]) // {family, url, format}[]
const backendOk = ref(false)
const aiRequest = ref(null)

const cfg = reactive({
    ports: [],          // se llenan desde backend
    port: '',
    baud: 115200,
    box: 65,            // mm placa
    workMm: 35,         // mm área interna
    margin: 0,          // mm clamp hacia adentro
    steps: 8,           // usado para curvas/tex interpolación
    gridMm: 2,
    flipY: false,
    feed: 1200,
    rapid: 3000,
    decimals: 2,
})

// UI de Dibujo
const ui = reactive({
    tool: 'select',
    fontFamily: '',     // se setea tras cargar fuentes
    fontSizeMm: 3,
    textAlign: 'left',
    snapGrid: true,
})

// Escena + History
const shapes = reactive([])
const history = createHistory(shapes)
function syncHistory() { history.set(shapes) }
function pushUndo() { syncHistory() }
function undo() { const st = history.undo(); if (st) { shapes.splice(0, shapes.length, ...st) } }
function redo() { const st = history.redo(); if (st) { shapes.splice(0, shapes.length, ...st) } }
function clearAll() { if (!shapes.length) return; shapes.length = 0; syncHistory() }

// Handlers canvas
function addShape(shape) { shapes.push(shape); syncHistory() }
function updateLastPath(p) { const last = shapes[shapes.length - 1]; if (last && last.type === 'path') { last.data.push(p) } }

// Mimic
const mimicState = reactive({ x: 0, y: 0, key: '' })

// Panel props
const panelProps = computed(() => {
    if (mode.value === 'dibujo') {
        return {
            tool: ui.tool,
            fontFamily: ui.fontFamily,
            fontSizeMm: ui.fontSizeMm,
            textAlign: ui.textAlign,
            snapGrid: ui.snapGrid,
            fonts: fonts.value,
            counters: { canUndo: !!history.past?.length, canRedo: !!history.future?.length },
            'onUpdate:tool': v => ui.tool = v,
            'onUpdate:fontFamily': v => ui.fontFamily = v,
            'onUpdate:fontSizeMm': v => ui.fontSizeMm = v,
            'onUpdate:textAlign': v => ui.textAlign = v,
            'onUpdate:snapGrid': v => ui.snapGrid = v,
        }
    }
    if (mode.value === 'ia') {
        return {
            modelValue: { prompt: '', model: 'dall-e-3', seed: undefined, variants: 1 },
            onGenerate: (p) => {
                const payload = typeof p === 'string'
                    ? { prompt: p }
                    : { ...p }

                aiRequest.value = {
                    prompt: payload.prompt ?? '',
                    model: payload.model ?? 'dall-e-3',
                    ts: Date.now()
                }
            }
        }
    }
    return { pos: mimicState, key: mimicState.key }
})

// Drawer y plotter
const drawerOpen = ref(false)

async function refreshBackend() {
    try {
        const [fs, ps] = await Promise.all([getFonts(), getPorts()])
        fonts.value = fs
        cfg.ports = ps
        cfg.port = cfg.port || ps[0] || ''
        backendOk.value = true

        // Carga de fuentes reales para canvas
        await loadFontFaces(fs)
        // set default font
        if (!ui.fontFamily) {
            ui.fontFamily = (fs[0]?.family) || 'NotoSansCJK-Regular'
        }
    } catch (e) {
        backendOk.value = false
        console.warn('Backend no disponible:', e)
    }
}
onMounted(refreshBackend)

async function sendToPlotter() {
    if (!cfg.port) { alert('No hay puerto seleccionado'); return }
    if (!shapes.length) { alert('No hay shapes para enviar'); return }
    // clonar shapes (quitar reactividad)
    const plain = JSON.parse(JSON.stringify(shapes))
    console.log(plain)
    try {
        const log = await sendShapes({
            shapes: plain,
            box: cfg.box,
            work_mm: cfg.workMm,     // NUEVO
            margin_mm: cfg.margin,   // NUEVO
            fit_to_work: true,
            feed: cfg.feed,
            rapid: cfg.rapid,
            decimals: cfg.decimals,
            circle_steps: Math.max(8, cfg.steps),
            text_steps: Math.max(1, cfg.steps),
            flip_y: cfg.flipY,
            port: cfg.port,
            baud: cfg.baud,
            wait_ok: true,
        })
        console.log('LOG SERIAL:', log)
        //alert('Enviado al plotter ✔️\n' + (log.slice(-5).join('\n') || '...'))
        alert('Dibujo Completo ✔️\n')
    } catch (e) {
        console.error(e)
        alert('Error al enviar: ' + (e?.response?.data?.detail || e.message))
    }
}
</script>

<template>
    <div class="app">
        <!-- Topbar -->
        <header class="topbar">
            <div class="brand"><span class="logo">🖊️</span><strong>Plotter XY</strong></div>
            <nav class="tabs" role="tablist">
                <button :class="['tab', { active: mode === 'dibujo' }]" @click="mode = 'dibujo'">Dibujo</button>
                <button :class="['tab', { active: mode === 'ia' }]" @click="mode = 'ia'">IA</button>
                <button :class="['tab', { active: mode === 'mimic' }]" @click="mode = 'mimic'">Mimic</button>
            </nav>
            <div class="spacer" />
            <span class="badge" :class="backendOk ? 'ok' : 'err'">{{ backendOk ? 'API OK' : 'API OFF' }}</span>
            <button class="btn ghost" @click="drawerOpen = true">⚙️ Config</button>
        </header>


        <main class="layout">
            <CanvasStage :mode="mode" :shapes="shapes" :box="cfg.box" :workMm="cfg.workMm" :margin="cfg.margin"
                :steps="cfg.steps" :gridMm="cfg.gridMm" :flipY="cfg.flipY" :feed="cfg.feed" :rapid="cfg.rapid"
                :tool="ui.tool" :fontFamily="ui.fontFamily" :fontSizeMm="ui.fontSizeMm" :textAlign="ui.textAlign"
                :snapGrid="ui.snapGrid" :port="cfg.port" :baud="cfg.baud" :aiRequest="aiRequest" @add-shape="addShape"
                @update-last-path="updateLastPath" @push-undo="pushUndo" @mimic:update="mimicState = $event" />

            <component :is="currentPanel" v-bind="panelProps" @undo="undo" @redo="redo" @clear="clearAll" />
        </main>

        <PlotterBar :port="cfg.port" :baud="cfg.baud" :can-clean="!!shapes.length" @clear="clearAll"
            @send="sendToPlotter" />
        <DrawerConfig v-model="drawerOpen" v-model:cfg="cfg" />
    </div>
</template>

<style scoped>
.app {
    display: flex;
    flex-direction: column;
    height: 100%
}

.topbar {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 14px;
    border-bottom: 1px solid var(--border);
    position: sticky;
    top: 0;
    z-index: 30;
    backdrop-filter: saturate(120%) blur(6px);
    background: rgba(16, 17, 20, 0.7)
}

.brand {
    display: flex;
    align-items: center;
    gap: 8px
}

.logo {
    font-size: 18px
}

.tabs {
    display: flex;
    gap: 6px
}

.tab {
    border: none;
    background: transparent;
    color: var(--muted);
    padding: 8px 12px;
    border-radius: 10px;
    position: relative
}

.tab.active {
    color: #fff;
    background: var(--card);
    border: 1px solid var(--border)
}

.tab.active::after {
    content: '';
    position: absolute;
    left: 10px;
    right: 10px;
    bottom: -8px;
    height: 3px;
    background: var(--accent);
    border-radius: 4px
}

.spacer {
    flex: 1
}

.btn {
    appearance: none;
    border: 1px solid var(--border);
    background: var(--card);
    color: #fff;
    padding: 8px 12px;
    border-radius: 10px
}

.btn.ghost {
    background: transparent
}

.layout {
    flex: 1;
    display: grid;
    grid-template-columns: 1fr 360px;
    gap: 16px;
    padding: 16px;
    overflow: hidden
}

@media (max-width:1040px) {
    .layout {
        grid-template-columns: 1fr;
        gap: 12px
    }
}
</style>