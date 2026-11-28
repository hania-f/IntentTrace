export const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)

// Previous snapshot of the SAME frame (so entering/leaving a call is not shown as "everything changed").
export function prevInFrame(steps, idx) {
  const cur = steps[idx]
  if (!cur || cur.event === 'call') return undefined
  for (let i = idx - 1; i >= 0; i--) {
    if (steps[i].depth === cur.depth && steps[i].func === cur.func) return steps[i]
  }
  return undefined
}

// Module-level variables while a function is running (latest snapshot at the outermost depth).
export function moduleLocals(steps, idx) {
  const cur = steps[idx]
  if (!cur) return null
  const top = Math.min(...steps.map((s) => s.depth ?? 0))
  if ((cur.depth ?? 0) <= top) return null
  for (let i = idx; i >= 0; i--) if ((steps[i].depth ?? 0) === top) return steps[i].locals ?? {}
  return null
}
