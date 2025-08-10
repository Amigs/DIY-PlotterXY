export function dist(a,b){ const dx=a.x-b.x, dy=a.y-b.y; return Math.hypot(dx,dy) }

export function boxFrom(a,b){
  const x = Math.min(a.x,b.x), y = Math.min(a.y,b.y)
  const w = Math.abs(a.x-b.x), h = Math.abs(a.y-b.y)
  return {x,y,w,h}
}

export function triangleFromBox(bb){
  return {
    ax: bb.x + bb.w/2, ay: bb.y + bb.h,
    bx: bb.x,          by: bb.y,
    cx: bb.x + bb.w,   cy: bb.y
  }
}

/** Offset de línea (dos paralelas) */
export function offsetLine(a, b, d) {
  const vx = b.x - a.x, vy = b.y - a.y
  const L = Math.hypot(vx, vy) || 1
  const nx = -vy / L, ny = vx / L // normal
  return [
    [{ x: a.x + nx*d, y: a.y + ny*d }, { x: b.x + nx*d, y: b.y + ny*d }],
    [{ x: a.x - nx*d, y: a.y - ny*d }, { x: b.x - nx*d, y: b.y - ny*d }],
  ]
}

/** Offset de polilínea (promedio de normales) – suficiente para preview */
export function offsetPolyline(pts, d){
  if(pts.length<2) return [pts, pts]
  const dirs = []
  for(let i=0;i<pts.length-1;i++){
    const a=pts[i], b=pts[i+1]
    const vx=b.x-a.x, vy=b.y-a.y
    const L=Math.hypot(vx,vy)||1
    dirs.push({ nx:-vy/L, ny:vx/L })
  }
  const off = (sign)=> pts.map((p,i)=>{
    let nx=0, ny=0
    if(i>0){ nx+=dirs[i-1].nx; ny+=dirs[i-1].ny }
    if(i<dirs.length){ nx+=dirs[i].nx; ny+=dirs[i].ny }
    const L=Math.hypot(nx,ny)||1
    nx/=L; ny/=L
    return { x:p.x + sign*d*nx, y:p.y + sign*d*ny }
  })
  return [off(+1), off(-1)]
}
