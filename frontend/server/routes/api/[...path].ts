
import { defineHandler } from 'nitro'
import { useRuntimeConfig } from 'nitro/runtime-config'

export default defineHandler(async (event) => {
  const config = useRuntimeConfig()
  const backendBase = config.backendInternalUrl

  if (!backendBase) {
    return Response.json(
      { detail: 'Backend service binding is missing' },
      { status: 500 }
    )
  }

  const incoming = new URL(event.req.url)

  const target = new URL(
    incoming.pathname + incoming.search,
    backendBase.endsWith('/')
      ? backendBase
      : `${backendBase}/`
  )

  const headers = new Headers(event.req.headers)

  headers.delete('host')
  headers.delete('content-length')
  headers.delete('connection')

  // Avoid compression mismatch between proxy and browser.
  headers.delete('accept-encoding')

  const method = event.req.method.toUpperCase()

  const options: RequestInit = {
    method,
    headers,
    redirect: 'manual'
  }

  if (method !== 'GET' && method !== 'HEAD') {
    options.body = await event.req.arrayBuffer()
  }

  const response = await fetch(target, options)

  // Forward headers safely.
  const responseHeaders = new Headers(response.headers)

  responseHeaders.delete('content-encoding')
  responseHeaders.delete('content-length')
  responseHeaders.delete('transfer-encoding')
  responseHeaders.delete('connection')

  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers: responseHeaders
  })
})
