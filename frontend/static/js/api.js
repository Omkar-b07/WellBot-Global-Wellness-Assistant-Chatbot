// Shared by React and the original Jinja pages. Never read the HttpOnly JWT.
const sessionWrites = new Set(['/login', '/register']);

async function sessionToken() {
  const response = await fetch('/api/csrf', {
    redirect: 'error', credentials: 'same-origin',
    headers: { Accept: 'application/json' },
    cache: 'no-store',
  });
  if (!response.ok) throw new Error('Could not verify the browser session.');
  return (await response.json()).csrf_token;
}

function jwtCsrfToken() {
  const prefix = 'csrf_access_token=';
  const cookie = document.cookie.split(';').map(s => s.trim()).find(s => s.startsWith(prefix));
  return cookie ? decodeURIComponent(cookie.slice(prefix.length)) : '';
}

export async function apiFetch(path, options = {}) {
  const url = new URL(path, window.location.origin);
  if (url.origin !== window.location.origin) throw new Error('Expected an application URL.');
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers);
  headers.set('Accept', 'application/json');
  const admin = url.pathname.startsWith('/admin/') || url.pathname.startsWith('/api/admin/');
  const login = sessionWrites.has(url.pathname) || url.pathname === '/admin/login';

  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const token = (admin || login) ? await sessionToken() : jwtCsrfToken();
    if (token) headers.set('X-CSRF-TOKEN', token);
  }
  const response = await fetch(path, { ...options, method, headers, redirect: 'error', credentials: 'same-origin' });
  if (!login && (response.status === 401 || (admin && response.status === 403))) {
    try { window.sessionStorage.setItem('wellbot-expired','1') } catch { /* Cookies may be unavailable */ }
    window.location.assign(admin ? '/admin/login' : '/login_page');
  }
  return response;
}
