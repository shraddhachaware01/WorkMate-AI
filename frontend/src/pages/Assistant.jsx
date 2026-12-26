import { useEffect, useRef, useState } from 'react'
import { api, message, streamChat, useLoad } from '../api'
import { Badge, Notice, Title } from '../components/ui'

const EXAMPLES = ['How many days can I work from home?', 'What is my leave balance?', 'I want to apply for leave']

function Draft({ draft }) {
  const [item, setItem] = useState(draft)
  const [notice, setNotice] = useState(null)

  async function act(action) {
    try {
      setItem((await api.post(`/leave/${item.id}/${action}`)).data)
      setNotice(null)
    } catch (error) {
      setNotice({ text: message(error) })
    }
  }

  return (
    <div className="mt-3 rounded-lg border border-line bg-raised p-3 text-sm">
      <Notice notice={notice} />
      <p className="mb-1 font-medium"><span className="capitalize">{item.leave_type}</span> leave · {item.days} working day(s) <Badge value={item.status} /></p>
      <p className="text-muted">{item.start_date} to {item.end_date} · {item.reason}</p>
      {item.status === 'draft' && (
        <div className="mt-3 flex gap-2">
          <button className="btn" onClick={() => act('confirm')}>Confirm and submit</button>
          <button className="btn-ghost" onClick={() => act('cancel')}>Discard</button>
        </div>
      )}
    </div>
  )
}

export default function Assistant() {
  const history = useLoad('/conversations')
  const [id, setId] = useState(null)
  const [messages, setMessages] = useState([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState(null)
  const end = useRef(null)
  const categories = useLoad('/categories')
  const [category, setCategory] = useState('')
  const [draftText, setDraftText] = useState('')

  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [messages, busy, draftText])

  async function open(conversationId) {
    setNotice(null)
    setId(conversationId)
    setMessages([])
    if (!conversationId) return
    try {
      setMessages((await api.get(`/conversations/${conversationId}`)).data)
    } catch (error) {
      setNotice({ text: message(error) })
    }
  }

  async function send(value) {
    const content = value.trim()
    if (!content || busy) return
    setBusy(true)
    setNotice(null)
    setText('')
    setMessages((m) => [...m, { role: 'user', content }])
    try {
      await streamChat({ message: content, conversation_id: id, category: category || null }, (event) => {
        if (event.token) return setDraftText((t) => t + event.token)
        setDraftText('')
        setId(event.conversation_id)
        setMessages((m) => [...m, { role: 'assistant', content: event.reply, meta: event.meta }])
      })
      history.reload()
    } catch (error) {
      setDraftText('')
      setText(content)
      setNotice({ text: message(error) })
      history.reload()
    }
    setBusy(false)
  }

  return (
    <>
      <Title sub="Policy answers cite their source. Leave is submitted only when you press Confirm.">AI Assistant</Title>
      <div className="grid gap-4 lg:grid-cols-[14rem_1fr]">
        <aside className="card max-h-40 space-y-1 overflow-y-auto p-3 lg:max-h-[65vh]">
          <button className="btn-ghost mb-2 w-full" onClick={() => open(null)} disabled={busy}>New chat</button>
          {history.data?.map((c) => (
            <button key={c.id} onClick={() => open(c.id)} disabled={busy} title={c.title}
              className={`block w-full cursor-pointer truncate rounded-md px-2 py-1.5 text-left text-sm ${c.id === id ? 'bg-raised' : 'text-muted'}`}>
              {c.title}
            </button>
          ))}
        </aside>
        <section className="card flex h-[65vh] flex-col">
          <div className="flex-1 space-y-4 overflow-y-auto pr-1" aria-live="polite">
            {!messages.length && (
              <div className="pt-8 text-center">
                <p className="mb-3 text-sm text-muted">Try one of these</p>
                <div className="flex flex-wrap justify-center gap-2">
                  {EXAMPLES.map((e) => <button key={e} className="btn-ghost" onClick={() => send(e)}>{e}</button>)}
                </div>
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={m.role === 'user' ? 'ml-auto w-fit max-w-[85%] rounded-xl bg-accent px-4 py-2 text-sm text-white' : 'max-w-[90%] text-sm'}>
                <p className="whitespace-pre-wrap">{m.content}</p>
                {m.meta?.citations?.map((c) => (
                  <details key={c.number} className="mt-2 rounded-lg border border-line px-3 py-2">
                    <summary className="cursor-pointer text-cyan">[{c.number}] {c.title} v{c.version} · {c.section}{c.page ? ` · page ${c.page}` : ''}</summary>
                    <p className="mt-2 whitespace-pre-wrap text-muted">{c.quote}</p>
                  </details>
                ))}
                {m.meta?.citations?.length > 0 && <p className="mt-1 text-xs text-muted">Evidence match: {m.meta.confidence}</p>}
                {m.meta?.draft && <Draft draft={m.meta.draft} />}
              </div>
            ))}
            {draftText && <p className="max-w-[90%] whitespace-pre-wrap text-sm">{draftText}<span className="text-muted"> (checking citations…)</span></p>}
            {busy && !draftText && <p className="text-sm text-muted">Waiting for reply…</p>}
            <div ref={end} />
          </div>
          <Notice notice={notice} />
          <label className="mt-3 flex items-center gap-2 text-xs text-muted">Search policies in
            <select className="input w-auto py-1" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">All categories</option>
              {categories.data?.map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
          <form className="mt-2 flex gap-2" onSubmit={(e) => { e.preventDefault(); send(text) }}>
            <input className="input" aria-label="Message" placeholder="Ask about a policy or your leave" maxLength={1000}
              value={text} onChange={(e) => setText(e.target.value)} />
            <button className="btn" disabled={busy || !text.trim()}>Send</button>
          </form>
        </section>
      </div>
    </>
  )
}
