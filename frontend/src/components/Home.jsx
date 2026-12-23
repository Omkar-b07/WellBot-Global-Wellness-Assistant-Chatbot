import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  ArrowUpRight,
  CirclePlay,
  LockKeyhole,
  Menu,
  X,
  Plus,
  MessagesSquare,
  Languages,
  ShieldCheck,
} from 'lucide-react'
import { Brand, ThemeButton } from '../ui'
import { topics } from '../topics'
import Landscape from './Landscape'

const faq = [
  [
    'Which languages can I use?',
    'Ask in English, हिन्दी or a mix of Hindi and English in Roman script. Choose English or Hindi for the reply, independently of how you ask.',
  ],
  [
    'What happens to my conversations?',
    'Saving is off when you start. Your browser displays the current thread. The service briefly keeps topic context and records usage metadata. Sign in to opt in to saved chats, export your data or delete your account.',
  ],
  [
    'Who checks the answers?',
    'An editor prepares the English and Hindi text and a source. A different staff member must approve it. If there is no approved answer, WellBot may ask you to clarify or decline the question. Staff review does not establish clinical accuracy.',
  ],
  [
    'Can WellBot diagnose a condition?',
    'No. WellBot offers general information only. It cannot diagnose, prescribe medication or handle emergencies. Contact a qualified health professional for personal medical advice.',
  ],
  [
    'Can I try it without an account?',
    'Yes. Replay recorded local predictions in English, Hindi and Hinglish. The tour runs in your browser without sending chat messages.',
  ],
]
const steps = [
  [
    MessagesSquare,
    'Ask in your own words',
    'Type in English, Hindi or Hinglish. For example, “Meri sleep quality kaise improve karu?”',
  ],
  [
    Languages,
    'Choose your reply language',
    'Switch between English and हिन्दी at any time. You can ask and receive answers in different languages.',
  ],
  [
    ShieldCheck,
    'Check the source',
    'WellBot looks for a matching approved entry. You can see its source and review date when one is available.',
  ],
]
export default function Home() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <header className="public-head">
        <div className="wrap between">
          <Brand />
          <nav
            aria-label="Main navigation"
            className={open ? 'public-nav expanded' : 'public-nav'}
            onClick={() => setOpen(false)}
          >
            <a href="#topics">Topics</a>
            <a href="#how">How it works</a>
            <a href="#privacy">Privacy</a>
            <a href="#faq">FAQ</a>
          </nav>
          <div className="actions">
            <ThemeButton />
            <Link className="quiet-link" to="/login_page">
              Sign in
            </Link>
            <Link className="btn primary public-start" to="/register_page">
              Get started <ArrowUpRight />
            </Link>
            <button
              className="icon mobile"
              aria-label="Menu"
              aria-expanded={open}
              onClick={() => setOpen(!open)}
            >
              {open ? <X /> : <Menu />}
            </button>
          </div>
        </div>
      </header>
      <main className="home">
        <section className="hero">
          <Landscape />
          <div className="wrap">
            <div className="hero-copy">
              <div className="kicker">
                <LockKeyhole /> V2.0 · Local AI
              </div>
              <h1>
                WellBot : Global Wellness Assistant Chatbot
              </h1>
              <strong className="brand-line">Privacy-Focused Multilingual Wellness Assistant</strong>
              <p>
                Ask everyday wellness questions in English, Hindi or Hinglish. WellBot looks for
                reviewed answers using a locally hosted AI model.
              </p>
              <div className="actions">
                <a href="/chat_page" className="btn primary">
                  Start chatting <ArrowRight />
                </a>
                <a href="/tour/index.html" className="btn">
                  <CirclePlay /> Try the demo
                </a>
              </div>
              <small>General information only. WellBot cannot give medical advice.</small>
            </div>
          </div>
        </section>
        <section className="wrap band" id="topics">
          <h2>Explore wellness topics</h2>
          <div className="topic-links">
            {topics.map(({ name, icon: Icon, color }, i) => (
              <Link
                key={name}
                className="topic"
                to={`/demo?topic=${i}`}
                aria-label={`Try a ${name} sample in the demo`}
              >
                <span className={`tile ${color}`}>
                  <Icon />
                </span>
                {name}
                <ArrowUpRight className="arrow" />
              </Link>
            ))}
          </div>
        </section>
        <section className="wrap band lined" id="how">
          <h2>How it works</h2>
          <div className="steps">
            {steps.map(([Icon, title, text]) => (
              <article key={title}>
                <Icon />
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </section>
        <section className="wrap" id="privacy">
          <div className="privacy-band">
            <div>
              <LockKeyhole />
              <h2>What stays local?</h2>
            </div>
            <div>
              <p>
                WellBot runs its own Rasa model. Questions travel to the WellBot server for processing
                without an external AI or translation service.
              </p>
              <p>
                Chat history starts off. Account details, usage events and ratings are stored locally.
                You control saved conversations in privacy settings.
              </p>
            </div>
          </div>
        </section>
        <section className="wrap band faq" id="faq">
          <h2>Common questions</h2>
          <div>
            {faq.map(([title, text]) => (
              <details key={title}>
                <summary>
                  {title}
                  <Plus />
                </summary>
                <p>{text}</p>
              </details>
            ))}
          </div>
        </section>
      </main>
      <footer className="wrap between">
        <Brand />
        <span>V2.0 · For general wellness information only.</span>
        <div className="actions">
          <a href="#privacy">Privacy</a>
          <Link to="/admin/login">Staff sign in</Link>
        </div>
      </footer>
    </>
  )
}
