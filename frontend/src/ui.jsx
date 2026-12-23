import { createContext, useContext, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Eye, EyeOff, LoaderCircle, Moon, Sun, X, Leaf, ChevronLeft, ChevronRight } from 'lucide-react'

const Theme = createContext()
export function ThemeProvider({ children }) {
  const [mode, setMode] = useState(() => document.documentElement.dataset.theme || 'light')
  function change(value) {
    document.documentElement.dataset.theme = value
    setMode(value)
    try {
      localStorage.setItem('wellbot-theme', value)
    } catch {
      /* Session only */
    }
  }
  return <Theme.Provider value={{ mode, change }}>{children}</Theme.Provider>
}
export function ThemeButton({ full = false }) {
  const { mode, change } = useContext(Theme)
  const next = mode === 'light' ? 'dark' : 'light'
  return (
    <button
      className={full ? 'nav-item' : 'icon'}
      type="button"
      aria-label={`Switch to ${next} mode`}
      title={`Switch to ${next} mode`}
      onClick={() => change(next)}
    >
      {next === 'dark' ? <Moon /> : <Sun />}
      {full && (next === 'dark' ? 'Dark mode' : 'Light mode')}
    </button>
  )
}
export function Mark() {
  return (
    <svg className="mark" viewBox="0 0 40 40" aria-hidden="true">
      <rect x="0" y="0" width="40" height="40" rx="12" fill="currentColor" />
      <path
        d="M19 31Q3 28 7 12Q19 15 19 26Q19 15 32 8Q36 27 21 31L28 16Q21 24 20 31Q16 23 11 19Z"
        fill="var(--on)"
      />
    </svg>
  )
}
export function Brand() {
  return (
    <Link to="/" className="brand" aria-label="WellBot home" title="WellBot : Global Wellness Assistant Chatbot · V2.0">
      <Mark />
      WellBot
    </Link>
  )
}
export function Note({ children, error = false }) {
  return children ? (
    <p className={error ? 'notice error' : 'notice'} role={error ? 'alert' : 'status'}>
      {children}
    </p>
  ) : null
}
export function Loading({ label = 'Loading…' }) {
  return (
    <span className="inline" role="status">
      <LoaderCircle className="spin" />
      {label}
    </span>
  )
}
export function Password({ label = 'Password', name = 'password', newPassword = false }) {
  const [show, toggle] = useState(false)
  return (
    <div className="field">
      <label htmlFor={name}>{label}</label>
      <div className="password">
        <input
          id={name}
          name={name}
          type={show ? 'text' : 'password'}
          required
          minLength={newPassword ? 8 : 1}
          maxLength={128}
          placeholder={newPassword ? 'At least 8 characters' : 'Enter your password'}
          autoComplete={newPassword ? 'new-password' : 'current-password'}
        />
        <button
          type="button"
          className="icon"
          aria-label={`${show ? 'Hide' : 'Show'} ${label.toLowerCase()}`}
          onClick={() => toggle(!show)}
        >
          {show ? <EyeOff /> : <Eye />}
        </button>
      </div>
    </div>
  )
}
export function Language({ value, onChange, disabled = false }) {
  return (
    <select
      value={value}
      disabled={disabled}
      aria-label="Reply language"
      name="preferred_language"
      onChange={(e) => onChange(e.target.value)}
    >
      <option value="en">English</option>
      <option value="hi" lang="hi">
        हिन्दी
      </option>
    </select>
  )
}
export function Age({ value }) {
  return (
    <label>
      Age group <span className="quiet">(optional)</span>
      <select name="age_group" id="age_group" defaultValue={value || ''}>
        <option value="">Prefer not to say</option>
        {['under_18', '18-24', '25-34', '35-44', '45-54', '55+'].map((age) => (
          <option value={age} key={age}>
            {age === 'under_18' ? 'Under 18' : age}
          </option>
        ))}
      </select>
    </label>
  )
}
export function Dialog({ title, close, children, wide = false }) {
  const el = useRef(null)
  useEffect(() => {
    const dialog = el.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog ref={el} className={wide ? 'wide' : ''} aria-labelledby="dialog-title" onCancel={close}>
      <div className="between">
        <h2 id="dialog-title">{title}</h2>
        <button aria-label="Close" className="icon" type="button" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  )
}
export function Confirm({ title, children, close, action, label = 'Confirm', danger = false }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  return (
    <Dialog title={title} close={close}>
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault()
          setBusy(true)
          try {
            await action(Object.fromEntries(new FormData(e.currentTarget)))
            close()
          } catch (err) {
            setError(err.message)
            setBusy(false)
          }
        }}
      >
        {children}
        <Note error>{error}</Note>
        <div className="actions end">
          <button type="button" className="btn" onClick={close}>
            Cancel
          </button>
          <button className={danger ? 'btn danger' : 'btn primary'} disabled={busy}>
            {busy ? 'Please wait…' : label}
          </button>
        </div>
      </form>
    </Dialog>
  )
}
export function Empty({ title, children }) {
  return (
    <div className="empty">
      <Leaf />
      <strong>{title}</strong>
      {children && <p>{children}</p>}
    </div>
  )
}
export function Pager({ count, page, setPage, size }) {
  const last = Math.ceil(count / size)
  if (last < 2) return null
  return (
    <div className="actions pager">
      <span>
        Page {page + 1} of {last}
      </span>
      <button
        className="icon"
        aria-label="Previous page"
        disabled={!page}
        onClick={() => setPage(page - 1)}
      >
        <ChevronLeft />
      </button>
      <button
        className="icon"
        aria-label="Next page"
        disabled={page >= last - 1}
        onClick={() => setPage(page + 1)}
      >
        <ChevronRight />
      </button>
    </div>
  )
}
