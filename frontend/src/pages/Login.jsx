import { useState } from 'react'
import { api, message, useLoad } from '../api'
import { Notice } from '../components/ui'

export default function Login({ onSignIn }) {
  const [register, setRegister] = useState(false)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState(null)
  const departments = useLoad('/departments')

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setNotice(null)
    try {
      const body = Object.fromEntries(new FormData(event.target))
      const { data } = await api.post(register ? '/auth/register' : '/auth/login', body)
      onSignIn(data)
    } catch (error) {
      setNotice({ text: message(error) })
      setBusy(false)
    }
  }

  return (
    <main className="grid min-h-screen place-items-center p-4">
      <form onSubmit={submit} className="card page w-full max-w-sm space-y-4">
        <div>
          <h1 className="text-xl font-semibold">WorkMate <span className="text-cyan">AI</span></h1>
          <p className="text-sm text-muted">{register ? 'Create an employee account' : 'Sign in to your workspace'}</p>
        </div>
        <Notice notice={notice} />
        {register && (
          <>
            <label className="block"><span className="label">Full name</span>
              <input className="input" name="full_name" required minLength={2} autoComplete="name" /></label>
            <label className="block"><span className="label">Department</span>
              <select className="input" name="department" required>
                {departments.data?.map((d) => <option key={d}>{d}</option>)}
              </select></label>
          </>
        )}
        <label className="block"><span className="label">Email</span>
          <input className="input" name="email" type="email" required autoComplete="email" /></label>
        <label className="block"><span className="label">Password</span>
          <input className="input" name="password" type="password" required minLength={register ? 8 : 1}
            autoComplete={register ? 'new-password' : 'current-password'} /></label>
        <button className="btn w-full" disabled={busy}>{busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}</button>
        <button type="button" className="w-full cursor-pointer text-sm text-cyan" onClick={() => { setRegister(!register); setNotice(null) }}>
          {register ? 'I already have an account' : 'Create a new account'}
        </button>
      </form>
    </main>
  )
}
