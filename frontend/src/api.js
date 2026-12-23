import { apiFetch } from '../static/js/api.js'

export async function api(path, method = 'GET', data) {
  const response = await apiFetch(path, {
    method,
    ...(data && {
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),
  })
  const body = await response.json().catch(() => null)
  if (!response.ok || !body)
    throw new Error(body?.error || body?.msg || 'Unable to complete this request. Please try again.')
  return body
}

export const missing = (t) => !t.source_title || !t.source_url
