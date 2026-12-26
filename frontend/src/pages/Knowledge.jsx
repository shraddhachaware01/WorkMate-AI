import { useState } from 'react'
import { api, message, useLoad } from '../api'
import { Empty, Load, Notice, Title } from '../components/ui'

export default function Knowledge({ user }) {
  const state = useLoad('/documents')
  const [open, setOpen] = useState(null)
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)

  async function change(path, text) {
    setBusy(true)
    try {
      await api.post(path)
      setNotice({ ok: true, text })
      setOpen(null)
      await state.reload()
    } catch (e) {
      setNotice({ text: message(e) })
    }
    setBusy(false)
  }

  async function read(id) {
    try { setOpen((await api.get(`/documents/${id}`)).data) } catch (e) { setNotice({ text: message(e) }) }
  }

  async function upload(event) {
    event.preventDefault()
    const form = event.target
    setBusy(true)
    try {
      const { data } = await api.post('/documents', new FormData(form))
      setNotice({ ok: true, text: `Added “${data.title}” (${data.chunks} searchable parts).` })
      form.reset()
      state.reload()
    } catch (e) {
      setNotice({ text: message(e) })
    }
    setBusy(false)
  }

  return (
    <>
      <Title sub="Fictional TechNova policies. The assistant answers only from these.">Knowledge Center</Title>
      <Notice notice={notice} />
      {user.role === 'hr' && (
        <form onSubmit={upload} className="card mb-4 flex flex-wrap items-end gap-3">
          <label className="flex-1"><span className="label">Add a policy (.md, .txt or .pdf, up to 2 MB)</span>
            <input className="input" type="file" name="file" accept=".md,.txt,.pdf" required /></label>
          <label><span className="label">Category</span>
            <select className="input" name="category">{['General', 'HR', 'IT', 'Finance'].map((c) => <option key={c}>{c}</option>)}</select></label>
          <button className="btn" disabled={busy}>{busy ? 'Processing…' : 'Upload'}</button>
          <button type="button" className="btn-ghost" disabled={busy} onClick={() => change('/documents/reindex', 'Search index rebuilt.')}>Re-index</button>
          <p className="w-full text-xs text-muted">Uploading a file with an existing name creates a new version.</p>
        </form>
      )}
      <Load state={state}>{(docs) => (
        <div className="grid gap-4 lg:grid-cols-[18rem_1fr]">
          <div className="card space-y-1 p-3">
            {docs.length ? docs.map((d) => (
              <button key={d.id} onClick={() => read(d.id)}
                className={`block w-full cursor-pointer rounded-md px-3 py-2 text-left text-sm ${open?.id === d.id ? 'bg-raised' : 'text-muted'}`}>
                {d.title}
                <span className="block text-xs text-muted">{d.category} · v{d.version}</span>
              </button>
            )) : <Empty>No documents yet.</Empty>}
          </div>
          <article className="card">
            {open ? <><h2 className="mb-3 font-medium">{open.title} <span className="text-xs text-muted">v{open.version}</span></h2>
              {user.role === 'hr' && <button className="btn-ghost mb-3" disabled={busy} onClick={() => change(`/documents/${open.id}/archive`, 'Document archived.')}>Archive</button>}<pre className="whitespace-pre-wrap font-sans text-sm leading-6">{open.content}</pre></>
              : <Empty>Select a document to read it.</Empty>}
          </article>
        </div>
      )}</Load>
    </>
  )
}
