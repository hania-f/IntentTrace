export default function Panel({ title, right, children, className = '' }) {
  return (
    <section className={`rounded-xl bg-panel border border-line ${className}`}>
      <header className="flex items-center justify-between px-4 py-3 border-b border-line">
        <h2 className="font-semibold text-lg">{title}</h2>
        {right}
      </header>
      <div className="p-4">{children}</div>
    </section>
  )
}
