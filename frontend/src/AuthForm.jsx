import { useState } from 'react'
import { ArrowRight, Eye, EyeOff, LockKeyhole, UserRound } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router'
import { login, signup } from './api/auth.js'
import { validateCredentials } from './validation.js'

export default function AuthForm({ registering = false, initialError, onLogin }) {
  const navigate = useNavigate()
  const { state } = useLocation()
  const [errors, setErrors] = useState({})
  const [message, setMessage] = useState(initialError)
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const title = registering ? '회원가입' : '로그인'

  async function submit(event) {
    event.preventDefault()
    if (busy) return
    const form = event.currentTarget
    const credentials = Object.fromEntries(new FormData(form))
    const problems = validateCredentials(credentials)
    setErrors(problems)
    setMessage(null)
    const first = Object.keys(problems)[0]
    if (first) {
      form.elements.namedItem(first).focus()
      return
    }

    setBusy(true)
    try {
      if (registering) {
        const { username } = await signup(credentials)
        navigate('/login', { replace: true, state: { registered: username } })
      } else {
        onLogin(await login(credentials))
      }
    } catch (error) {
      setMessage(error.message)
    } finally {
      setBusy(false)
    }
  }

  function clearError(event) {
    const field = event.target.name
    if (errors[field]) setErrors({ ...errors, [field]: null })
    setMessage(null)
  }

  return (
    <section className="auth" aria-labelledby="title">
      <h1 id="title">{title}</h1>
      {state?.registered ? (
        <p className="success" role="status">가입이 완료됐어요. 로그인해 주세요.</p>
      ) : (
        <p>{registering ? 'Mori와 함께할 계정을 만들어 주세요.' : 'AI 챗봇 Mori와 대화를 시작해 보세요.'}</p>
      )}
      <form onSubmit={submit} onChange={clearError} noValidate>
        <div className="field">
          <label htmlFor="username">아이디</label>
          <div className="control">
            <UserRound aria-hidden="true" />
            <input
              id="username" name="username" autoComplete="username" spellCheck={false}
              autoCapitalize="none" defaultValue={state?.registered} required
              placeholder={registering ? '영문, 숫자, 밑줄(_) 3~30자' : '아이디를 입력해 주세요'}
              aria-invalid={!!errors.username} aria-describedby="username-error"
            />
          </div>
          <small id="username-error" role="alert">{errors.username}</small>
        </div>
        <div className="field">
          <label htmlFor="password">비밀번호</label>
          <div className="control">
            <LockKeyhole aria-hidden="true" />
            <input
              id="password" name="password" type={showPassword ? 'text' : 'password'} required
              autoComplete={registering ? 'new-password' : 'current-password'}
              placeholder={registering ? '8자 이상 입력해 주세요' : '비밀번호를 입력해 주세요'}
              aria-invalid={!!errors.password} aria-describedby="password-error"
            />
            <button
              type="button" className="reveal"
              aria-label={showPassword ? '비밀번호 숨기기' : '비밀번호 보기'}
              onClick={() => setShowPassword(!showPassword)}
            >
              {showPassword ? <EyeOff /> : <Eye />}
            </button>
          </div>
          <small id="password-error" role="alert">{errors.password}</small>
        </div>
        {message && <p className="error" role="alert">{message}</p>}
        <button className="primary" disabled={busy}>
          {busy ? '처리 중…' : title} <ArrowRight size={19} aria-hidden="true" />
        </button>
      </form>
      <p className="switch">
        {registering ? '이미 계정이 있으신가요?' : '아직 계정이 없으신가요?'}{' '}
        <Link to={registering ? '/login' : '/signup'}>{registering ? '로그인' : '회원가입'}</Link>
      </p>
    </section>
  )
}
