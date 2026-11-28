import { useEffect, useRef } from 'react'
import cytoscape from 'cytoscape'
import dagre from 'cytoscape-dagre'
cytoscape.use(dagre)

const STYLE = [
  { selector: 'node', style: {
      label: 'data(label)', 'font-size': 26, 'font-weight': 700, color: '#e8ecf5', 'font-family': 'Sora, sans-serif',
      'text-valign': 'center', 'text-halign': 'center', width: 70, height: 70,
      'background-color': '#24304f', 'border-width': 4, 'border-color': '#7c89b0',
      'transition-property': 'background-color, border-color, opacity, overlay-opacity', 'transition-duration': '0.3s' } },
  { selector: 'edge', style: {
      width: 3.5, 'line-color': '#7c89b0', 'target-arrow-color': '#7c89b0', 'target-arrow-shape': 'triangle', 'curve-style': 'bezier',
      label: 'data(label)', 'font-size': 20, color: '#98a4c2', 'text-background-color': '#161d2e', 'text-background-opacity': 1, 'text-background-padding': 4 } },
  { selector: '.gone', style: { display: 'none' } },
  { selector: 'node[type="call"]', style: { shape: 'round-rectangle', width: 'label', height: 50, padding: 16, 'font-size': 22 } },
  { selector: 'node.active', style: { 'border-color': '#ffc233', 'border-width': 6 } },
  { selector: 'node.faded', style: { opacity: 0.45, 'border-style': 'dashed', 'border-color': '#98a4c2' } },
  { selector: 'node.new', style: { 'background-color': '#14675d', 'border-color': '#3dd9c4' } },
  { selector: 'node.offending', style: { 'background-color': '#6b1d2a', 'border-color': '#ff4d5e', opacity: 1, 'overlay-color': '#ff4d5e', 'overlay-padding': 14, 'overlay-opacity': 0.12 } },
  { selector: 'node.offending.pulse', style: { 'overlay-opacity': 0.4 } },
]

export default function GraphPanel({ steps, idx, offending, mode = 'structure' }) {
  const el = useRef(null)
  const cy = useRef(null)

  useEffect(() => {
    const c = cytoscape({ container: el.current, style: STYLE, minZoom: 0.3, maxZoom: 2.5, boxSelectionEnabled: false })
    cy.current = c
    const pulse = setInterval(() => c.nodes('.offending').toggleClass('pulse'), 800)
    const onResize = () => { c.resize(); c.fit(undefined, 50) }
    window.addEventListener('resize', onResize)
    return () => { clearInterval(pulse); window.removeEventListener('resize', onResize); c.destroy() }
  }, [])

  // Layout ONCE per trace over the union of every node/edge, so positions never move between steps.
  useEffect(() => {
    const c = cy.current
    c.elements().remove()
    const nodes = new Map(), edges = new Map()
    steps.forEach((s) => {
      ;(s.nodes ?? []).forEach((n) => nodes.set(n.id, n))
      ;(s.edges ?? []).forEach((e) => edges.set(`${e.from}>${e.to}:${e.label ?? ''}`, e))
    })
    c.add([...nodes.values()].map((n) => ({ group: 'nodes', classes: 'gone', data: { id: n.id, label: String(n.label ?? n.id), type: n.type } })))
    c.add([...edges.entries()].filter(([, e]) => nodes.has(e.from) && nodes.has(e.to))
      .map(([id, e]) => ({ group: 'edges', classes: 'gone', data: { id, source: e.from, target: e.to, label: e.label ?? '' } })))
    if (nodes.size) c.layout({ name: 'dagre', rankDir: 'TB', nodeSep: 70, rankSep: 90, animate: false }).run()
    c.resize(); c.fit(undefined, 60)
  }, [steps])

  useEffect(() => {
    const c = cy.current
    const s = steps[idx]
    if (!c || !s) return
    const prevIds = new Set((steps[idx - 1]?.nodes ?? []).map((n) => n.id))
    const here = new Map((s.nodes ?? []).map((n) => [n.id, n]))
    const edgeKeys = new Set((s.edges ?? []).map((e) => `${e.from}>${e.to}:${e.label ?? ''}`))
    const linked = new Set()
    ;(s.edges ?? []).forEach((e) => { linked.add(e.from); linked.add(e.to) })
    Object.values(s.locals ?? {}).forEach((v) => { if (v && typeof v === 'object' && v.ref) linked.add(v.ref) })
    ;(s.active ?? []).forEach((id) => linked.add(id))
    const act = new Set(s.active ?? [])
    const off = new Set(offending ?? [])
    c.batch(() => {
      c.nodes().forEach((n) => {
        const id = n.id(), on = here.has(id)
        n.toggleClass('gone', !on)
        n.toggleClass('faded', on && mode === 'structure' && !linked.has(id))
        n.toggleClass('offending', on && off.has(id))
        n.toggleClass('active', on && act.has(id))
        n.toggleClass('new', on && idx > 0 && !prevIds.has(id))
        if (on) n.data('label', String(here.get(id).label ?? id))
      })
      c.edges().forEach((e) => e.toggleClass('gone', !edgeKeys.has(e.id())))
    })
    const t = setTimeout(() => c.nodes().removeClass('new'), 1100)
    return () => clearTimeout(t)
  }, [steps, idx, offending, mode])

  return (
    <div className="relative h-full min-h-[320px] rounded-xl bg-panel border border-line overflow-hidden">
      <div ref={el} className="absolute inset-0" />
      {!steps.length && <div className="absolute inset-0 grid place-items-center text-muted text-lg">Run your code to see the structure here.</div>}
      {!!steps.length && <p className="absolute left-4 bottom-3 text-sm text-muted">{mode === 'calls' ? 'Recursion call tree. The amber outline is the call running now.' : 'Dashed, faded nodes exist but are not linked into the structure.'}</p>}
    </div>
  )
}
