import { LogOut } from 'lucide-react'

export default function ChatPage({ user, onLogout }) {
  return (
    <section className="chat">
      <h1>{user.username}님, 반가워요!</h1>
      <p>Mori 챗봇과의 대화 기능을 준비하고 있어요.</p>
      <button className="primary" onClick={onLogout}>
        로그아웃 <LogOut size={18} aria-hidden="true" />
      </button>
    </section>
  )
}
