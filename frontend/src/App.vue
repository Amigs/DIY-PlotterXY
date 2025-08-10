<script setup>
import { reactive, ref, computed } from 'vue'
import CanvasStage from './components/CanvasStage.vue'
import ModeDibujoPanel from './components/ModeDibujoPanel.vue'
import ModeIAPanel from './components/ModeIAPanel.vue'
import ModeMimicPanel from './components/ModeMimicPanel.vue'
import DrawerConfig from './components/DrawerConfig.vue'
import PlotterBar from './components/PlotterBar.vue'
import { createHistory } from './composables/useHistory'

const mode = ref('dibujo')
const currentPanel = computed(() =>
    mode.value === 'dibujo' ? ModeDibujoPanel
        : mode.value === 'ia' ? ModeIAPanel
            : ModeMimicPanel
)
// Config global (drawer) — ahora box por defecto 65 mm
const cfg = reactive({
  ports: ['COM3','COM4','/dev/ttyUSB0'],
  port: 'COM3',
  baud: 115200,
  box: 65,          // <— 65 mm
  workMm: 35,
  margin: 5,
  steps: 8,
  gridMm: 2,
  flipY: false,
  feed: 1200,
  rapid: 3000,
})

// UI de Dibujo
const ui = reactive({
  tool: 'select',
  fontFamily: 'NotoSansCJK-Regular', // BitcountPropDouble | DancingScript | NotoSansCJK-Regular
  fontSizePx: 28,
  textAlign: 'left',
  snapGrid: true,
})

// Escena + History
const shapes = reactive([])
const history = createHistory(shapes)
function syncHistory(){ history.set(shapes) }
function pushUndo(){ syncHistory() }
function undo(){ const st = history.undo(); if(st){ shapes.splice(0,shapes.length,...st) } }
function redo(){ const st = history.redo(); if(st){ shapes.splice(0,shapes.length,...st) } }
function clearAll(){ if(!shapes.length) return; shapes.length=0; syncHistory() }

// Handlers canvas
function addShape(shape){ shapes.push(shape); syncHistory() }
function updateLastPath(p){
  const last = shapes[shapes.length-1]
  if(last && last.type==='path'){ last.data.push(p) }
}

// Mimic state
const mimicState = reactive({ x:0, y:0, key:'' })

// Panel props
const panelProps = computed(()=> {
  if(mode.value==='dibujo') {
    return {
      tool: ui.tool,
      fontFamily: ui.fontFamily, fontSizePx: ui.fontSizePx, textAlign: ui.textAlign,
      snapGrid: ui.snapGrid,
      counters: { canUndo: !!history.past?.length, canRedo: !!history.future?.length },
      'onUpdate:tool': v => ui.tool = v,
      'onUpdate:fontFamily': v => ui.fontFamily = v,
      'onUpdate:fontSizePx': v => ui.fontSizePx = v,
      'onUpdate:textAlign': v => ui.textAlign = v,
      'onUpdate:snapGrid': v => ui.snapGrid = v,
    }
  }
  if(mode.value==='ia'){
    return { modelValue: { prompt:'', model:'stable-diffusion', seed:undefined, variants:1 } }
  }
  return { pos: mimicState, key: mimicState.key }
})

// Drawer y plotter
const drawerOpen = ref(false)
function sendToPlotter(){ alert('Enviar a plotter (UI)') }
</script>

<template>
  <div class="app">
    <!-- Topbar -->
    <header class="topbar">
      <div class="brand"><span class="logo">🖊️</span><strong>Plotter XY</strong></div>
      <nav class="tabs" role="tablist">
        <button :class="['tab',{active:mode==='dibujo'}]" @click="mode='dibujo'">Dibujo</button>
        <button :class="['tab',{active:mode==='ia'}]" @click="mode='ia'">IA</button>
        <button :class="['tab',{active:mode==='mimic'}]" @click="mode='mimic'">Mimic</button>
      </nav>
      <div class="mode-pill">MODO: {{ mode.toUpperCase() }}</div>
      <div class="spacer" />
      <button class="btn ghost" @click="drawerOpen=true">⚙️ Config</button>
    </header>

    <main class="layout">
      <CanvasStage
        :mode="mode"
        :shapes="shapes"
        :box="cfg.box"
        :workMm="cfg.workMm"
        :margin="cfg.margin"
        :steps="cfg.steps"
        :gridMm="cfg.gridMm"
        :flipY="cfg.flipY"
        :feed="cfg.feed"
        :rapid="cfg.rapid"
        :tool="ui.tool"
        :fontFamily="ui.fontFamily"
        :fontSizePx="ui.fontSizePx"
        :textAlign="ui.textAlign"
        :snapGrid="ui.snapGrid"
        @add-shape="addShape"
        @update-last-path="updateLastPath"
        @push-undo="pushUndo"
        @mimic:update="mimicState = $event"
      />

<component :is="currentPanel" v-bind="panelProps" @undo="undo" @redo="redo" @clear="clearAll" />
    </main>

    <PlotterBar :port="cfg.port" :baud="cfg.baud" :can-clean="!!shapes.length" @clear="clearAll" @send="sendToPlotter" />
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

.mode-pill {
    margin-left: 8px;
    padding: 6px 10px;
    border-radius: 999px;
    font-size: 12px;
    background: linear-gradient(90deg, var(--accent), var(--accent-2));
    color: #fff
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


<!-- const currentPanel = computed(() =>
    mode.value === 'dibujo' ? ModeDibujoPanel
        : mode.value === 'ia' ? ModeIAPanel
            : ModeMimicPanel
)
<component :is="currentPanel" v-bind="panelProps" @undo="undo" @redo="redo" @clear="clearAll" /> -->