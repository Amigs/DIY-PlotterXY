import axios from 'axios'

const baseURL = 'http://localhost:8000'
export const api = axios.create({ baseURL })

export async function getHealth() {
  const { data } = await api.get('/health'); return data
}
export async function getFonts() {
  const { data } = await api.get('/fonts'); return data.fonts || []
}
export async function getPorts() {
  const { data } = await api.get('/ports'); return data.ports || []
}
export async function gcodeFromShapes(payload) {
  const { data } = await api.post('/gcode_from_shapes', payload); return data.gcode
}
export async function sendShapes(payload) {
  const { data } = await api.post('/send_shapes', payload); return data.log
}
