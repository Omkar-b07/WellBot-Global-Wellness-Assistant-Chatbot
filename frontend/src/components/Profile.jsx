import { api } from '../api'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { LockKeyhole, Download, Trash2, ShieldCheck, ArrowRight } from 'lucide-react'
import { Age, Language, Loading, ThemeButton, Confirm, Password, Note } from '../ui'
import Sidebar from './Sidebar'

function Privacy({ history, setHistory, flash }) {
  const [modal, setModal] = useState('')
  const [days, setDays] = useState(history.days)
  function close() {
    setModal('')
  }
  return (
    <>
      <section className="panel stack">
        <h2>
          <LockKeyhole /> Conversation history
        </h2>
        <p>
          History starts off. Turning it on saves future questions and reply references in this
          account’s local database. Questions may contain sensitive health information.
        </p>
        <fieldset className="choices">
          <legend>Keep conversations for</legend>
          {[0, 7, 30].map((n) => (
            <label key={n}>
              <input type="radio" checked={days === n} onChange={() => setDays(n)} name="days" />
              {n ? n + ' days' : 'Off'}
            </label>
          ))}
        </fieldset>
        <small>
          Retention starts with the first saved turn. A shorter period can remove older threads
          immediately. Expired chats are hidden and cleared on the next history visit, export or cleanup
          run.
        </small>
        <div className="actions">
          <button
            className="btn primary"
            disabled={days === history.days}
            onClick={() => setModal('save')}
          >
            Update retention
          </button>
          <button
            className="btn"
            disabled={!history.conversations.length}
            onClick={() => setModal('clear')}
          >
            <Trash2 />
            Delete all chats
          </button>
        </div>
        {!!history.conversations.length && (
          <div>
            <h3>Saved conversations</h3>
            {history.conversations.map((c) => (
              <div className="between saved" key={c.id}>
                <span>{new Date(c.created).toLocaleString()}</span>
                <button
                  className="icon"
                  aria-label="Delete saved conversation"
                  onClick={() => setModal(c.id)}
                >
                  <Trash2 />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
      <section className="panel stack">
        <h2>
          <ShieldCheck /> How WellBot handles data
        </h2>
        <p>
          The WellBot server runs its own Rasa model. Messages go to that server for processing. No
          external AI provider is used. Conversations are never automatically used for training.
        </p>
        <p>
          We retain your email, password hash, preferences, usage events and ratings. Events include
          timing, language and outcome. Topic counts are aggregated separately. Brief topic context may
          remain in server memory after you leave.
        </p>
        <p>
          Deleting chats leaves account and usage records intact. Device access, backups and browser
          extensions can affect privacy. Avoid sharing identifying details.
        </p>
        <p>
          WellBot provides general information. It cannot diagnose a condition, prescribe treatment or
          handle emergencies.
        </p>
      </section>
      <section className="panel stack">
        <h2>Manage your data</h2>
        <p>
          Download your profile, saved history, usage events and feedback in a JSON file. Keep this file
          private.
        </p>
        <div className="actions">
          <button className="btn" onClick={() => setModal('export')}>
            <Download />
            Export my data
          </button>
          <button className="btn text-danger" onClick={() => setModal('delete')}>
            <Trash2 />
            Delete account
          </button>
        </div>
      </section>
      {modal === 'save' && (
        <Confirm
          title={days ? 'Save future conversations?' : 'Turn off history?'}
          close={close}
          label={days ? 'I agree, save chats' : 'Turn off and delete'}
          danger={!days}
          action={async () => {
            setHistory(await api('/api/history', 'PUT', { days, consent: !!days }))
            flash('History preferences updated.')
          }}
        >
          <p>
            {days
              ? `Keep future threads for up to ${days} days, including their question text. Existing expiry dates can shorten but will never be extended.`
              : 'All saved chats will be permanently removed. Future conversations will stay off the history list.'}
          </p>
        </Confirm>
      )}
      {modal === 'export' && (
        <Confirm
          title="Export personal data"
          label="Download JSON"
          close={close}
          action={async (data) => {
            const body = await api('/api/account/export', 'POST', data)
            const link = document.createElement('a')
            link.href = URL.createObjectURL(
              new Blob([JSON.stringify(body, null, 2)], { type: 'application/json' }),
            )
            link.download = 'wellbot-export.json'
            link.click()
            setTimeout(() => URL.revokeObjectURL(link.href), 10000)
          }}
        >
          <Password label="Current password" />
        </Confirm>
      )}
      {modal === 'delete' && (
        <Confirm
          title="Delete account permanently?"
          label="Delete my account"
          danger
          close={close}
          action={async (data) => {
            await api('/api/account', 'DELETE', data)
            location.replace('/')
          }}
        >
          <p>
            This deletes your sign-in, saved chats, linked usage events and ratings. Aggregate counts
            and older backups can remain. This cannot be undone.
          </p>
          <Password label="Current password" />
          <label>
            Type DELETE to confirm
            <input name="confirmation" required pattern="DELETE" autoComplete="off" />
          </label>
        </Confirm>
      )}
      {modal && !['save', 'delete', 'export'].includes(modal) && (
        <Confirm
          title={modal === 'clear' ? 'Delete all saved chats?' : 'Delete this saved chat?'}
          close={close}
          label="Delete permanently"
          danger
          action={async () => {
            await api('/api/history' + (modal === 'clear' ? '' : '/' + modal), 'DELETE')
            setHistory(await api('/api/history'))
            flash('Saved history updated.')
          }}
        >
          <p>This cannot be undone.</p>
        </Confirm>
      )}
    </>
  )
}

export default function Profile({ privacy = false }) {
  const [p, setProfile] = useState(null)
  const [history, setHistory] = useState(null)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [password, setPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    api(privacy ? '/api/history' : '/profile')
      .then(privacy ? setHistory : setProfile)
      .catch((e) => setError(e.message))
  }, [privacy])
  async function save(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    setMessage('')
    const data = Object.fromEntries(new FormData(e.currentTarget))
    try {
      await api('/profile', 'PUT', data)
      setMessage('Profile saved.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Sidebar>
      <main className="settings-scroll">
        <div className="settings stack">
          <h1>{privacy ? 'Privacy & data' : 'Profile & settings'}</h1>
          <Note>{message}</Note>
          <Note error>{error}</Note>
          {privacy
            ? history && <Privacy history={history} setHistory={setHistory} flash={setMessage} />
            : p && (
                <>
                  <form className="panel stack" onSubmit={save}>
                    <div className="actions">
                      <span className="avatar">{p.email.slice(0, 1).toUpperCase()}</span>
                      <div className="identity">
                        <strong>{p.email}</strong>
                        <small>Personal account</small>
                      </div>
                    </div>
                    <Age value={p.age_group} />
                    <label>
                      Reply language
                      <Language
                        value={p.preferred_language}
                        onChange={(v) => setProfile({ ...p, preferred_language: v })}
                      />
                    </label>
                    <button className="btn primary start" disabled={busy}>
                      {busy ? 'Saving…' : 'Save changes'}
                    </button>
                  </form>
                  <section className="panel stack">
                    <h2>Appearance & security</h2>
                    <div className="between">
                      <span>Theme on this device</span>
                      <ThemeButton full />
                    </div>
                    <button className="nav-item" onClick={() => setPassword(true)}>
                      <LockKeyhole />
                      Change password
                      <ArrowRight />
                    </button>
                    <Link className="nav-item" to="/privacy">
                      <ShieldCheck />
                      Privacy & data
                      <ArrowRight />
                    </Link>
                  </section>
                  {password && (
                    <Confirm
                      title="Change password"
                      close={() => setPassword(false)}
                      label="Change password"
                      action={async (data) => {
                        if (data.new_password !== data.repeat)
                          throw new Error('New passwords do not match.')
                        await api('/api/account/password', 'POST', data)
                        location.replace('/login_page?changed=1')
                      }}
                    >
                      <Password label="Current password" />
                      <Password name="new_password" label="New password" newPassword />
                      <Password name="repeat" label="Confirm new password" newPassword />
                      <small>Changing your password signs you out on all devices.</small>
                    </Confirm>
                  )}
                </>
              )}
          {!error && !history && !p && <Loading />}
        </div>
      </main>
    </Sidebar>
  )
}
