import { api } from '../api'
import { useState, useEffect, useRef } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  ArrowUp,
  Check,
  Copy,
  ThumbsUp,
  ThumbsDown,
  RotateCw,
  Languages,
  LockKeyhole,
  ArrowUpRight,
  ShieldCheck,
  X,
  Trash2,
} from 'lucide-react'
import { Language, Note, Mark, Loading, Confirm } from '../ui'
import { topics, sample } from '../topics'
import { replyBubbles, reference } from '../../static/js/replies.js'
import Sidebar from './Sidebar'
import Landscape from './Landscape'

function Message({ message: m, demo, lang }) {
  const [copied, setCopied] = useState(false)
  const [rating, setRating] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const bot = m.sender === 'bot'
  const source = m.knowledge && reference(m.knowledge, lang)
  async function rate(value) {
    setError('')
    setBusy(true)
    try {
      if (!demo) await api('/feedback', 'POST', { rating: value, interaction_id: m.interactionId })
      setRating(value)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(m.text)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      setError('Select the reply text to copy it manually.')
    }
  }
  return (
    <article className={bot ? 'bubble bot' : 'bubble user'}>
      {bot && <Mark />}
      <div className="msg-body">
        <div className="byline">
          {bot ? 'WellBot' : 'You'}{' '}
          <time dateTime={m.time}>
            {new Date(m.time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </time>
        </div>
        <div className="message-content" dir="auto" lang={/[ऀ-ॿ]/.test(m.text) ? 'hi' : 'en'}>
          {m.text}
        </div>
        {source && (
          <small className="source">
            <ShieldCheck />
            {source.label}
            {source.title && ' · ' + source.title}
            {source.url && <span>{source.url}</span>}
          </small>
        )}
        {bot && (
          <div className="tools">
            <button className="icon" aria-label="Copy response" title="Copy response" onClick={copy}>
              {copied ? <Check /> : <Copy />}
            </button>
            {copied && <small role="status">Copied</small>}
            {(m.interactionId || demo) && (
              <>
                {['good', 'bad'].map((v, i) => (
                  <button
                    key={v}
                    aria-label={i ? 'Unhelpful' : 'Helpful'}
                    title={i ? 'Unhelpful' : 'Helpful'}
                    aria-pressed={rating === v}
                    className="icon"
                    disabled={!!rating || busy}
                    onClick={() => rate(v)}
                  >
                    {i ? <ThumbsDown /> : <ThumbsUp />}
                  </button>
                ))}
                {rating && (
                  <small role="status">{demo ? 'Demo only · not saved' : 'Rating saved'}</small>
                )}
              </>
            )}
          </div>
        )}
        <Note error>{error}</Note>
      </div>
    </article>
  )
}
const stamp = () => new Date().toISOString()
export default function Chat({ demo = false }) {
  const [params] = useSearchParams()
  const [lang, setLang] = useState('en')
  const [input, setInput] = useState('')
  const [messages, setMessages] = useState([])
  const [history, setHistory] = useState(null)
  const [preview, setPreview] = useState(false)
  const [current, setCurrent] = useState(null)
  const [busy, setBusy] = useState(demo ? '' : 'loading')
  const [error, setError] = useState('')
  const [retry, setRetry] = useState('')
  const [clear, setClear] = useState(false)
  const [example, setExample] = useState('mix')
  const [topic, setTopic] = useState(topics[Number(params.get('topic'))] || topics[0])
  const context = useRef(crypto.randomUUID())
  const tail = useRef(null)
  const composer = useRef(null)
  useEffect(() => {
    if (demo) return
    let active = true
    Promise.all([api('/profile'), api('/api/history')])
      .then(([p, h]) => {
        if (active) {
          setLang(p.preferred_language)
          setPreview(p.preview === true)
          setHistory(h)
        }
      })
      .catch((err) => {
        if (active) setError(err.message)
      })
      .finally(() => {
        if (active) setBusy('')
      })
    return () => {
      active = false
    }
  }, [demo])
  useEffect(() => {
    if (messages.length) tail.current?.scrollIntoView({ block: 'end' })
  }, [messages, busy])
  function reset() {
    context.current = crypto.randomUUID()
    setMessages([])
    setCurrent(null)
    setInput('')
    setRetry('')
    setError('')
  }
  async function task(kind, fn) {
    setBusy(kind)
    setError('')
    try {
      await fn()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }
  const select = (id) =>
    task('loading', async () => {
      const data = await api('/api/history/' + id)
      reset()
      setCurrent(id)
      setMessages(
        data.turns.flatMap((t) => [
          { sender: 'user', text: t.question, time: t.time },
          ...replyBubbles(t).map((m) => ({ ...m, time: t.time })),
        ]),
      )
    })
  async function remove(id) {
    await api('/api/history/' + id, 'DELETE')
    setHistory((h) => ({ ...h, conversations: h.conversations.filter((c) => c.id !== id) }))
    if (current === id) reset()
  }
  function language(value) {
    task('switching', async () => {
      if (!demo) await api('/profile', 'PUT', { preferred_language: value })
      setLang(value)
    })
  }
  async function send(text, again = false) {
    if (busy || !text.trim()) return
    if (demo) text = topic[example]
    if (!again) setInput('')
    setRetry('')
    if (!again) setMessages((old) => [...old, { sender: 'user', text, time: stamp() }])
    await task('sending', async () => {
      let data
      if (demo) {
        await new Promise((resolve) => setTimeout(resolve, 300))
        data = { messages: [sample(topic, lang)] }
      } else {
        try {
          data = await api('/chat', 'POST', {
            message: text,
            save: !!history?.days,
            context: context.current,
            conversation_id: current,
          })
        } catch (err) {
          setRetry(text)
          throw err
        }
      }
      setMessages((old) => [...old, ...replyBubbles(data).map((m) => ({ ...m, time: stamp() }))])
      if (history?.days && !data.conversation_id) {
        setCurrent(null)
        setHistory(await api('/api/history'))
        setError('History settings changed. This reply was not saved.')
      } else if (data.conversation_id) {
        setCurrent(data.conversation_id)
        setHistory(await api('/api/history'))
      }
    })
    composer.current?.focus()
  }
  const hint = lang === 'hi' ? 'अपना सवाल लिखें…' : 'Ask in English, Hindi or Hinglish…'
  function pick(t) {
    setTopic(t)
    if (!demo) {
      setInput(t[lang])
      setRetry('')
      composer.current?.focus()
    }
  }
  const disabled = !!busy
  return (
    <Sidebar
      chat
      demo={demo}
      history={history}
      active={current}
      onNew={reset}
      onSelect={select}
      onDelete={remove}
      busy={disabled}
    >
      {preview && !demo && (
        <div className="demo-flag" role="status">
          <strong>{lang === 'hi' ? 'विकास परीक्षण' : 'Development preview'}</strong>
          <span>
            {lang === 'hi'
              ? 'स्थानीय Rasa · असमीक्षित सामग्री · केवल काल्पनिक सवाल पूछें।'
              : 'Live local Rasa · Unreviewed content · Use synthetic questions only.'}
          </span>
        </div>
      )}
      {demo && (
        <div className="demo-flag">
          <strong>Demo mode</strong>
          <span>Sample conversation · No live advice or storage</span>
          <Link to="/" aria-label="Exit demo">
            <X />
          </Link>
        </div>
      )}
      <header className="between chat-top">
        <span className="inline">
          <LockKeyhole />
          {demo
            ? 'Local sample'
            : !history
              ? 'History unavailable'
              : history.days
                ? `Saved · ${history.days} days`
                : 'History off'}
        </span>
        <div className="actions">
          {!!messages.length && (
            <button
              className="icon"
              aria-label="Delete current conversation"
              disabled={disabled}
              onClick={() => setClear(true)}
            >
              <Trash2 />
            </button>
          )}
          <label className="inline">
            <Languages />
            <span className="desktop">Replies</span>
            <Language value={lang} onChange={language} disabled={disabled} />
          </label>
        </div>
      </header>
      <section
        tabIndex={0}
        className="conversation"
        id="chatbox"
        role="log"
        aria-label="Conversation"
        translate="no"
      >
        <div className="reading">
          {busy === 'loading' ? (
            <Loading />
          ) : !messages.length ? (
            <div className="welcome">
              <div className="medallion">
                <Landscape />
              </div>
              <h1>
                {demo
                  ? 'Try a sample conversation'
                  : lang === 'hi'
                    ? 'आप क्या पूछना चाहेंगे?'
                    : 'What’s on your mind?'}
              </h1>
              <p>
                {demo
                  ? 'Pick a topic and a language, then send the sample question.'
                  : 'Select a topic or ask a question in your own words.'}
              </p>
              <div className="shortcuts">
                {topics.map((t) => (
                  <button
                    key={t.name}
                    className="chip"
                    onClick={() => pick(t)}
                    aria-pressed={demo && topic === t}
                  >
                    <t.icon />
                    {t.name}
                  </button>
                ))}
              </div>
              {!demo && (
                <div className="suggestions">
                  {[topics[0].mix, topics[3][lang], topics[1].hi].map((q, i) => (
                    <button
                      key={i}
                      onClick={() => {
                        setInput(q)
                        composer.current?.focus()
                      }}
                    >
                      {q}
                      <ArrowUpRight />
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            messages.map((m, i) => (
              <Message key={m.time + '-' + i} message={m} lang={lang} demo={demo} />
            ))
          )}
          {busy === 'sending' && (
            <div className="typing" role="status" aria-label="WellBot is responding">
              <Mark />
              <i />
              <i />
              <i />
            </div>
          )}
          <div ref={tail} />
        </div>
      </section>
      <div className="composer reading">
        <Note error>{error}</Note>
        {retry && (
          <button className="btn" onClick={() => send(retry, true)} disabled={disabled}>
            <RotateCw />
            Retry message
          </button>
        )}
        {demo && (
          <div className="actions sample-options">
            <select
              aria-label="Sample topic"
              value={topic.name}
              onChange={(e) => setTopic(topics.find((t) => t.name === e.target.value))}
            >
              {topics.map((t) => (
                <option key={t.name}>{t.name}</option>
              ))}
            </select>
            <select
              aria-label="Sample language"
              value={example}
              onChange={(e) => setExample(e.target.value)}
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी</option>
              <option value="mix">Hinglish</option>
            </select>
          </div>
        )}
        <form
          id="messageForm"
          onSubmit={(e) => {
            e.preventDefault()
            send(demo ? topic[example] : input.trim())
          }}
        >
          <textarea
            id="userInput"
            aria-label={demo ? 'Sample question' : 'Message'}
            ref={composer}
            rows="2"
            readOnly={demo}
            placeholder={hint}
            autoComplete="off"
            translate="no"
            autoCorrect="off"
            spellCheck={false}
            maxLength={2000}
            value={demo ? topic[example] : input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault()
                e.currentTarget.form.requestSubmit()
              }
            }}
          />
          <button
            className="btn primary"
            aria-label="Send message"
            disabled={disabled || (!demo && !input.trim())}
          >
            <ArrowUp />
          </button>
        </form>
        <small>
          {demo
            ? 'Sample replies illustrate the interface only.'
            : 'General information only. For medical advice, consult a qualified professional.'}
        </small>
      </div>
      {clear && (
        <Confirm
          title="Delete this conversation?"
          danger
          label="Delete conversation"
          close={() => setClear(false)}
          action={async () => {
            if (current) await remove(current)
            else reset()
          }}
        >
          <p>This clears the current thread and its saved copy, if any. Usage events are separate.</p>
        </Confirm>
      )}
    </Sidebar>
  )
}
