/** Carga fuentes del backend en el navegador para que el canvas las use. */
export async function loadFontFaces(fonts) {
  if (!Array.isArray(fonts)) return
  const loads = fonts.map(async f => {
    try {
      // CSS FontFace: url + format
      const ff = new FontFace(f.family, `url(${f.url}) format('${f.format || 'truetype'}')`)
      await ff.load()
      document.fonts.add(ff)
    } catch (e) {
      console.warn('No se pudo cargar fuente', f, e)
    }
  })
  await Promise.all(loads)
  // Avísale al mundo que ya están listas (el canvas se redibuja)
  document.dispatchEvent(new Event('fonts:ready'))
}
