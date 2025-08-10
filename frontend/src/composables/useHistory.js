export function createHistory(initial = []) {
  const state = { past: [], present: JSON.stringify(initial), future: [] }

  function set(nextArr) {
    state.past.push(state.present)
    state.present = JSON.stringify(nextArr)
    state.future = []
  }

  function undo() {
    if (!state.past.length) return null
    state.future.push(state.present)
    state.present = state.past.pop()
    return JSON.parse(state.present)
  }

  function redo() {
    if (!state.future.length) return null
    state.past.push(state.present)
    state.present = state.future.pop()
    return JSON.parse(state.present)
  }

  function current() { return JSON.parse(state.present) }

  return { set, undo, redo, current }
}
