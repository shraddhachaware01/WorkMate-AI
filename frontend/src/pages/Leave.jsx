import { useState } from 'react'
import { api, message, useLoad } from '../api'
import { Badge, Bar, Empty, Load, Notice, Table, Title } from '../components/ui'

export default function Leave() {
  const state = useLoad('/leave')
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)

  async function run(work, success) {
    setBusy(true)
    try {
      await work()
      setNotice({ ok: true, text: success })
      await state.reload()
    } catch (e) {
      setNotice({ text: message(e) })
    }
    setBusy(false)
  }

  function create(event) {
    event.preventDefault()
    const form = event.target
    run(async () => {
      await api.post('/leave/drafts', Object.fromEntries(new FormData(form)))
      form.reset()
    }, 'Draft saved. Check it below, then press Submit.')
  }

  return (
    <>
      <Title sub="A request is a draft until you submit it. HR makes the final decision.">My Leave</Title>
      <Notice notice={notice} />
      <Load state={state}>{(data) => (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <section className="card space-y-4">
              <h2 className="font-medium">Available balance</h2>
              {data.balances.map((b) => <Bar key={b.leave_type} label={b.leave_type} value={b.available} max={b.allocated} note={`${b.available} of ${b.allocated} days`} />)}
            </section>
            <form onSubmit={create} className="card grid grid-cols-2 gap-3">
              <h2 className="col-span-2 font-medium">New request</h2>
              <label className="col-span-2"><span className="label">Leave type</span>
                <select className="input" name="leave_type">
                  <option value="casual">Casual</option><option value="sick">Sick</option><option value="earned">Earned</option>
                </select></label>
              <label><span className="label">From</span><input className="input" type="date" name="start_date" required /></label>
              <label><span className="label">To</span><input className="input" type="date" name="end_date" required /></label>
              <label className="col-span-2"><span className="label">Reason</span><input className="input" name="reason" required minLength={3} maxLength={500} /></label>
              <button className="btn col-span-2" disabled={busy}>Save draft</button>
            </form>
          </div>
          <section className="card">
            <h2 className="mb-2 font-medium">All requests</h2>
            {data.requests.length ? (
              <Table head={['Type', 'Dates', 'Days', 'Status', 'HR note', 'Action']}>
                {data.requests.map((r) => (
                  <tr key={r.id}>
                    <td className="td capitalize">{r.leave_type}</td>
                    <td className="td">{r.start_date} to {r.end_date}</td>
                    <td className="td">{r.days}</td>
                    <td className="td"><Badge value={r.status} /></td>
                    <td className="td text-muted">{r.note}</td>
                    <td className="td whitespace-nowrap">
                      {r.status === 'draft' && <button className="btn mr-2" disabled={busy} onClick={() => run(() => api.post(`/leave/${r.id}/confirm`), 'Request submitted to HR.')}>Submit</button>}
                      {['draft', 'pending'].includes(r.status) && <button className="btn-ghost" disabled={busy} onClick={() => run(() => api.post(`/leave/${r.id}/cancel`), 'Request cancelled.')}>Cancel</button>}
                    </td>
                  </tr>
                ))}
              </Table>
            ) : <Empty>No leave requests yet.</Empty>}
          </section>
        </div>
      )}</Load>
    </>
  )
}
