import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import { getMe, login, signup } from '../src/api/auth.js'
import { getChatHistory, sendQuestion } from '../src/api/chat.js'
import { authEvents, session } from '../src/api/client.js'

const credentials = { username: 'test_123', password: '테스트 비밀번호' }

beforeEach(() => {
  const items = new Map()
  Object.defineProperty(globalThis, 'sessionStorage', {
    configurable: true,
    value: {
      getItem: (key) => items.get(key) ?? null,
      setItem: (key, value) => items.set(key, value),
      removeItem: (key) => items.delete(key),
    },
  })
})

test('회원가입·로그인 요청에 계약 필드와 JSON 헤더를 전달한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({}))
  await signup(credentials)
  await login(credentials)
  for (const [index, path] of ['signup', 'login'].entries()) {
    const [url, options] = fetch.mock.calls[index].arguments
    assert.equal(url, 'http://localhost:8000/api/auth/' + path)
    assert.equal(options.method, 'POST')
    assert.equal(options.headers['Content-Type'], 'application/json; charset=utf-8')
    assert.equal(options.headers.Authorization, undefined)
    assert.deepEqual(JSON.parse(options.body), credentials)
  }
})

test('내 정보 조회 시 저장한 Bearer 토큰을 첨부한다', async (t) => {
  const user = { user_id: 1, username: credentials.username }
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(user))
  session.save('test-token')
  assert.deepEqual(await getMe(), user)
  const [url, options] = fetch.mock.calls[0].arguments
  assert.equal(url, 'http://localhost:8000/api/auth/me')
  assert.equal(options.method, 'GET')
  assert.equal(options.headers.Authorization, 'Bearer test-token')
})

test('토큰 없는 로그인 실패는 서버 메시지만 전달하고 unauthorized 이벤트를 발행하지 않는다', async (t) => {
  const message = '아이디 또는 비밀번호가 올바르지 않습니다.'
  t.mock.method(globalThis, 'fetch', async () => Response.json({ message }, { status: 401 }))
  const listener = t.mock.fn()
  authEvents.addEventListener('unauthorized', listener)
  t.after(() => authEvents.removeEventListener('unauthorized', listener))

  await assert.rejects(login(credentials), { message })
  assert.equal(listener.mock.callCount(), 0)
})

test('현재 토큰으로 보낸 요청에 401이 오면 토큰을 삭제하고 라우터에 서버 메시지를 전달한다', async (t) => {
  const message = '인증이 만료되었습니다.'
  t.mock.method(globalThis, 'fetch', async () => Response.json({ message }, { status: 401 }))
  session.save('expired')
  const listener = t.mock.fn()
  authEvents.addEventListener('unauthorized', listener, { once: true })
  await assert.rejects(getMe(), { message })
  assert.equal(session.getToken(), null)
  assert.equal(listener.mock.calls[0].arguments[0].detail, message)
})

test('이전 세션의 401 응답은 새 토큰을 삭제하지 않는다', async (t) => {
  t.mock.method(globalThis, 'fetch', async () => new Response(null, { status: 401 }))
  session.save('old')
  const pending = getMe()
  session.save('new')
  await assert.rejects(pending)
  assert.equal(session.getToken(), 'new')
})

test('409 응답은 서버의 message를 그대로 표시할 수 있도록 전달한다', async (t) => {
  const message = '이미 사용 중인 아이디입니다.'
  t.mock.method(globalThis, 'fetch', async () => Response.json({ message }, { status: 409 }))
  await assert.rejects(signup(credentials), { message })
})

const chat = {
  chat_id: 42,
  question: '저녁 메뉴를 추천해 줘',
  answer: '버섯 리소토는 어때요?',
  created_at: '2026-12-19T08:05:12Z',
}

test('질문은 인증 헤더와 question만 보내고 저장된 대화를 반환한다', async (t) => {
  session.save('user-token')
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(chat))
  assert.deepEqual(await sendQuestion(chat.question), chat)
  const [url, options] = fetch.mock.calls[0].arguments
  assert.equal(url, 'http://localhost:8000/api/chat')
  assert.equal(options.method, 'POST')
  assert.equal(options.headers.Authorization, 'Bearer user-token')
  assert.deepEqual(JSON.parse(options.body), { question: chat.question })
})

test('내 대화 기록은 인증 헤더와 limit, offset을 사용한다', async (t) => {
  session.save('user-token')
  const page = { total: 21, items: [chat] }
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(page))
  await getChatHistory()
  assert.deepEqual(await getChatHistory(20), page)
  for (const [index, call] of fetch.mock.calls.entries()) {
    const [url, options] = call.arguments
    assert.equal(url, `http://localhost:8000/api/me/chats?limit=20&offset=${index * 20}`)
    assert.equal(options.method, 'GET')
    assert.equal(options.headers.Authorization, 'Bearer user-token')
  }
})

for (const [status, error_code] of [[504, 'AI_TIMEOUT'], [502, 'AI_API_ERROR'], [400, 'INVALID_INPUT']]) {
  test(`${status} 오류는 ${error_code}와 서버 메시지를 보존한다`, async (t) => {
    const problem = { error_code, message: '서버에서 보낸 안내입니다.' }
    t.mock.method(globalThis, 'fetch', async () => Response.json(problem, { status }))
    await assert.rejects(sendQuestion(chat.question), problem)
  })
}

test('기록 탭을 닫으면 전달한 신호로 진행 중인 요청을 취소할 수 있다', async (t) => {
  const controller = new AbortController()
  t.mock.method(globalThis, 'fetch', (_, { signal }) => new Promise((_, reject) => {
    signal.addEventListener('abort', () => reject(signal.reason), { once: true })
  }))
  const pending = getChatHistory(0, controller.signal)
  controller.abort()
  await assert.rejects(pending, { name: 'AbortError' })
})

test('기록 조회 연결 실패 시 세션을 유지하고 사용자에게 연결 오류를 알린다', async (t) => {
  session.save('user-token')
  t.mock.method(globalThis, 'fetch', async () => { throw new TypeError('Failed to fetch') })
  await assert.rejects(getChatHistory(), /서버에 연결할 수 없습니다/)
  assert.equal(session.getToken(), 'user-token')
})
