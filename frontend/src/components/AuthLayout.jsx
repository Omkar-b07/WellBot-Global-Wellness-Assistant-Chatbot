import { api } from '../api'
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, ShieldCheck } from 'lucide-react'
import { Brand, ThemeButton, Password, Note, Age, Language } from '../ui'
import Landscape from './Landscape'

export default function Auth({ register = false, staff = false }) {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [expired] = useState(() => {
    try {
      return sessionStorage.getItem('wellbot-expired')
    } catch {
      return false
    }
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [language, setLanguage] = useState('en')
  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    const data = Object.fromEntries(new FormData(e.currentTarget))
    if (!data.age_group) delete data.age_group
    try {
      await api(staff ? '/admin/login' : register ? '/register' : '/login', 'POST', data)
      try {
        sessionStorage.removeItem('wellbot-expired')
      } catch {
        /* Optional storage */
      }
      navigate(staff ? '/admin/dashboard' : register ? '/login_page?created=1' : '/chat_page', {
        replace: true,
      })
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }
  return (
    <main className="auth">
      <section className="auth-scene">
        <Landscape />
        <div>
          <Brand />
          <h2>WellBot : Global Wellness Assistant Chatbot</h2>
          <p>V2.0 · Privacy-Focused Multilingual Wellness Assistant</p>
        </div>
      </section>
      <section className="auth-panel">
        <header className="between">
          <Link className="inline quiet-link" to="/">
            <ArrowLeft /> Home
          </Link>
          <ThemeButton />
        </header>
        <div className="auth-form">
          <div className="mobile">
            <Brand />
            <small>V2.0 · Privacy-Focused Multilingual Wellness Assistant</small>
          </div>
          {staff && (
            <span className="kicker">
              <ShieldCheck /> Staff access
            </span>
          )}
          <h1>{staff ? 'Administrator sign in' : register ? 'Create your account' : 'Welcome back'}</h1>
          <p>
            {staff
              ? 'Manage knowledge and review activity.'
              : register
                ? 'Choose how you’d like WellBot to reply.'
                : 'Sign in to start a conversation with WellBot.'}
          </p>
          <Note>
            {params.has('created')
              ? 'Account created. Sign in to continue.'
              : params.has('changed')
                ? 'Password changed. Sign in again.'
                : expired
                  ? 'Your session expired. Please sign in again.'
                  : ''}
          </Note>
          <form onSubmit={submit} className="stack">
            <label>
              Email address
              <input
                type="email"
                name="email"
                placeholder="you@example.com"
                autoComplete="email"
                maxLength={120}
                required
              />
            </label>
            <Password newPassword={register} />
            {register && (
              <>
                <Age />
                <label>
                  Reply language
                  <Language value={language} onChange={setLanguage} />
                </label>
                <small>Saved history is off by default. You can change this in privacy settings.</small>
              </>
            )}
            <Note error>{error}</Note>
            <button className="btn primary" type="submit" disabled={busy}>
              {busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}
              <ArrowRight />
            </button>
          </form>
          <p className="center">
            {staff ? (
              <Link to="/login_page">Back to user sign in</Link>
            ) : register ? (
              <>
                Already registered? <Link to="/login_page">Sign in</Link>
              </>
            ) : (
              <>
                New to WellBot? <Link to="/register_page">Create account</Link>
              </>
            )}
          </p>
        </div>
      </section>
    </main>
  )
}
