function need(test,code='invalid') { if (!test) throw Error(code) }
export const vector=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)
export const distance=(a,b)=>Math.hypot(...a.map((n,i)=>n-b[i]))
export async function walk(commands,guard,send,sleep,orientation) {
  // Pace each sample at walking speed. No burst after a stall.
  for (const point of commands) {
    const ms=Math.max(110,Math.ceil(1000*point.delta/1.35))
    await sleep(ms)
    guard()
    await send(point,point.delta*1000/ms)
  }
  await sleep(120)
  guard()
  const end=commands.at(-1)
  await send({...end,yaw:Number.isFinite(orientation)?orientation:end.yaw},0)
}
