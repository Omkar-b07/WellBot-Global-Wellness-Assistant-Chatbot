import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { fileURLToPath } from 'node:url'
import { createElement as h } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'
import { topics, sample } from '../src/topics.js'

const server = await createServer({
  root: fileURLToPath(new URL('..', import.meta.url)),
  appType: 'custom',
  server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { noDiscovery: true },
})
after(() => server.close())
const { Password, Language, Note, Age, Pager, Loading } = await server.ssrLoadModule('/src/ui.jsx')
const { default: Knowledge } = await server.ssrLoadModule('/src/components/Knowledge.jsx')
const render = (component, props) => renderToStaticMarkup(h(component, props))

test('password field has an associated label, accessible toggle and correct autocomplete', () => {
  const markup = render(Password, { newPassword: true, name: 'new_password', label: 'New password' })
  assert.match(markup, /for="new_password"/)
  assert.match(markup, /type="password"/)
  assert.match(markup, /autoComplete="new-password"/i)
  assert.match(markup, /aria-label="Show new password"/)
  assert.match(markup, /minLength="8"/i)
})
test('language and optional age choices render localized values', () => {
  const html = render(Language, { value: 'hi', onChange: () => {} })
  assert.match(html, /aria-label="Reply language"/)
  assert.match(html, /lang="hi" selected="">हिन्दी/)
  assert.match(render(Age, {}), /value="" selected="">Prefer not to say/)
})
test('status and error messages are announced, escaped and hidden when empty', () => {
  assert.match(render(Loading, {}), /role="status"/)
  assert.match(render(Note, { children: '<script>', error: true }), /role="alert">&lt;script&gt;/)
  assert.equal(render(Note, {}), '')
})
test('pager hides for one page and exposes navigation limits', () => {
  assert.equal(render(Pager, { page: 0, count: 10, size: 10 }), '')
  const html = render(Pager, { page: 9, count: 91, size: 10 })
  assert.match(html, /Page 10 of 10/)
  assert.match(html, /aria-label="Next page" disabled/)
})
test('library separates unreviewed records from the pending review queue', () => {
  const rows = ['unreviewed', 'pending', 'reviewed', 'rejected', 'draft'].map((review_status, id) => ({
    id: id + 1,
    review_status,
    content_version: 1,
    entity: 'topic-' + id,
    intent: 'ask_symptom',
  }))
  const html = render(Knowledge, { rows })
  for (const status of ['Unreviewed', 'Pending review', 'Approved', 'Rejected', 'Draft'])
    assert.ok(html.includes(status))
  const queue = render(Knowledge, { rows, queue: true })
  assert.match(queue, /Open topic-1/)
  assert.doesNotMatch(queue, /Open topic-[0234]|New entry/)
})
test('each local demo topic has three preset inputs and two clearly illustrative replies', () => {
  assert.equal(topics.length, 6)
  for (const t of topics) {
    assert.ok(t.en && t.mix && /[अ-ह]/.test(t.hi))
    assert.match(sample(t, 'en'), /If available/)
    assert.match(sample(t, 'hi'), /नमूना/)
  }
})
