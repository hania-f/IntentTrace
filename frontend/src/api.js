import { USE_MOCK, API_BASE } from './config'
import sample from './mock/sampleResponse.json'

const MOCK_DEMOS = {
  bst_missing_link: {
    code: `class Node:
    def __init__(self, val):
        self.val = val
        self.left = None
        self.right = None

def insert(root, val):
    if root is None:
        return Node(val)
    if val < root.val:
        root.left = insert(root.left, val)
    else:
        insert(root.right, val)
    return root

root = Node(5)
insert(root, 3)
insert(root, 8)
insert(root, 9)
`,
    intent: 'Insert values into a binary search tree: smaller values go left, larger go right.',
  },
  subsets_no_undo: {
    code: `def subsets(nums):
    result = []
    path = []
    def dfs(i):
        if i == len(nums):
            result.append(list(path))
            return
        path.append(nums[i])
        dfs(i + 1)
        dfs(i + 1)
    dfs(0)
    return result

subsets([1, 2])
`,
    intent: 'Return all subsets of a list of numbers.',
  },
}

async function request(path, opts = {}) {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), 45000)
  try {
    const res = await fetch(`${API_BASE}${path}`, { ...opts, signal: ctrl.signal })
    if (!res.ok) throw new Error(`Backend returned ${res.status}. ${(await res.text()).slice(0, 200)}`)
    return await res.json()
  } catch (e) {
    if (e.name === 'AbortError') throw new Error('The backend took too long to respond.')
    if (e instanceof TypeError) throw new Error(`Could not reach the backend at ${API_BASE}. Is it running?`)
    throw e
  } finally {
    clearTimeout(timer)
  }
}

// Fill missing fields so the UI never crashes on a partial response.
function normalize(r = {}) {
  const t = r.trace || {}
  return {
    trace: { steps: Array.isArray(t.steps) ? t.steps : [], truncated: !!t.truncated, error: t.error ?? null },
    checks: r.checks ?? [],
    failing_step: r.failing_step ?? null,
    failing_check: r.failing_check ?? null,
    offending_nodes: r.offending_nodes ?? [],
    hints: Array.isArray(r.hints) ? r.hints : [],
    source: r.source ?? 'fallback',
  }
}

export async function fetchDemo(id) {
  if (USE_MOCK) return MOCK_DEMOS[id] ?? MOCK_DEMOS.bst_missing_link
  return request(`/demo/${id}`)
}

export async function analyze({ code, intent, demo_id }) {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 700))
    return normalize(sample)
  }
  return normalize(
    await request('/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code, intent, demo_id: demo_id ?? null }),
    }),
  )
}
