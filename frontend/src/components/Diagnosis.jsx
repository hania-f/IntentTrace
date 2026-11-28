import { useState } from 'react'
import Panel from './Panel'

const TITLES = ['Where', 'What to look at', 'Explanation', 'Suggested fix']

export default function Diagnosis({ data, onJump, revealed, setRevealed }) {
  const [confirming, setConfirming] = useState(false)
  if (!data) return <Panel title="Diagnosis"><p className="text-muted">Run your code to see the diagnosis.</p></Panel>

  const { trace, failing_step, hints, source } = data
  const badge = source === 'llm' ? 'AI-interpreted' : 'Pre-verified check'
  const badgeEl = <span className="text-sm px-2.5 py-1 rounded-full border border-line text-muted">{badge}</span>
  const hasProblem = failing_step != null || !!trace.error
  const canReveal = hasProblem && revealed < Math.min(4, hints.length)

  const next = () => (revealed === 3 ? setConfirming(true) : setRevealed(revealed + 1))

  return (
    <Panel title="Diagnosis" right={badgeEl}>
      <div className="space-y-3">
        {trace.error && (
          <div className="rounded-lg border border-alert bg-alert/10 p-3 text-lg">
            <p className="font-semibold">Your code raised an error</p>
            <pre className="font-mono text-base whitespace-pre-wrap mt-1">{trace.error}</pre>
          </div>
        )}
        {trace.truncated && failing_step != null && <div className="rounded-lg border border-amber bg-amber/10 p-3">Trace capped at 300 steps.</div>}

        {failing_step != null ? (
          <div className="rounded-lg border border-alert bg-alert/10 p-3 flex items-center justify-between gap-3">
            <span className="text-lg font-semibold">{data.failing_check === 'no_runtime_error' ? 'Error at step' : 'Divergence found at step'} {failing_step}</span>
            <button onClick={onJump} className="px-3 py-1.5 rounded-lg bg-alert text-ink font-semibold hover:brightness-110">Jump to step</button>
          </div>
        ) : trace.error ? null : trace.truncated ? (
          <div className="rounded-lg border border-amber bg-amber/10 p-3 text-lg">No divergence found in the first 300 steps. If your code should have finished by now, check your loop condition for an infinite loop.</div>
        ) : (
          <div className="rounded-lg border border-mint bg-mint/10 p-3 text-lg font-semibold">Your code matches your intent. No divergence found.</div>
        )}
        {hasProblem && (
          <>
            <ul className="space-y-2">
              {[0, 1, 2, 3].map((i) => {
                const open = i < revealed && hints[i] != null
                return (
                  <li key={i} className={`rounded-lg border p-3 ${open ? 'border-amber bg-raised pop' : 'border-line bg-ink/40'}`}>
                    <p className={`font-semibold ${open ? '' : 'text-muted'}`}>{open ? '' : 'Locked: '}Hint {i + 1}, {TITLES[i]}</p>
                    {open && <p className="mt-1 text-lg leading-snug">{hints[i]}</p>}
                  </li>
                )
              })}
            </ul>

            {confirming ? (
              <div className="rounded-lg border border-line p-3 space-y-2">
                <p className="font-semibold">Show me the fix?</p>
                <p className="text-muted text-base">Try the first three hints on your own first. The fix gives the answer away.</p>
                <div className="flex gap-2">
                  <button className="px-3 py-1.5 rounded-lg bg-amber text-ink font-semibold" onClick={() => { setRevealed(4); setConfirming(false) }}>Show the fix</button>
                  <button className="px-3 py-1.5 rounded-lg bg-raised border border-line" onClick={() => setConfirming(false)}>Keep trying</button>
                </div>
              </div>
            ) : (
              <button disabled={!canReveal} onClick={next}
                className="w-full px-4 py-2.5 rounded-lg bg-raised border border-line font-semibold disabled:opacity-40 hover:bg-line transition-colors">
                {canReveal ? 'Reveal next hint' : 'All hints revealed'}
              </button>
            )}
          </>
        )}
      </div>
    </Panel>
  )
}
