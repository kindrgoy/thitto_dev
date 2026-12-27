const HOP_BY_HOP_HEADERS = new Set([
  'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization',
  'te', 'trailer', 'transfer-encoding', 'upgrade', 'host', 'content-length',
  'content-encoding'
])

export default async function handler(req, res) {
  const backendBase = process.env.BACKEND_INTERNAL_URL
  if (!backendBase) {
    res.statusCode = 500
    res.setHeader('content-type', 'application/json; charset=utf-8')
    res.end(JSON.stringify({ detail: 'Backend service binding is not configured.' }))
    return
  }

  try {
    // Keep the original /api/... path and query string. FastAPI already defines
    // its routes with the /api prefix.
    const target = new URL(req.url || '/api', backendBase)
    const headers = new Headers()
    for (const [name, value] of Object.entries(req.headers)) {
      if (value == null || HOP_BY_HOP_HEADERS.has(name.toLowerCase())) continue
      if (Array.isArray(value)) headers.set(name, value.join(', '))
      else headers.set(name, String(value))
    }

    const method = (req.method || 'GET').toUpperCase()
    const init = { method, headers, redirect: 'manual' }
    if (method !== 'GET' && method !== 'HEAD') {
      const chunks = []
      for await (const chunk of req) chunks.push(Buffer.from(chunk))
      init.body = Buffer.concat(chunks)
    }

    const upstream = await fetch(target, init)
    res.statusCode = upstream.status
    for (const [name, value] of upstream.headers) {
      if (HOP_BY_HOP_HEADERS.has(name.toLowerCase()) || name.toLowerCase() === 'set-cookie') continue
      res.setHeader(name, value)
    }
    const cookies = upstream.headers.getSetCookie?.() || []
    if (cookies.length) res.setHeader('set-cookie', cookies)

    const body = method === 'HEAD' ? null : Buffer.from(await upstream.arrayBuffer())
    res.end(body)
  } catch (error) {
    console.error('Backend proxy error:', error)
    res.statusCode = 502
    res.setHeader('content-type', 'application/json; charset=utf-8')
    res.end(JSON.stringify({ detail: 'The backend service could not be reached.' }))
  }
}
