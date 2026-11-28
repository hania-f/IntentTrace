const THUMB = 20

export default function StepControls({ steps, idx, setIdx, failIdx }) {
  const n = steps.length
  const last = Math.max(n - 1, 0)
  const label = steps[idx]?.step ?? idx + 1
  const total = steps[last]?.step ?? n
  const btn = 'px-4 py-2 rounded-lg bg-raised border border-line font-semibold disabled:opacity-40 hover:bg-line transition-colors'
  const ratio = failIdx != null && last > 0 ? failIdx / last : 0
  return (
    <div className="rounded-xl bg-panel border border-line p-4 flex items-center gap-4">
      <button className={btn} disabled={idx <= 0} onClick={() => setIdx(idx - 1)} aria-label="Previous step">Prev</button>
      <div className="relative flex-1">
        <input type="range" className="track" min={0} max={last} value={idx} disabled={!n} onChange={(e) => setIdx(+e.target.value)} aria-label="Step" />
        {failIdx != null && n > 1 && (
          <span title="Divergence" className="absolute -top-2 w-1 h-6 rounded bg-alert pointer-events-none"
            style={{ left: `calc(${THUMB / 2}px + (100% - ${THUMB}px) * ${ratio} - 2px)` }} />
        )}
      </div>
      <button className={btn} disabled={idx >= last} onClick={() => setIdx(idx + 1)} aria-label="Next step">Next</button>
      <span className="font-mono text-lg w-36 text-right">Step {n ? label : 0} / {n ? total : 0}</span>
    </div>
  )
}
