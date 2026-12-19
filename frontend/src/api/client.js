const baseUrl = (import.meta.env?.VITE_API_BASE_URL || 'http://localhost:8000/api')
  .replace(/\/+$/, '')
const tokenKey = 'access_token'

export const session = {
  getToken: () => sessionStorage.getItem(tokenKey),
  save: (token) => sessionStorage.setItem(tokenKey, token),
  clear: () => sessionStorage.removeItem(tokenKey),
}

export const authEvents = new EventTarget()

export async function request(path, { method = 'GET', body, signal } = {}) {
  const token = session.getToken()
  const headers = { 'Content-Type': 'application/json; charset=utf-8' }
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(baseUrl + path, {
      method,
      headers,
      body: JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new Error('서버에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.')
  }

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const message = data?.message || '요청을 처리하지 못했습니다. 다시 시도해 주세요.'
    // Only invalidate the session that sent the rejected token.
    if (response.status === 401 && token && token === session.getToken()) {
      session.clear()
      authEvents.dispatchEvent(new CustomEvent('unauthorized', { detail: message }))
    }
    const error = new Error(message)
    error.error_code = data?.error_code
    throw error
  }
  if (!data) throw new Error('서버 응답을 확인할 수 없습니다.')
  return data
}
