// For programs with no Node objects (e.g. backtracking on lists), draw the recursion call tree instead.
export const hasGraph = (steps) => steps.some((s) => (s.nodes ?? []).length > 0)

const brief = (locals = {}) =>
  Object.entries(locals)
    .filter(([, v]) => v === null || ['number', 'boolean', 'string'].includes(typeof v))
    .slice(0, 3)
    .map(([k, v]) => `${k}=${v}`)
    .join(', ')

export function buildCallTree(steps) {
  const stack = []
  const nodes = []
  const edges = []
  return steps.map((s) => {
    if (s.event === 'call' && s.func !== '<module>') {
      const id = `c${s.step}`
      nodes.push({ id, type: 'call', label: `${s.func}(${brief(s.locals)})` })
      if (stack.length) edges.push({ from: stack[stack.length - 1], to: id, label: '' })
      stack.push(id)
    }
    const active = stack[stack.length - 1]
    const snap = { ...s, nodes: nodes.map((n) => ({ ...n })), edges: edges.map((e) => ({ ...e })), created_ids: [], active: active ? [active] : [] }
    if (s.event === 'return' && stack.length && s.func !== '<module>') stack.pop()
    return snap
  })
}
