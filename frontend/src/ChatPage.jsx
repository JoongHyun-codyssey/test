import { useState } from 'react'
import { History, LogOut, MessagesSquare } from 'lucide-react'
import ChatHistory from './chat/ChatHistory.jsx'
import Conversation from './chat/Conversation.jsx'
import './chat.css'

export default function ChatPage({ user, onLogout }) {
  const [historyOpen, setHistoryOpen] = useState(false)
  const [chats, setChats] = useState([])

  return (
    <main className="workspace">
      <header className="chat-header">
        <div className="brand"><img src="/mori.svg" alt="" />Mori</div>
        <nav aria-label="대화 메뉴">
          <button aria-pressed={!historyOpen} onClick={() => setHistoryOpen(false)}>
            <MessagesSquare size={17} />채팅
          </button>
          <button aria-pressed={historyOpen} onClick={() => setHistoryOpen(true)}>
            <History size={17} />대화 기록
          </button>
        </nav>
        <div className="account">
          <span className="avatar" aria-hidden="true">{user.username[0].toUpperCase()}</span>
          <span className="username" title={user.username}>{user.username}</span>
          <button aria-label="로그아웃" title="로그아웃" onClick={onLogout}><LogOut size={18} /></button>
        </div>
      </header>
      <Conversation
        visible={!historyOpen}
        chats={chats}
        onAnswer={(chat) => setChats((items) => [...items, chat])}
      />
      {historyOpen && <ChatHistory key={chats.length} />}
    </main>
  )
}
