<template>
    <div class="app">
        <h1>Plotter XY</h1>

        <section class="controls">
            <div>
                <label>Texto</label>
                <input v-model="text" placeholder="你好" />
            </div>
            <div>
                <label>Tamaño (mm aprox)</label>
                <input type="number" v-model.number="size" min="1" step="0.5" />
            </div>
            <div>
                <label>Box (mm)</label>
                <input type="number" v-model.number="box" min="10" step="1" />
            </div>
            <div>
                <label>Margen (mm)</label>
                <input type="number" v-model.number="margin" min="0" step="0.5" />
            </div>
            <div>
                <label>Curvas (steps)</label>
                <input type="number" v-model.number="steps" min="1" max="64" />
            </div>
            <div>
                <label>Flip Y</label>
                <input type="checkbox" v-model="flipY" />
            </div>
        </section>

        <section class="preview">
            <canvas ref="canvas" :width="canvasW" :height="canvasH"></canvas>
        </section>

        <section class="io">
            <div>
                <label>Fuente en servidor (ruta absoluta o en backend/fonts)</label>
                <input v-model="font" placeholder="backend/fonts/NotoSansCJK-Regular.ttc" />
            </div>
            <div>
                <label>Feed G1 (mm/min)</label>
                <input type="number" v-model.number="feed" min="50" step="50" />
            </div>
            <div>
                <label>Feed G0 (mm/min)</label>
                <input type="number" v-model.number="rapid" min="200" step="100" />
            </div>

            <div class="buttons">
                <button @click="refresh">Actualizar</button>
                <button @click="downloadGcode">Descargar G-code</button>
            </div>

            <div class="serial">
                <div>
                    <label>Puerto</label>
                    <select v-model="port">
                        <option v-for="p in ports" :key="p" :value="p">{{ p }}</option>
                    </select>
                    <button @click="loadPorts">Refrescar puertos</button>
                </div>
                <div>
                    <label>Baud</label>
                    <input type="number" v-model.number="baud" />
                </div>
                <button @click="sendToPlotter">Enviar a plotter</button>
            </div>

            <pre class="log" v-if="log.length">{{ log.join('\n') }}</pre>
        </section>
    </div>
</template>

<script setup>
import { ref, watch, onMounted, nextTick } from 'vue'
import axios from 'axios'

const API = 'http://localhost:8000'

const text = ref('你好')
const size = ref(33)
const box = ref(35)
const margin = ref(1.5)
const steps = ref(8)
const flipY = ref(false)
const font = ref('backend/fonts/NotoSansCJK-Regular.ttc')
const feed = ref(1200)
const rapid = ref(3000)

const canvas = ref(null)
const canvasW = 600
const canvasH = 600
const polylines = ref([])

const ports = ref([])
const port = ref('')
const baud = ref(115200)
const log = ref([])

function mmToPxScale() {
    return canvasW / box.value
}

function draw() {
    const ctx = canvas.value.getContext('2d')
    const scale = mmToPxScale()
    // HiDPI fix
    const dpr = window.devicePixelRatio || 1
    if (canvas.value.width !== canvasW * dpr || canvas.value.height !== canvasH * dpr) {
        canvas.value.width = canvasW * dpr
        canvas.value.height = canvasH * dpr
        canvas.value.style.width = canvasW + 'px'
        canvas.value.style.height = canvasH + 'px'
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

    // clear
    ctx.clearRect(0, 0, canvasW, canvasH)

    // fondo
    ctx.fillStyle = '#fff'
    ctx.fillRect(0, 0, canvasW, canvasH)

    // caja
    ctx.strokeStyle = '#333'
    ctx.lineWidth = 2
    ctx.strokeRect(0, 0, box.value * scale, box.value * scale)

    // grid mm cada 5mm
    ctx.strokeStyle = '#ddd'
    ctx.lineWidth = 1
    for (let m = 5; m < box.value; m += 5) {
        const x = m * scale
        const y = m * scale
        ctx.beginPath()
        ctx.moveTo(x, 0)
        ctx.lineTo(x, box.value * scale)
        ctx.stroke()
        ctx.beginPath()
        ctx.moveTo(0, y)
        ctx.lineTo(box.value * scale, y)
        ctx.stroke()
    }

    // dibujar polylines
    ctx.strokeStyle = '#0077ff'
    ctx.lineWidth = 1.5
    ctx.lineJoin = 'round'
    ctx.lineCap = 'round'

    for (const poly of polylines.value) {
        if (poly.length < 2) continue
        ctx.beginPath()
        const [x0, y0] = poly[0]
        let px = x0 * scale
        let py = (flipY.value ? y0 : (box.value - y0)) * scale // canvas Y hacia abajo
        ctx.moveTo(px, py)
        for (let i = 1; i < poly.length; i++) {
            const [x, y] = poly[i]
            const cx = x * scale
            const cy = (flipY.value ? y : (box.value - y)) * scale
            ctx.lineTo(cx, cy)
        }
        ctx.stroke()
    }
}

async function refresh() {
    try {
        const { data } = await axios.post(`${API}/polylines`, {
            text: text.value,
            font: font.value,
            size: size.value,
            box: box.value,
            margin: margin.value,
            steps: steps.value,
            flip_y: flipY.value
        })
        polylines.value = data.polylines
        await nextTick()
        draw()
    } catch (e) {
        alert('Error: ' + (e.response?.data?.detail || e.message))
    }
}

async function downloadGcode() {
    try {
        const { data } = await axios.post(`${API}/gcode`, {
            text: text.value,
            font: font.value,
            size: size.value,
            box: box.value,
            margin: margin.value,
            steps: steps.value,
            feed: feed.value,
            rapid: rapid.value,
            flip_y: flipY.value,
            decimals: 2
        })
        const blob = new Blob([data.gcode.join('\n')], { type: 'text/plain' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `plot_${Date.now()}.gcode`
        a.click()
        URL.revokeObjectURL(url)
    } catch (e) {
        alert('Error: ' + (e.response?.data?.detail || e.message))
    }
}

async function loadPorts() {
    try {
        const { data } = await axios.get(`${API}/ports`)
        ports.value = data.ports
        if (!port.value && ports.value.length) port.value = ports.value[0]
    } catch (e) {
        ports.value = []
    }
}

async function sendToPlotter() {
    if (!port.value) {
        alert('Selecciona un puerto primero')
        return
    }
    log.value = []
    try {
        const { data } = await axios.post(`${API}/send`, {
            text: text.value,
            font: font.value,
            size: size.value,
            box: box.value,
            margin: margin.value,
            steps: steps.value,
            feed: feed.value,
            rapid: rapid.value,
            flip_y: flipY.value,
            decimals: 2,
            port: port.value,
            baud: baud.value,
            wait_ok: true
        })
        log.value = data.log
    } catch (e) {
        log.value = [e.response?.data?.detail || e.message]
    }
}

// Auto-refresh al cambiar inputs (debounce simple)
let t
watch([text, size, box, margin, steps, flipY, font], () => {
    clearTimeout(t)
    t = setTimeout(refresh, 250)
})

onMounted(async () => {
    await refresh()
    await loadPorts()
})
</script>

<style scoped>
.app {
    max-width: 1000px;
    margin: 0 auto;
    padding: 16px;
    font-family: system-ui, -apple-system, Segoe UI, Roboto, Ubuntu, Cantarell, Noto Sans, sans-serif;
}

h1 {
    margin-bottom: 8px;
}

.controls,
.io {
    display: grid;
    grid-template-columns: repeat(6, minmax(120px, 1fr));
    gap: 8px;
    align-items: end;
}

.controls label,
.io label {
    display: block;
    font-size: 12px;
    color: #444;
    margin-bottom: 4px;
}

.preview {
    margin: 16px 0;
    border: 1px solid #ccc;
    padding: 8px;
    width: fit-content;
    background: #fafafa;
}

.buttons {
    display: flex;
    gap: 8px;
    align-items: center;
}

.serial {
    display: contents;
}

input,
select,
button {
    padding: 6px 8px;
}

button {
    background: #0a84ff;
    color: white;
    border: none;
    border-radius: 6px;
    cursor: pointer;
}

button:hover {
    filter: brightness(0.95);
}

canvas {
    background: #fff;
}

.log {
    background: #111;
    color: #0f0;
    padding: 8px;
    max-height: 200px;
    overflow: auto;
    grid-column: 1 / -1;
}
</style>