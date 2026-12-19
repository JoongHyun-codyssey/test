export function validateCredentials({ username, password }) {
  const errors = {}
  if (!username.trim()) {
    errors.username = '아이디를 입력해 주세요.'
  } else if (!/^[A-Za-z0-9_]{3,30}$/.test(username)) {
    errors.username = '영문, 숫자, 밑줄(_)로 3~30자를 입력해 주세요.'
  }
  if (!password.trim()) {
    errors.password = '비밀번호를 입력해 주세요.'
  } else if (Array.from(password).length < 8) {
    errors.password = '비밀번호는 8자 이상이어야 합니다.'
  }
  return errors
}

export const QUESTION_LIMIT = 1000

export function validateQuestion(input) {
  const question = input.trim()
  const length = Array.from(question).length
  let error = ''
  if (!length) error = '질문을 입력해 주세요.'
  else if (length > QUESTION_LIMIT) error = '질문은 1,000자 이하로 입력해 주세요.'
  return { question, length, error }
}
