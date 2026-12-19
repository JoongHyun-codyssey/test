import assert from 'node:assert/strict'
import { test } from 'node:test'
import { validateCredentials } from '../src/validation.js'

test('아이디 3자와 30자, 비밀번호 8자 경계를 허용한다', () => {
  for (const username of ['A_3', 'a'.repeat(30)]) {
    assert.deepEqual(validateCredentials({ username, password: 'abcdefgh' }), {})
  }
})

test('아이디 길이, 공백 및 허용 문자 규칙을 검증한다', () => {
  for (const username of ['', '   ', 'ab', 'a'.repeat(31), 'a b', '가나다', 'abc!', ' abc']) {
    assert.ok(validateCredentials({ username, password: 'abcdefgh' }).username)
  }
})

test('비밀번호는 공백만 있거나 유니코드 문자 기준 8자 미만이면 거절한다', () => {
  for (const password of ['', '        ', 'abcdefg', 'abcdef😊']) {
    assert.ok(validateCredentials({ username: 'abc', password }).password)
  }
})
