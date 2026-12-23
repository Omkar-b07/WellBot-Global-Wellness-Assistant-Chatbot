import { api, missing } from '../api'
import { useEffect, useState } from 'react'
import {
  LayoutDashboard,
  Library,
  ClipboardCheck,
  FlaskConical,
  MessageSquareHeart,
  RefreshCw,
  CalendarDays,
  MessagesSquare,
  CircleCheck,
  CornerDownLeft,
  Timer,
  ArrowRight,
} from 'lucide-react'
import { apiFetch } from '../../static/js/api'
import { Brand, ThemeButton, Note, Loading, Empty, Pager } from '../ui'
import { Logout } from './Sidebar'
import Knowledge from './Knowledge'
import '../admin.css'

const navigation = {
  Overview: LayoutDashboard,
  Knowledge: Library,
  'Review queue': ClipboardCheck,
  Feedback: MessageSquareHeart,
  'NLP evaluation': FlaskConical,
}
const languages = { en: 'English', hi: 'Hindi', mix: 'Hinglish' }
const names = { rasa: 'Rasa', semantic: 'Local retrieval', other: 'Other' }

function Bars({ rows, empty = 'No requests in this period', unit = 'requests' }) {
  const [offset, set] = useState(0)
  const page = Math.max(0, Math.min(Math.ceil(rows.length / 7) - 1, offset))
  const max = Math.max(0, ...rows.map(([, n]) => n))
  if (!max) return <Empty title={empty} />
  return (
    <>
      <ul className="bars">
        {rows.slice(page * 7, page * 7 + 7).map(([name, n]) => (
          <li key={name}>
            <span>{name}</span>
            <progress aria-label={name + ' ' + unit} max={max} value={n} />
            <strong>{n}</strong>
          </li>
        ))}
      </ul>
      <Pager count={rows.length} page={page} setPage={set} size={7} />
    </>
  )
}

function Overview({ data: d, health, navigate }) {
  const [interval, choose] = useState('daily')
  const stats = [
    ['Total chat requests', d.total_chats, MessagesSquare],
    ['Answered', d.answered, CircleCheck],
    ['Fallback rate', d.total_chats ? d.fallback_rate + '%' : '—', CornerDownLeft],
    ['Average latency', d.average_response_ms == null ? '—' : d.average_response_ms + ' ms', Timer],
  ]
  const gaps = d.knowledge.filter(missing).length
  return (
    <>
      <div className="metrics">
        {stats.map(([label, value, Icon]) => (
          <div key={label} className="panel">
            <span className="inline">
              <Icon />
              {label}
            </span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="admin-grid">
        <section className="panel">
          <div className="between">
            <h2>Activity</h2>
            <select
              aria-label="Activity interval"
              value={interval}
              onChange={(e) => choose(e.target.value)}
            >
              <option value="daily">Daily</option>
              <option value="weekly">Weekly</option>
            </select>
          </div>
          <Bars key={interval} rows={Object.entries(d[interval]).reverse()} />
          <small>
            Active {interval === 'daily' ? 'days' : 'weeks starting Monday'} · {d.unsupported}{' '}
            unsupported · {d.clarification} clarifications · {d.failed} failed
          </small>
        </section>
        <section className="panel">
          <h2>Input languages</h2>
          <Bars rows={Object.entries(d.input_languages).map(([k, n]) => [languages[k], n])} />
          <small>
            Estimated from input · Replies in English {d.languages.en} and Hindi {d.languages.hi}
          </small>
        </section>
        <section className="panel">
          <h2>Most requested topics</h2>
          <Bars rows={d.top_topics.map((t) => [t.topic, t.requests])} empty="No topics to display" />
          <small>Top ten matched topics. Normal mode shows at least three requests per topic.</small>
        </section>
        <section className="panel">
          <h2>Knowledge gaps</h2>
          <dl className="pairs">
            <dt>Missing a source</dt>
            <dd>{gaps}</dd>
            <dt>Without approval</dt>
            <dd>{d.knowledge.filter((t) => t.review_status !== 'reviewed').length}</dd>
            <dt>Pending review</dt>
            <dd>{d.knowledge.filter((t) => t.review_status === 'pending').length}</dd>
          </dl>
          <button className="link inline" onClick={() => navigate('Knowledge')}>
            View library <ArrowRight />
          </button>
        </section>
        <section className="panel">
          <h2>Service health</h2>
          {!health ? (
            <Loading label="Checking services…" />
          ) : health.checks ? (
            <dl className="pairs">
              {Object.entries(health.checks).map(([name, ok]) => (
                <div key={name}>
                  <dt>
                    {name === 'rasa' ? 'Rasa' : name === 'actions' ? 'Action server' : 'Database'}
                  </dt>
                  <dd className={'state ' + (ok ? 'reviewed' : 'pending')}>
                    {ok ? 'Ready' : 'Unavailable'}
                  </dd>
                </div>
              ))}
            </dl>
          ) : (
            <Note error>Service checks unavailable.</Note>
          )}
          <small>Model target · {d.model} · Readiness does not verify the loaded archive.</small>
        </section>
        <section className="panel">
          <h2>Feedback</h2>
          <Ratings data={d} />
          <button className="link inline" onClick={() => navigate('Feedback')}>
            View feedback <ArrowRight />
          </button>
        </section>
      </div>
    </>
  )
}

function Ratings({ data }) {
  const [good, bad] = data.chart_feedback_data.data
  return (
    <Bars
      rows={[
        ['Helpful', good],
        ['Unhelpful', bad],
      ]}
      unit="ratings"
      empty="No ratings in this period"
    />
  )
}
function Feedback({ data: d }) {
  const [page, set] = useState(0)
  return (
    <>
      <div className="admin-grid">
        <section className="panel">
          <h2>Feedback distribution</h2>
          <small>
            {d.total_feedback} ratings ·{' '}
            {d.satisfaction_rate == null
              ? 'No helpfulness rate yet'
              : d.satisfaction_rate + '% helpful'}
          </small>
          <Ratings data={d} />
        </section>
        <section className="panel">
          <h2>By retrieval method</h2>
          <dl className="pairs">
            {Object.entries(d.feedback_by_method).map(([k, v]) => (
              <div key={k}>
                <dt>{names[k]}</dt>
                <dd>
                  {v.good} helpful · {v.bad} unhelpful
                </dd>
              </div>
            ))}
          </dl>
        </section>
      </div>
      <section className="panel">
        <h2>Recent ratings</h2>
        <p className="quiet">
          Latest 500 ratings. Topic associations can be unavailable under privacy controls.
        </p>
        {d.feedback_logs.length ? (
          <>
            <table aria-label="Ratings">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Method</th>
                  <th>Topic</th>
                  <th>Rating</th>
                </tr>
              </thead>
              <tbody>
                {d.feedback_logs.slice(page * 10, page * 10 + 10).map((f) => (
                  <tr key={f.id}>
                    <td>{f.timestamp}</td>
                    <td>{names[f.method] || 'Unknown'}</td>
                    <td>{f.topic || 'Unavailable'}</td>
                    <td>{f.rating === 'good' ? 'Helpful' : 'Unhelpful'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pager count={d.feedback_logs.length} size={10} page={page} setPage={set} />
          </>
        ) : (
          <Empty title="No ratings yet" />
        )}
      </section>
      <section className="panel">
        <h2>Versions with unhelpful ratings</h2>
        <Bars
          rows={d.poorly_rated.map((t) => [t.topic + ' · ' + t.intent + ' v' + t.version, t.bad])}
          unit="ratings"
          empty="No linked versions"
        />
      </section>
    </>
  )
}
function Evaluation({ report }) {
  if (!report)
    return (
      <Empty title="Evaluation artifacts unavailable">
        Check the Phase 3 report and frozen test results.
      </Empty>
    )
  return (
    <>
      <p>
        Frozen synthetic test set · {report.date}. The same questions were used for both models. These
        results measure test performance only. They do not establish clinical accuracy or describe live
        usage.
      </p>
      {report.models.map(({ name, languages: rows, digest }) => (
        <section className="panel evaluation" key={name}>
          <div className="between">
            <h2>{name}</h2>
            <span className="state reviewed">{rows.reduce((n, l) => n + l.n, 0)} examples</span>
          </div>
          <table aria-label={name + ' synthetic results'}>
            <thead>
              <tr>
                <th>Language</th>
                <th>Examples</th>
                <th>Answer correctness</th>
                <th>Intent accuracy</th>
                <th>Fallback</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ language, n, values }) => (
                <tr key={language}>
                  <th scope="row">{languages[language]}</th>
                  <td data-label="Examples">{n}</td>
                  <td data-label="Answer correctness">
                    <strong>{values.Answer}%</strong>
                  </td>
                  <td data-label="Intent accuracy">{values.Intent}%</td>
                  <td data-label="Fallback">{values.Fallback}%</td>
                </tr>
              ))}
            </tbody>
          </table>
          <small>SHA-256 · {digest}</small>
        </section>
      ))}
    </>
  )
}

export default function AdminDashboard() {
  const [tab, select] = useState('Overview')
  const [data, setData] = useState(null)
  const [health, setHealth] = useState(null)
  const [range, setRange] = useState('')
  const [version, update] = useState(0)
  const [error, setError] = useState('')
  const [message, note] = useState('')
  const activity = ['Overview', 'Feedback'].includes(tab)
  useEffect(() => {
    let active = true
    setError('')
    setHealth(null)
    setData(null)
    api('/api/admin/dashboard_data?' + range)
      .then((d) => {
        if (active) setData(d)
      })
      .catch((e) => {
        if (active) setError(e.message)
      })
    apiFetch('/ready')
      .then((r) => r.json())
      .then((h) => {
        if (active) setHealth(h)
      })
      .catch(() => {
        if (active) setHealth({})
      })
    return () => {
      active = false
    }
  }, [range, version])
  function refresh(msg = '') {
    note(msg)
    update((v) => v + 1)
  }
  function navigate(v) {
    note('')
    select(v)
    window.scrollTo(0, 0)
  }
  return (
    <div className="admin">
      <aside className="staff-nav">
        <div className="between">
          <Brand />
          <ThemeButton />
        </div>
        <span className="eyebrow">Staff workspace · V2.0</span>
        <nav aria-label="Staff navigation">
          {Object.entries(navigation).map(([name, Icon]) => (
            <button
              key={name}
              className={'nav-item ' + (tab === name ? 'active' : '')}
              aria-current={tab === name ? 'page' : undefined}
              onClick={() => navigate(name)}
            >
              <Icon />
              {name}
              {name === 'Review queue' && data && (
                <span>{data.knowledge.filter((t) => t.review_status === 'pending').length}</span>
              )}
            </button>
          ))}
        </nav>
        <Logout staff />
      </aside>
      <main className="admin-main stack">
        <header className="between">
          <h1>{tab}</h1>
          <button className="icon" aria-label="Refresh data" onClick={() => refresh()}>
            <RefreshCw />
          </button>
        </header>
        {activity && (
          <form
            className="actions date-filter"
            onSubmit={(e) => {
              e.preventDefault()
              setRange(new URLSearchParams(new FormData(e.currentTarget)).toString())
            }}
          >
            <span className="inline">
              <CalendarDays />
              Usage · UTC
            </span>
            {['from', 'to'].map((k) => (
              <label key={k}>
                {k === 'from' ? 'From' : 'To'}
                <input type="date" name={k} defaultValue={new URLSearchParams(range).get(k) || ''} />
              </label>
            ))}
            <button className="btn">Apply</button>
            <button
              className="link"
              type="button"
              onClick={(e) => {
                for (const input of e.target.form.querySelectorAll('input')) input.value = ''
                setRange('')
              }}
            >
              All time
            </button>
          </form>
        )}
        <Note error>{error}</Note>
        <Note>{message}</Note>
        {!data ? (
          !error && <Loading label="Loading dashboard…" />
        ) : tab === 'Overview' ? (
          <Overview data={data} health={health} navigate={navigate} />
        ) : tab === 'Feedback' ? (
          <Feedback data={data} />
        ) : tab === 'NLP evaluation' ? (
          <Evaluation report={data.evaluation} />
        ) : (
          <Knowledge key={tab} rows={data.knowledge} queue={tab === 'Review queue'} refresh={refresh} />
        )}
      </main>
    </div>
  )
}
