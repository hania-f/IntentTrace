import { useCallback, useEffect, useMemo, useState } from 'react'
import { analyze, fetchDemo } from './api'
import CodePanel from './components/CodePanel'
import GraphPanel from './components/GraphPanel'
import StepControls from './components/StepControls'
import VariablesPanel from './components/VariablesPanel'
import CallStack from './components/CallStack'
import Diagnosis from './components/Diagnosis'
import StateView from './components/StateView'
import { hasGraph, buildCallTree } from './callTree'
import { prevInFrame } from './stateUtil'
import { EXAMPLES } from './examples'

const DEMOS = [
  { id: 'bst_missing_link', label: 'BST missing link' },
  { id: 'subsets_no_undo', label: 'Subsets no undo' },
]

function failIdxSafe(data, steps) {
  if (data?.failing_step == null) return -1
  const i = steps.findIndex((st) => st.step === data.failing_step)
  return i >= 0 ? i : Math.min(data.failing_step, steps.length - 1)
}

export default function App() {
  const [code, setCode] = useState('')
  const [intent, setIntent] = useState('')
  const [demoId, setDemoId] = useState('bst_missing_link')
  const [demoSrc, setDemoSrc] = useState(null)
  const [data, setData] = useState(null)
  const [idx, setIdx] = useState(0)
  const [revealed, setRevealed] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [view, setView] = useState('structure')

  const clearResults = () => { setData(null); setIdx(0); setRevealed(0); setError(null) }

  const loadDemo = useCallback(async (id) => {
    clearResults()
    try {
      const d = id.startsWith('ex:') ? EXAMPLES[id] : await fetchDemo(id)
      setCode(d?.code ?? ''); setIntent(d?.intent ?? ''); setDemoId(id); setDemoSrc(id.startsWith('ex:') ? null : d)
    } catch (e) { setError(e.message) }
  }, [])

  useEffect(() => { loadDemo('bst_missing_link') }, [loadDemo])

  const run = async () => {
    setLoading(true); setError(null)
    try {
      const res = await analyze({ code, intent, demo_id: demoSrc && demoSrc.code === code ? demoId : null })
      setData(res); setIdx(0); setRevealed(0)
      setView(hasGraph(res.trace.steps) ? 'structure' : 'state')
    } catch (e) { setError(e.message) } finally { setLoading(false) }
  }

  const steps = data?.trace?.steps ?? []
  const canStructure = hasGraph(steps)
  const canCalls = steps.some((st) => st.event === 'call' && st.func !== '<module>')
  const callSteps = useMemo(() => (canCalls ? buildCallTree(steps) : []), [steps, canCalls])
  const failParams = data?.checks?.find((c) => c.name === data?.failing_check)?.params ?? {}
  const hotVar = idx === failIdxSafe(data, steps) ? failParams.var_name ?? failParams.root_var : null
  const cur = steps[Math.min(idx, Math.max(steps.length - 1, 0))]
  const failIdx = useMemo(() => {
    if (data?.failing_step == null) return null
    const i = steps.findIndex((s) => s.step === data.failing_step)
    return i >= 0 ? i : Math.min(data.failing_step, steps.length - 1)
  }, [data, steps])
  // Runtime and syntax errors: the traceback line ("(line N)") is more accurate than the step's line.
  const errLine = Number(/\(line (\d+)\)/.exec(data?.trace?.error ?? '')?.[1]) || null
  const stepLine = failIdx != null ? steps[failIdx]?.line : null
  const failLine = data?.failing_check === 'no_runtime_error' || (!steps.length && errLine) ? errLine ?? stepLine : stepLine

  // Arrow keys step through the trace (ignored while typing or inside the editor).
  useEffect(() => {
    const onKey = (e) => {
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
      const t = e.target
      if (t.tagName === 'TEXTAREA' || t.tagName === 'INPUT' || t.tagName === 'SELECT' || t.closest?.('.monaco-editor')) return
      e.preventDefault()
      setIdx((i) => Math.max(0, Math.min(steps.length - 1, i + (e.key === 'ArrowRight' ? 1 : -1))))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [steps.length])

  const top = (
    <div className="flex items-center gap-3">
      <label htmlFor="demo" className="text-muted">Load demo</label>
      <select id="demo" value={demoId} onChange={(e) => loadDemo(e.target.value)}
        className="flex-1 rounded-lg bg-raised border border-line px-3 py-2 text-lg">
        <optgroup label="Backend demos">{DEMOS.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}</optgroup>
        <optgroup label="Custom code examples">{Object.entries(EXAMPLES).map(([id, e]) => <option key={id} value={id}>{e.label}</option>)}</optgroup>
      </select>
    </div>
  )
  const bottom = (
    <div className="space-y-2">
      <label htmlFor="intent" className="font-semibold">What should this code do?</label>
      <textarea id="intent" rows={3} placeholder="Say what must be true, e.g. nums should end up sorted" value={intent} onChange={(e) => setIntent(e.target.value)}
        className="w-full rounded-lg bg-panel border border-line p-3 text-lg resize-none" />
      <button onClick={run} disabled={loading || !code.trim()}
        className="w-full rounded-lg bg-amber text-ink font-bold text-lg py-3 disabled:opacity-60 hover:brightness-110 transition">
        {loading ? 'Tracing your code...' : 'Run'}
      </button>
      {error && <p className="rounded-lg border border-alert bg-alert/10 p-3">{error}</p>}
    </div>
  )

  return (
    <div className="min-h-full lg:h-full flex flex-col">
      <header className="flex items-center justify-between px-5 py-3 border-b border-line">
        <h1 className="text-2xl font-bold tracking-tight">IntentTrace</h1>
        <button onClick={() => loadDemo('bst_missing_link')} className="px-4 py-2 rounded-lg bg-raised border border-line font-semibold hover:bg-line transition-colors">Reset</button>
      </header>
      <main className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[minmax(380px,1.1fr)_minmax(420px,1.4fr)_minmax(340px,1fr)] gap-4 p-4">
        <div className="min-h-0">
          <CodePanel code={code} setCode={setCode} currentLine={cur?.line} failLine={failLine}>{{ top, bottom }}</CodePanel>
        </div>
        <div className="flex flex-col gap-4 min-h-0">
          <div className="flex gap-2">
            {[['structure', 'Structure', canStructure], ['state', 'Variables', true], ['calls', 'Call tree', canCalls]].map(([id, label, ok]) => (
              <button key={id} disabled={!ok} onClick={() => setView(id)}
                className={`px-4 py-1.5 rounded-lg border font-semibold disabled:opacity-35 ${view === id ? 'bg-amber text-ink border-amber' : 'bg-raised border-line hover:bg-line'}`}>{label}</button>
            ))}
          </div>
          <div className="flex-1 min-h-[320px]">
            {view === 'state' || !steps.length
              ? <StateView steps={steps} idx={idx} hotVar={hotVar} />
              : <GraphPanel key={view} steps={view === 'calls' ? callSteps : steps} idx={idx} mode={view === 'calls' ? 'calls' : 'structure'} offending={data?.offending_nodes} />}
          </div>
          <StepControls steps={steps} idx={idx} setIdx={setIdx} failIdx={failIdx} />
        </div>
        <div className="space-y-4 lg:overflow-y-auto min-h-0">
          <VariablesPanel step={cur} prevStep={prevInFrame(steps, idx)} idx={idx} />
          <CallStack steps={steps} idx={idx} />
          <Diagnosis data={data} revealed={revealed} setRevealed={setRevealed}
            onJump={() => failIdx != null && setIdx(failIdx)} />
        </div>
      </main>
    </div>
  )
}
