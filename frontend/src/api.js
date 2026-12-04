// Small fetch wrapper: adds the login token and turns API errors into readable messages.
const TOKEN_KEY = 'aankdo_token'

export const auth = {
  get token() {
    try { return localStorage.getItem(TOKEN_KEY) } catch { return null }
  },
  set(token) {
    try { localStorage.setItem(TOKEN_KEY, token) } catch { /* private mode */ }
  },
  clear() {
    try { localStorage.removeItem(TOKEN_KEY) } catch { /* ignore */ }
  },
}

export async function api(path, { method = 'GET', body, form } = {}) {
  const headers = {}
  if (auth.token) headers.Authorization = `Bearer ${auth.token}`
  let payload
  if (form) payload = form
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  const res = await fetch(path, { method, headers, body: payload })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    if (res.status === 401 && headers.Authorization) {
      // The saved login is no longer valid (expired, or a demo that was cleaned up): sign out everywhere
      auth.clear()
      window.dispatchEvent(new Event('aankdo:signed-out'))
    }
    const detail = Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join(', ') : data.detail
    const err = new Error(detail || `Something went wrong (${res.status})`)
    err.status = res.status
    throw err
  }
  return data
}
