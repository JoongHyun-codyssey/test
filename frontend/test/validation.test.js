import assert from 'node:assert/strict'
import { test } from 'node:test'
import { validateCredentials, validateQuestion } from '../src/validation.js'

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

test('질문은 빈 문자열과 공백만 있는 입력을 거절한다', () => {
  for (const text of ['', '   ', '\n\t  ']) {
    assert.ok(validateQuestion(text).error)
  }
})

test('앞뒤 공백을 제거하되 내부 줄바꿈을 보존하고 1,000자를 허용한다', () => {
  const question = '가\n' + '😊'.repeat(998)
  assert.deepEqual(validateQuestion('  ' + question + '\n'), { question, length: 1000, error: '' })
})

test('1,001자는 자르지 않고 입력 오류로 안내한다', () => {
  const result = validateQuestion('가'.repeat(1001))
  assert.equal(result.length, 1001)
  assert.ok(result.error)
})
