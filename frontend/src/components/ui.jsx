export function Title({ children, sub }) {
  return (
    <header className="mb-6">
      <h1 className="text-2xl font-semibold tracking-tight">{children}</h1>
      {sub && <p className="mt-1 text-sm text-muted">{sub}</p>}
    </header>
  )
}

export function Load({ state, children }) {
  if (state.error)
    return (
      <div className="card text-sm text-bad" role="alert">
        {state.error} <button className="btn-ghost ml-3" onClick={state.reload}>Try again</button>
      </div>
    )
  if (!state.data) return <div className="card animate-pulse text-sm text-muted">Loading…</div>
  return children(state.data)
}

export const Empty = ({ children }) => <p className="py-6 text-center text-sm text-muted">{children}</p>

export function Notice({ notice }) {
  if (!notice) return null
  return (
    <p role="status" className={`mb-4 rounded-lg border px-3 py-2 text-sm ${notice.ok ? 'border-ok text-ok' : 'border-bad text-bad'}`}>
      {notice.text}
    </p>
  )
}

const TONES = {
  approved: 'text-ok', completed: 'text-ok', pending: 'text-warn', waiting: 'text-warn',
  draft: 'text-cyan', rejected: 'text-bad', failed: 'text-bad', cancelled: 'text-muted',
}
export const Badge = ({ value }) => (
  <span className={`inline-block rounded-full border border-current px-2 py-0.5 text-xs capitalize ${TONES[value] || 'text-muted'}`}>
    {value}
  </span>
)

export const Table = ({ head, children }) => (
  <div className="overflow-x-auto">
    <table className="w-full min-w-[36rem]">
      <thead><tr>{head.map((h, i) => <th key={i} className="th">{h}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>
)

export function Bar({ label, value, max, note }) {
  return (
    <div>
      <div className="mb-1 flex justify-between text-sm">
        <span className="capitalize">{label}</span>
        <span className="text-muted">{note ?? value}</span>
      </div>
      <div className="h-2 rounded-full bg-raised">
        <div className="h-2 rounded-full bg-accent" style={{ width: `${max ? (value / max) * 100 : 0}%` }} />
      </div>
    </div>
  )
}
