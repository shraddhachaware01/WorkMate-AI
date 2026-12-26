import { useState } from 'react'
import { api, message, useLoad } from '../api'
import { Badge, Empty, Load, Notice, Table, Title } from '../components/ui'

export default function Approvals() {
  const [status, setStatus] = useState('pending')
  const state = useLoad(`/hr/leave?status=${status}`)
  const [notes, setNotes] = useState({})
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)

  async function decide(id, decision) {
    setBusy(true)
    try {
      await api.post(`/hr/leave/${id}/decision`, { decision, note: notes[id] || '' })
      setNotice({ ok: true, text: `Request #${id} ${decision}.` })
      await state.reload()
    } catch (e) {
      setNotice({ text: message(e) })
    }
    setBusy(false)
  }

  return (
    <>
      <Title sub="Only HR can decide, and nobody can decide their own request.">Leave Approvals</Title>
      <Notice notice={notice} />
      <div className="mb-4 flex gap-2">
        {['pending', 'approved', 'rejected'].map((s) => (
          <button key={s} className={`${status === s ? 'btn' : 'btn-ghost'} capitalize`} onClick={() => setStatus(s)}>{s}</button>
        ))}
      </div>
      <Load state={state}>{(rows) => (
        <section className="card">
          {rows.length ? (
            <Table head={['Employee', 'Request', 'Reason', status === 'pending' ? 'Decision' : 'Status']}>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="td">{r.employee}</td>
                  <td className="td"><span className="capitalize">{r.leave_type}</span> · {r.days} day(s)<div className="text-muted">{r.start_date} to {r.end_date}</div></td>
                  <td className="td">{r.reason}</td>
                  <td className="td">
                    {status === 'pending' ? (
                      <div className="flex min-w-56 flex-wrap gap-2">
                        <input className="input" aria-label={`Note for request ${r.id}`} placeholder="Note (optional)" maxLength={500}
                          value={notes[r.id] || ''} onChange={(e) => setNotes({ ...notes, [r.id]: e.target.value })} />
                        <button className="btn" disabled={busy} onClick={() => decide(r.id, 'approved')}>Approve</button>
                        <button className="btn-ghost" disabled={busy} onClick={() => decide(r.id, 'rejected')}>Reject</button>
                      </div>
                    ) : <Badge value={r.status} />}
                  </td>
                </tr>
              ))}
            </Table>
          ) : <Empty>No {status} requests.</Empty>}
        </section>
      )}</Load>
    </>
  )
}
