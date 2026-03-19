const BASE = ''

export function useApi() {
  async function api(method, url, body = null) {
    const opts = { method, headers: { 'Content-Type': 'application/json' } }
    if (body != null) opts.body = JSON.stringify(body)
    const r = await fetch(BASE + url, opts)
    if (!r.ok) {
      const text = await r.text()
      try {
        const j = JSON.parse(text)
        throw new Error(j.error || j.message || `请求失败 ${r.status}`)
      } catch (e) {
        if (e instanceof Error && e.message.startsWith('请求失败')) throw e
        throw new Error(text || r.statusText || `请求失败 ${r.status}`)
      }
    }
    return r.json()
  }
  return { api, BASE }
}
