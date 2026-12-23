import { api } from '../api'
import { useEffect, useState } from 'react'
import { Plus, Search, ChevronRight, History } from 'lucide-react'
import { Dialog, Loading, Note, Empty, Pager } from '../ui'

const categories = {
  ask_symptom: 'Symptoms',
  ask_first_aid: 'First aid',
  ask_wellness_tip: 'Wellness',
  ask_prevention: 'Prevention',
}
const statuses = {
  unreviewed: 'Unreviewed',
  draft: 'Draft',
  pending: 'Pending review',
  reviewed: 'Approved',
  rejected: 'Rejected',
}
import { missing } from '../api'
const Status = ({ value }) => <span className={'state ' + value}>{statuses[value]}</span>

function Revision({ tip }) {
  return (
    <div className="revision">
      <p>{tip.response_en}</p>
      <p lang="hi">{tip.response_hi}</p>
      <small>
        {tip.source_title || 'No source title'} · {tip.source_url || 'No URL'}
      </small>
      {tip.reviewed_at && <p>Review date {tip.reviewed_at}</p>}
    </div>
  )
}

function Editor({ id, close, done }) {
  const [tip, setTip] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [editing, edit] = useState(false)
  const path = '/api/admin/knowledge/' + id
  useEffect(() => {
    if (!id) return
    let active = true
    api(path)
      .then((data) => {
        if (active) setTip(data)
      })
      .catch((e) => {
        if (active) setError(e.message)
      })
    return () => {
      active = false
    }
  }, [id, path])
  const decision = tip?.can_review && !editing
  const pending = ['pending', 'reviewed'].includes(tip?.review_status)
  async function save(e) {
    e.preventDefault()
    const action = e.nativeEvent.submitter?.value || 'save'
    const data = Object.fromEntries(new FormData(e.currentTarget))
    setBusy(true)
    setError('')
    try {
      if (id)
        await api(path, 'POST', {
          ...data,
          action,
          content_version: tip.content_version,
          confirmed: data.confirmed === 'on',
        })
      else await api('/admin/add_tip', 'POST', { ...data, action: 'save' })
      done(
        action === 'approve'
          ? 'Version approved.'
          : action === 'reject'
            ? 'Version rejected.'
            : action === 'submit' || pending
              ? 'Sent for independent review.'
              : 'Draft saved.',
      )
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }
  return (
    <Dialog wide title={id ? tip?.entity || 'Open entry' : 'New entry'} close={close}>
      {id && !tip ? (
        error ? (
          <Note error>{error}</Note>
        ) : (
          <Loading />
        )
      ) : (
        <div className="stack editor">
          {tip && (
            <div>
              <div className="actions">
                <Status value={tip.review_status} />
                <strong>v{tip.content_version}</strong>
                {categories[tip.intent]}
              </div>
              <small>
                Editor · {tip.editor || 'Unrecorded'} &nbsp; Reviewer · {tip.reviewer || 'None'}{' '}
                {tip.reviewed_at}
              </small>
            </div>
          )}
          <form className="stack" key={String(decision)} onSubmit={save}>
            {decision ? (
              <>
                <Revision tip={tip} />
                <label>
                  Review date (required for approval)
                  <input type="date" name="reviewed_at" max={new Date().toISOString().slice(0, 10)} />
                </label>
                <label className="inline">
                  <input required type="checkbox" name="confirmed" />I independently checked this source
                  and both language versions. I am qualified to make this decision.
                </label>
                <div className="actions">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => {
                      edit(true)
                      setError('')
                    }}
                  >
                    Edit instead
                  </button>
                  <button className="btn danger" disabled={busy} value="reject">
                    Reject
                  </button>
                  <button className="btn primary" disabled={busy} value="approve">
                    Approve version
                  </button>
                </div>
              </>
            ) : (
              <>
                {!tip && (
                  <div className="paired">
                    <label>
                      Topic
                      <input name="entity" required maxLength={100} />
                    </label>
                    <label>
                      Category
                      <select name="intent">
                        {Object.entries(categories).map(([k, v]) => (
                          <option value={k} key={k}>
                            {v}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                )}
                <label>
                  English response
                  <textarea
                    rows="3"
                    name="response_en"
                    required
                    maxLength={10000}
                    defaultValue={tip?.response_en}
                  />
                </label>
                <label>
                  Hindi response
                  <textarea
                    rows="3"
                    lang="hi"
                    name="response_hi"
                    required
                    maxLength={10000}
                    defaultValue={tip?.response_hi}
                  />
                </label>
                <div className="paired">
                  <label>
                    Source title
                    <input name="source_title" maxLength={250} defaultValue={tip?.source_title} />
                  </label>
                  <label>
                    Source URL
                    <input
                      type="url"
                      name="source_url"
                      maxLength={2048}
                      defaultValue={tip?.source_url}
                    />
                  </label>
                </div>
                <p className="quiet">
                  {pending
                    ? 'Saving removes approval. Another administrator must review this version before it can be published.'
                    : 'Drafts stay private. Supply a source before submitting for independent review.'}
                </p>
                <div className="actions end">
                  {!pending && (
                    <button className="btn" value="save" disabled={busy}>
                      Save draft
                    </button>
                  )}
                  {tip && (
                    <button className="btn primary" value="submit" disabled={busy}>
                      Submit for review
                    </button>
                  )}
                </div>
              </>
            )}
            {busy && <Loading label="Saving…" />}
            <Note error>{error}</Note>
          </form>
          {tip && (
            <section className="changes">
              <h3 className="inline">
                <History />
                Change history
              </h3>
              {!tip.history.length && <p>No changes recorded yet.</p>}
              {tip.history.map(({ snapshot: s, author, action, time }) => (
                <details key={s.content_version}>
                  <summary>
                    v{s.content_version} · {statuses[s.review_status]} · {action} ·{' '}
                    {author || 'Original record'}
                  </summary>
                  <small>Recorded {new Date(time).toLocaleString()}</small>
                  <Revision tip={s} />
                </details>
              ))}
            </section>
          )}
        </div>
      )}
    </Dialog>
  )
}

export default function Knowledge({ rows, queue, refresh }) {
  const [page, paginate] = useState(0)
  const [term, search] = useState('')
  const [category, filter] = useState('')
  const [status, choose] = useState('')
  const [gap, onlyGaps] = useState(false)
  const [id, open] = useState(null)
  const list = rows.filter(
    (t) =>
      (!queue || t.review_status === 'pending') &&
      (!status || t.review_status === status) &&
      (!category || t.intent === category) &&
      (!gap || missing(t)) &&
      [t.entity, t.response_en, t.response_hi, t.source_title, t.source_url]
        .join(' ')
        .toLowerCase()
        .includes(term.trim().toLowerCase()),
  )
  const size = 10
  const current = Math.min(page, Math.max(0, Math.ceil(list.length / size) - 1))
  return (
    <section className="panel library">
      <div className="between">
        <h2>
          {list.length} {list.length === 1 ? 'entry' : 'entries'}
        </h2>
        {!queue && (
          <button className="btn primary" onClick={() => open(0)}>
            <Plus />
            New entry
          </button>
        )}
      </div>
      <div className="actions filters" onChange={() => paginate(0)}>
        <label className="find">
          <Search />
          <input
            type="search"
            aria-label="Search knowledge"
            placeholder="Search topics, answers or sources"
            value={term}
            onChange={(e) => search(e.target.value)}
          />
        </label>
        <select aria-label="Category" value={category} onChange={(e) => filter(e.target.value)}>
          <option value="">All categories</option>
          {Object.entries(categories).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
        {!queue && (
          <select aria-label="Status" value={status} onChange={(e) => choose(e.target.value)}>
            <option value="">All statuses</option>
            {Object.entries(statuses).map(([k, v]) => (
              <option value={k} key={k}>
                {v}
              </option>
            ))}
          </select>
        )}
        <label className="inline">
          <input type="checkbox" checked={gap} onChange={(e) => onlyGaps(e.target.checked)} />
          Missing source
        </label>
      </div>
      {!list.length ? (
        <Empty
          title={
            queue && !rows.some((t) => t.review_status === 'pending')
              ? 'No pending submissions'
              : 'No matches'
          }
        >
          Check filters or return to the library.
        </Empty>
      ) : (
        <table aria-label="Knowledge entries">
          <thead>
            <tr>
              <th>Topic</th>
              <th>Category</th>
              <th>Source</th>
              <th>Status</th>
              <th>Version</th>
              <th>Entry</th>
            </tr>
          </thead>
          <tbody>
            {list.slice(current * size, (current + 1) * size).map((t) => (
              <tr key={t.id}>
                <th scope="row">{t.entity}</th>
                <td>{categories[t.intent]}</td>
                <td>{missing(t) ? 'Missing' : t.source_title}</td>
                <td>
                  <Status value={t.review_status} />
                </td>
                <td>v{t.content_version}</td>
                <td>
                  <button
                    className="inline link"
                    onClick={() => open(t.id)}
                    aria-label={'Open ' + t.entity}
                  >
                    Open
                    <ChevronRight />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <Pager count={list.length} size={size} page={current} setPage={paginate} />
      {id !== null && (
        <Editor
          id={id}
          close={() => open(null)}
          done={(msg) => {
            open(null)
            refresh(msg)
          }}
        />
      )}
    </section>
  )
}
