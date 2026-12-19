import { request } from './client.js'

export function signup(credentials) {
  return request('/auth/signup', { method: 'POST', body: credentials })
}

export function login(credentials) {
  return request('/auth/login', { method: 'POST', body: credentials })
}

export function getMe(signal) {
  return request('/auth/me', { signal })
}
