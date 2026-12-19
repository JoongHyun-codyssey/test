import { request } from './client.js'

export function sendQuestion(question, signal) {
  return request('/chat', { method: 'POST', body: { question }, signal })
}

export const PAGE_SIZE = 20

export function getChatHistory(offset = 0, signal) {
  return request(`/me/chats?limit=${PAGE_SIZE}&offset=${offset}`, { signal })
}
