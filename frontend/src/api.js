const API_BASE = '/api'

export async function api(endpoint, options = {}) {
  const url = endpoint.startsWith('http') ? endpoint : `${API_BASE}${endpoint}`
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) {
    let message = res.statusText
    try {
      const text = await res.text()
      const json = JSON.parse(text)
      // FastAPI returns { detail: "..." } for HTTPExceptions
      message = json.detail || json.message || text || res.statusText
    } catch {
      // Not JSON — use statusText
    }
    const err = new Error(message)
    err.status = res.status
    throw err
  }
  return res.json()
}

export async function uploadDemo(file, steamId) {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch(`${API_BASE}/matches/upload?player_steam_id=${steamId}`, {
    method: 'POST',
    body: form,
  })
  if (!res.ok) throw new Error(`Upload failed: ${res.statusText}`)
  return res.json()
}
