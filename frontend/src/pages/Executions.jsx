import { useLoad } from '../api'
import { Badge, Empty, Load, Title } from '../components/ui'

export default function Executions({ user }) {
  const state = useLoad('/executions')
  return (
    <>
      <Title sub={user.role === 'hr' ? 'All agent runs. Other people’s message content is hidden.' : 'What the assistant actually did for you.'}>Agent History</Title>
      <Load state={state}>{(rows) => rows.length ? (
        <div className="space-y-3">
          {rows.map((x) => (
            <details key={x.id} className="card">
              <summary className="flex cursor-pointer flex-wrap items-center gap-3 text-sm">
                <strong>#{x.id} {x.agent}</strong><Badge value={x.status} />
                <span className="text-muted">{x.user} · {x.duration_ms} ms</span>
              </summary>
              <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-[9rem_1fr]">
                <dt className="text-muted">Workflow</dt><dd>{x.states.join(' → ')}</dd>
                <dt className="text-muted">Tools called</dt><dd>{x.tools.map((t) => `${t.tool} (${t.ok ? 'ok' : 'refused'}, ${t.ms} ms)`).join(', ') || 'None'}</dd>
                <dt className="text-muted">Tokens</dt><dd>{x.tokens ? `${x.tokens} (${x.prompt_tokens ?? 0} in, ${x.completion_tokens ?? 0} out, ${x.model})` : 'No model used'}</dd>
                <dt className="text-muted">Error</dt><dd>{x.error || 'None'}</dd>
                <dt className="text-muted">Result</dt><dd className="whitespace-pre-wrap">{x.result}</dd>
              </dl>
            </details>
          ))}
        </div>
      ) : <div className="card"><Empty>No agent runs yet. Ask the assistant something.</Empty></div>}</Load>
    </>
  )
}
