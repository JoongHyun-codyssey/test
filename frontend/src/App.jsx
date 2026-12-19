import { useEffect, useState } from 'react'
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router'
import { getMe } from './api/auth.js'
import { authEvents, session } from './api/client.js'
import AuthForm from './AuthForm.jsx'
import ChatPage from './ChatPage.jsx'

function AuthLayout({ children }) {
  return (
    <div className="auth-shell">
      <main className="auth-card">
        <div className="landscape">
          <div className="brand"><img src="/mori.svg" alt="" />Mori</div>
        </div>
        <div className="panel">{children}</div>
      </main>
    </div>
  )
}

export default function App() {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [loginError, setLoginError] = useState(null)
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(() => Boolean(session.getToken()))
  const [restoreError, setRestoreError] = useState(null)

  useEffect(() => {
    function unauthorized(event) {
      setUser(null)
      setRestoreError(null)
      setLoginError(event.detail)
    }
    authEvents.addEventListener('unauthorized', unauthorized)
    return () => authEvents.removeEventListener('unauthorized', unauthorized)
  }, [])

  // The login form takes ownership of the message once the redirect completes.
  useEffect(() => {
    if (!checking && pathname === '/login') setLoginError(null)
  }, [checking, pathname, loginError])

  useEffect(() => {
    if (!checking) return
    const controller = new AbortController()
    const { signal } = controller
    getMe(signal)
      .then((profile) => {
        if (!signal.aborted) setUser(profile)
      })
      .catch((error) => {
        if (!signal.aborted && session.getToken()) setRestoreError(error.message)
      })
      .finally(() => {
        if (!signal.aborted) setChecking(false)
      })
    return () => controller.abort()
  }, [checking])

  function startSession({ access_token, user }) {
    session.save(access_token)
    setUser(user)
  }

  function logout() {
    session.clear()
    setRestoreError(null)
    setUser(null)
    navigate('/login', { replace: true })
  }

  if (user) {
    return (
      <Routes>
        <Route path="/chat" element={<ChatPage user={user} onLogout={logout} />} />
        <Route path="*" element={<Navigate to="/chat" replace />} />
      </Routes>
    )
  }

  if (loginError && pathname !== '/login') return <Navigate to="/login" replace />

  return (
    <AuthLayout>
      {checking ? (
        <p role="status">로그인 상태를 확인하고 있어요…</p>
      ) : restoreError ? (
        <section>
          <p role="alert">{restoreError}</p>
          <button className="primary" onClick={() => {
            setRestoreError(null)
            setChecking(true)
          }}>다시 시도</button>
          <button className="secondary" onClick={logout}>로그아웃</button>
        </section>
      ) : (
        <Routes>
          <Route path="/login" element={<AuthForm key="login" initialError={loginError} onLogin={startSession} />} />
          <Route path="/signup" element={<AuthForm key="signup" registering />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      )}
    </AuthLayout>
  )
}
