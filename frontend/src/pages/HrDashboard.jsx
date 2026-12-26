import { useLoad } from '../api'
import { Bar, Empty, Load, Table, Title } from '../components/ui'

export default function HrDashboard() {
  const state = useLoad('/hr/summary')
  return (
    <>
      <Title sub="Live counts from the database (synthetic data).">HR Overview</Title>
      <Load state={state}>{(data) => (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-4">
            {[['Employees', data.employees], ['Pending leave', data.leave.pending || 0], ['Approved', data.leave.approved || 0], ['Rejected', data.leave.rejected || 0]].map(([label, value]) => (
              <div key={label} className="card"><p className="text-sm text-muted">{label}</p><p className="mt-1 text-3xl font-semibold">{value}</p></div>
            ))}
          </div>
          <section className="card space-y-3">
            <h2 className="font-medium">Employees by department</h2>
            {data.departments.map((d) => <Bar key={d.name} label={d.name} value={d.count} max={Math.max(...data.departments.map((x) => x.count))} />)}
          </section>
          <section className="card">
            <h2 className="mb-2 font-medium">Recent audit log</h2>
            {data.audit.length ? (
              <Table head={['Time', 'Action', 'Detail']}>
                {data.audit.map((a) => (
                  <tr key={a.id}><td className="td text-muted">{new Date(a.at.endsWith('Z') || a.at.includes('+') ? a.at : a.at + 'Z').toLocaleString()}</td><td className="td">{a.action}</td><td className="td">{a.detail}</td></tr>
                ))}
              </Table>
            ) : <Empty>No activity yet.</Empty>}
          </section>
        </div>
      )}</Load>
    </>
  )
}
