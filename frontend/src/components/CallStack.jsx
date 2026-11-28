import Panel from './Panel'

// Rebuild the stack from func/depth: for each depth up to the current one, take the latest step seen at that depth.
export default function CallStack({ steps, idx }) {
  const cur = steps[idx]
  const frames = []
  if (cur) {
    for (let d = 0; d <= (cur.depth ?? 0); d++) {
      for (let i = idx; i >= 0; i--) {
        if ((steps[i].depth ?? 0) === d) { frames.push({ func: steps[i].func ?? '?', depth: d, line: steps[i].line }); break }
      }
    }
  }
  const view = [...frames].reverse()
  return (
    <Panel title="Call stack">
      {!view.length ? <p className="text-muted">Empty.</p> : (
        <ol className="space-y-1.5 font-mono text-lg">
          {view.map((f, i) => (
            <li key={f.depth} className={`rounded px-3 py-1.5 border ${i === 0 ? 'border-amber bg-raised pop' : 'border-line'}`}>
              {f.func === '<module>' ? '<module>' : `${f.func}()`} <span className="text-muted text-base">depth {f.depth}</span>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  )
}
