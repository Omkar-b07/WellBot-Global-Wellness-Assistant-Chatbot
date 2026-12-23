import { api } from '../api'
import { useState, useEffect, useRef } from 'react'
import { Link, NavLink } from 'react-router-dom'
import {
  Menu,
  X,
  Plus,
  PanelLeftClose,
  PanelLeftOpen,
  History,
  MessageCircle,
  LogOut,
  Shield,
  UserRound,
  Trash2,
  ArrowLeft,
} from 'lucide-react'
import { Brand, ThemeButton, Confirm, Mark } from '../ui'

export function Logout({ staff = false, collapsed = false }) {
  const [open, set] = useState(false)
  return (
    <>
      <button className="nav-item" aria-label="Sign out" title="Sign out" onClick={() => set(true)}>
        <LogOut />
        {!collapsed && 'Sign out'}
      </button>
      {open && (
        <Confirm
          title="Sign out?"
          close={() => set(false)}
          label="Sign out"
          action={async () => {
            await api(staff ? '/admin/logout' : '/logout', 'POST', {})
            location.replace(staff ? '/admin/login' : '/login_page')
          }}
        >
          <p>
            {staff
              ? 'You’ll need to sign in again to access this workspace.'
              : 'Unsaved conversations will disappear from this page.'}
          </p>
        </Confirm>
      )}
    </>
  )
}

export default function Sidebar({
  children,
  demo = false,
  history,
  active,
  onNew,
  onSelect,
  onDelete,
  busy = false,
  chat = false,
}) {
  const [open, setOpen] = useState(false)
  const [compact, setCompact] = useState(false)
  const [remove, setRemove] = useState(null)
  const closeMenu = useRef(null)
  const menu = useRef(null)
  const narrow = compact && !open
  useEffect(() => {
    if (!open) return
    const media = matchMedia('(max-width:800px)')
    const reset = () => setOpen(false)
    media.addEventListener('change', reset)
    const trigger = menu.current
    closeMenu.current?.focus()
    return () => {
      media.removeEventListener('change', reset)
      trigger?.focus()
    }
  }, [open])
  return (
    <div
      className={`workspace ${narrow ? 'compact' : ''} ${open ? 'drawer' : ''}`}
      onKeyDown={(e) => {
        if (e.key === 'Escape') setOpen(false)
      }}
    >
      {open && (
        <button
          className="backdrop mobile"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}
      <aside className="side">
        <div className="between">
          {narrow ? (
            <Link aria-label="WellBot home" to="/">
              <Mark />
            </Link>
          ) : (
            <Brand />
          )}
          <button
            className="icon desktop"
            title={narrow ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-label={narrow ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => setCompact(!compact)}
          >
            {narrow ? <PanelLeftOpen /> : <PanelLeftClose />}
          </button>
          <button
            className="icon mobile"
            ref={closeMenu}
            aria-label="Close menu"
            onClick={() => setOpen(false)}
          >
            <X />
          </button>
        </div>
        {chat ? (
          <button
            className="btn primary"
            disabled={busy}
            aria-label="New conversation"
            title="New conversation"
            onClick={() => {
              onNew()
              setOpen(false)
            }}
          >
            <Plus />
            {!narrow && 'New conversation'}
          </button>
        ) : (
          <NavLink to="/chat_page" title="Chat" className="nav-item">
            <MessageCircle />
            {!narrow && 'Back to chat'}
          </NavLink>
        )}
        <div className="thread-list">
          {chat && !narrow && (
            <>
              <h3 className="eyebrow">
                <History /> {demo ? 'Demo history' : 'Recent conversations'}
              </h3>
              {demo ? (
                <p>Samples stay on this page only. Leaving clears your demo.</p>
              ) : history?.days ? (
                history.conversations.length ? (
                  history.conversations.map((c, i) => (
                    <div key={c.id} className={active === c.id ? 'thread selected' : 'thread'}>
                      <button
                        disabled={busy}
                        onClick={() => {
                          onSelect(c.id)
                          setOpen(false)
                        }}
                      >
                        Conversation {history.conversations.length - i}
                        <small>{new Date(c.created).toLocaleString()}</small>
                      </button>
                      <button
                        className="icon"
                        disabled={busy}
                        aria-label="Delete conversation"
                        onClick={() => setRemove(c.id)}
                      >
                        <Trash2 />
                      </button>
                    </div>
                  ))
                ) : (
                  <p>Saved conversations appear here for up to {history.days} days.</p>
                )
              ) : (
                <p>
                  History is off. <Link to="/privacy">Manage saved chats</Link>
                </p>
              )}
            </>
          )}
        </div>
        <nav aria-label="Account navigation">
          <ThemeButton full={!narrow} />
          {demo ? (
            <Link className="nav-item" to="/" title="Leave demo">
              <ArrowLeft />
              {!narrow && 'Leave demo'}
            </Link>
          ) : (
            <>
              <NavLink className="nav-item" to="/profile_page" title="Profile and settings">
                <UserRound />
                {!narrow && 'Profile & settings'}
              </NavLink>
              <NavLink className="nav-item" to="/privacy" title="Privacy and data">
                <Shield />
                {!narrow && 'Privacy & data'}
              </NavLink>
              <Logout collapsed={narrow} />
            </>
          )}
        </nav>
      </aside>
      <div className="work-body" inert={open}>
        <div className="between mobile bar">
          <button
            ref={menu}
            aria-label="Open navigation"
            aria-expanded={open}
            className="icon"
            onClick={() => setOpen(true)}
          >
            <Menu />
          </button>
          <Brand />
          <ThemeButton />
        </div>
        {children}
      </div>
      {remove && (
        <Confirm
          title="Delete this conversation?"
          close={() => setRemove(null)}
          danger
          label="Delete conversation"
          action={() => onDelete(remove)}
        >
          <p>This permanently removes this thread from saved history.</p>
        </Confirm>
      )}
    </div>
  )
}
