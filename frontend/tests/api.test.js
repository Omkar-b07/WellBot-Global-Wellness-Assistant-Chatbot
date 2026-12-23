import assert from 'node:assert/strict';
import test from 'node:test';
import { apiFetch } from '../static/js/api.js';

function browser(status = 200) {
  const calls = [];
  const redirects = [];
  globalThis.window = {
    location: { origin: 'https://wellbot.invalid', assign: path => redirects.push(path) },
  };
  globalThis.document = { cookie: 'unrelated=1; csrf_access_token=jwt%2Bfixture' };
  globalThis.fetch = async (path, options) => {
    calls.push({ path, options });
    return path === '/api/csrf'
      ? Response.json({ csrf_token: 'session-fixture' })
      : Response.json({}, { status });
  };
  return { calls, redirects };
}

test('profile, chat, feedback and logout send the JWT cookie CSRF value', async () => {
  for (const path of ['/profile', '/chat', '/feedback', '/logout']) {
    const { calls } = browser();
    await apiFetch(path, { method: path === '/profile' ? 'PUT' : 'POST' });
    assert.equal(calls.length, 1);
    const { headers, credentials } = calls[0].options;
    assert.equal(credentials, 'same-origin');
    assert.equal(headers.get('X-CSRF-TOKEN'), 'jwt+fixture');
    assert.equal(headers.get('Accept'), 'application/json');
  }
});

test('login, registration and administrator writes use the current session token', async () => {
  for (const path of ['/register', '/login', '/admin/login', '/admin/add_tip', '/admin/delete_tip/1', '/admin/logout']) {
    const { calls } = browser();
    await apiFetch(path, { method: 'POST' });
    assert.deepEqual(calls.map(call => call.path), ['/api/csrf', path]);
    assert.equal(calls[1].options.headers.get('X-CSRF-TOKEN'), 'session-fixture');
  }
});

test('expired sessions redirect to the appropriate sign-in page, login errors stay visible', async () => {
  const { redirects } = browser(401);
  await apiFetch('/profile');
  await apiFetch('/api/admin/dashboard_data');
  await apiFetch('/login', { method: 'POST' });
  assert.deepEqual(redirects, ['/login_page', '/admin/login']);
});

test('the client never sends CSRF tokens to third-party URLs', async () => {
  const { calls } = browser();
  await assert.rejects(apiFetch('https://outside.invalid/chat', { method: 'POST' }));
  assert.equal(calls.length, 0);
});
