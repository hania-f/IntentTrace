import Panel from './Panel'

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)

function Prim({ v }) {
  if (v === null || v === undefined) return <span className="text-muted">None</span>
  if (typeof v === 'boolean') return <span className="text-amber">{v ? 'True' : 'False'}</span>
  if (typeof v === 'string') return <span className="text-mint">"{v}"</span>
  if (typeof v === 'object') return <span>{JSON.stringify(v)}</span>
  return <span>{String(v)}</span>
}

function Value({ v, prev, nodeLabel }) {
  if (v && typeof v === 'object' && !Array.isArray(v) && 'ref' in v) {
    const l = nodeLabel(v.ref)
    return <span className="px-2 py-0.5 rounded bg-raised border border-line">{v.ref}{l != null ? ` (${l})` : ''}</span>
  }
  if (Array.isArray(v)) {
    if (!v.length) return <span className="text-muted">[ ] empty</span>
    return (
      <span className="flex flex-wrap gap-1.5">
        {v.map((x, i) => {
          const changed = !Array.isArray(prev) || i >= prev.length || !same(prev[i], x)
          return (
            <span key={`${i}-${changed ? JSON.stringify(x) + Math.random() : 'k'}`}
              className={`min-w-[2.5rem] px-2 py-1 text-center rounded border border-line bg-raised ${changed && prev !== undefined ? 'flash' : ''}`}>
              <Prim v={x} />
            </span>
          )
        })}
      </span>
    )
  }
  return <Prim v={v} />
}

export default function VariablesPanel({ step, prevStep, idx }) {  // prevStep = previous snapshot of the same frame
  const locals = step?.locals ?? {}
  const prev = prevStep?.locals ?? {}
  const nodeLabel = (id) => (step?.nodes ?? []).find((n) => n.id === id)?.label
  const entries = Object.entries(locals)
  return (
    <Panel title="Variables">
      {!entries.length ? <p className="text-muted">No variables in this frame.</p> : (
        <dl className="space-y-2 font-mono text-lg">
          {entries.map(([k, v]) => {
            const changed = prevStep && !same(prev[k], v) && !Array.isArray(v)
            return (
              <div key={`${k}-${changed ? idx : 's'}`} className={`flex items-start gap-3 rounded px-2 py-1 ${changed ? 'flash' : ''}`}>
                <dt className="text-muted w-24 shrink-0">{k}</dt>
                <dd className="min-w-0"><Value v={v} prev={prev[k]} nodeLabel={nodeLabel} /></dd>
              </div>
            )
          })}
        </dl>
      )}
    </Panel>
  )
}
