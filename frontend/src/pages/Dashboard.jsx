import { Link } from 'react-router-dom'
import { useLoad } from '../api'
import { Badge, Bar, Empty, Load, Table, Title } from '../components/ui'

export default function Dashboard({ user }) {
  const state = useLoad('/me/dashboard')
  return (
    <>
      <Title sub={`${user.title} · ${user.department}`}>Hello, {user.full_name.split(' ')[0]}</Title>
      <Load state={state}>{(data) => {
        const days = Object.values(data.attendance).reduce((a, b) => a + b, 0)
        return (
          <div className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              {data.balances.map((b) => (
                <div key={b.leave_type} className="card">
                  <p className="text-sm capitalize text-muted">{b.leave_type} leave</p>
                  <p className="mt-1 text-3xl font-semibold">{b.available}<span className="text-base text-muted"> / {b.allocated}</span></p>
                  <p className="mt-1 text-xs text-muted">{b.pending} days pending</p>
                </div>
              ))}
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <section className="card space-y-3">
                <h2 className="font-medium">Attendance, last {days || 0} working days</h2>
                {days ? Object.entries(data.attendance).map(([k, v]) => <Bar key={k} label={k} value={v} max={days} note={`${v} days`} />)
                  : <Empty>No attendance recorded yet.</Empty>}
              </section>
              <section className="card">
                <h2 className="mb-2 font-medium">Ask WorkMate</h2>
                <p className="mb-4 text-sm text-muted">Get policy answers with sources, check your balance, or prepare a leave request.</p>
                <Link className="btn" to="/assistant">Open assistant</Link>
              </section>
            </div>
            <section className="card">
              <h2 className="mb-2 font-medium">Recent leave requests</h2>
              {data.requests.length ? (
                <Table head={['Type', 'From', 'To', 'Days', 'Status']}>
                  {data.requests.map((r) => (
                    <tr key={r.id}><td className="td capitalize">{r.leave_type}</td><td className="td">{r.start_date}</td>
                      <td className="td">{r.end_date}</td><td className="td">{r.days}</td><td className="td"><Badge value={r.status} /></td></tr>
                  ))}
                </Table>
              ) : <Empty>No leave requests yet.</Empty>}
            </section>
          </div>
        )
      }}</Load>
    </>
  )
}
