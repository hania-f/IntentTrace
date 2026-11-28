import { moduleLocals, prevInFrame, same } from '../stateUtil'

const isRef = (v) => v && typeof v === 'object' && !Array.isArray(v) && 'ref' in v

function fmt(v) {
  if (v === null || v === undefined) return 'None'
  if (typeof v === 'boolean') return v ? 'True' : 'False'
  if (typeof v === 'string') return `"${v}"`
  if (isRef(v)) return `→ ${v.ref}`
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}

function ListBoxes({ value, prev, idx }) {
  if (!value.length) return <span className="text-muted text-xl">empty list</span>
  const nums = value.length > 1 && value.every((x) => typeof x === 'number')
  const lo = nums ? Math.min(...value) : 0
  const hi = nums ? Math.max(...value) : 0
  return (
    <div className="flex flex-wrap items-end gap-2">
      {value.map((x, i) => {
        const changed = Array.isArray(prev) && (i >= prev.length || !same(prev[i], x))
        const h = nums ? 12 + ((x - lo) / (hi - lo || 1)) * 78 : 0
        return (
          <div key={`${i}-${changed ? idx : 's'}`} className="flex flex-col items-center gap-1">
            {nums && <div className={`w-10 rounded-t ${changed ? 'bg-mint' : 'bg-line'}`} style={{ height: h }} />}
            <div className={`min-w-[3.25rem] px-2 py-2 text-center rounded border bg-raised font-mono text-2xl ${changed ? 'flash border-mint' : 'border-line'}`}>{fmt(x)}</div>
            <span className="text-sm text-muted">{i}</span>
          </div>
        )
      })}
    </div>
  )
}

function Card({ name, value, prev, hot, idx }) {
  const changed = prev !== undefined && !same(prev, value) && !Array.isArray(value)
  const dict = value && typeof value === 'object' && !Array.isArray(value) && !isRef(value)
  return (
    <div className={`rounded-xl border p-4 ${hot ? 'border-alert bg-alert/10 ring-2 ring-alert/40' : 'border-line bg-panel'}`}>
      <p className="font-mono text-lg text-muted mb-2">{name}</p>
      {Array.isArray(value) ? <ListBoxes value={value} prev={prev} idx={idx} /> : dict ? (
        <div className="space-y-1 font-mono text-xl">
          {Object.entries(value).map(([k, x]) => <div key={k}><span className="text-muted">{k}:</span> {fmt(x)}</div>)}
        </div>
      ) : (
        <span key={changed ? idx : 's'} className={`inline-block px-3 py-1 rounded font-mono text-3xl ${changed ? 'flash' : ''}`}>{fmt(value)}</span>
      )}
    </div>
  )
}

export default function StateView({ steps, idx, hotVar }) {
  const cur = steps[idx]
  if (!cur) return <div className="h-full grid place-items-center text-muted text-lg rounded-xl bg-panel border border-line">Run your code to see its variables here.</div>
  const prev = prevInFrame(steps, idx)?.locals ?? {}
  const mods = moduleLocals(steps, idx)
  const entries = Object.entries(cur.locals ?? {})
  return (
    <div className="h-full overflow-y-auto rounded-xl bg-panel border border-line p-4 space-y-4">
      <p className="text-muted">{cur.func === '<module>' ? 'Top-level variables' : `Inside ${cur.func}()`}</p>
      {!entries.length && <p className="text-muted text-lg">No variables yet.</p>}
      {entries.map(([k, v]) => <Card key={k} name={k} value={v} prev={prev[k]} hot={k === hotVar} idx={idx} />)}
      {mods && Object.keys(mods).length > 0 && (
        <>
          <p className="text-muted pt-2">Top-level variables (outside this call)</p>
          {Object.entries(mods).map(([k, v]) => <Card key={`m-${k}`} name={k} value={v} hot={k === hotVar} idx={idx} />)}
        </>
      )}
    </div>
  )
}
