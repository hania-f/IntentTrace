import { useEffect, useRef, useState } from 'react'
import Editor from '@monaco-editor/react'

export default function CodePanel({ code, setCode, currentLine, failLine, children }) {
  const editorRef = useRef(null)
  const decos = useRef(null)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    const ed = editorRef.current
    if (!ed || !ready) return
    const list = []
    if (currentLine && currentLine !== failLine)
      list.push({ range: { startLineNumber: currentLine, startColumn: 1, endLineNumber: currentLine, endColumn: 1 }, options: { isWholeLine: true, className: 'line-current' } })
    if (failLine)
      list.push({ range: { startLineNumber: failLine, startColumn: 1, endLineNumber: failLine, endColumn: 1 }, options: { isWholeLine: true, className: 'line-fail' } })
    decos.current?.set(list)
    if (currentLine) ed.revealLineInCenterIfOutsideViewport(currentLine)
  }, [currentLine, failLine, ready])

  return (
    <div className="flex flex-col h-full gap-3 min-h-0">
      {children.top}
      <div className="flex-1 min-h-[260px] rounded-xl overflow-hidden border border-line">
        <Editor
          height="100%"
          language="python"
          theme="vs-dark"
          value={code}
          onChange={(v) => setCode(v ?? '')}
          onMount={(ed) => { editorRef.current = ed; decos.current = ed.createDecorationsCollection([]); setReady(true) }}
          options={{ fontSize: 16, minimap: { enabled: false }, scrollBeyondLastLine: false, glyphMargin: false, lineNumbersMinChars: 3, fontFamily: '"JetBrains Mono", monospace', padding: { top: 10 } }}
        />
      </div>
      {children.bottom}
    </div>
  )
}
