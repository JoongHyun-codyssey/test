import { useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight, History, RefreshCw } from 'lucide-react'
import { getChatHistory, PAGE_SIZE } from '../api/chat.js'
import { ChatError, ChatTime } from './ChatMessages.jsx'

export default function ChatHistory() {
  const [offset, setOffset] = useState(0)
  const [page, setPage] = useState(null)
  const [error, setError] = useState(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    getChatHistory(offset, signal)
      .then((data) => {
        if (!signal.aborted) setPage(data)
      })
      .catch((problem) => {
        if (!signal.aborted) setError(problem)
      })
    return () => controller.abort()
  }, [offset, attempt])

  function changePage(nextOffset) {
    setPage(null)
    setOffset(nextOffset)
  }

  return (
    <section className="history-view" aria-label="내 대화 기록">
      <div className="history-heading">
        <h1>내 대화 기록</h1>
        {page && <span>총 {page.total.toLocaleString()}건</span>}
      </div>
      {error ? (
        <div className="history-status">
          <ChatError error={error} />
          <button onClick={() => {
            setError(null)
            setAttempt(attempt + 1)
          }}><RefreshCw size={16} /> 다시 시도</button>
        </div>
      ) : !page ? (
        <p role="status">대화 기록을 불러오고 있어요…</p>
      ) : !page.items.length ? (
        <div className="history-status">
          <History size={32} aria-hidden="true" />
          <p>아직 저장된 대화가 없어요.</p>
        </div>
      ) : (
        <>
          {page.items.map((chat) => (
            <article className="record" key={chat.chat_id}>
              <ChatTime value={chat.created_at} />
              <h2>{chat.question}</h2>
              <p>{chat.answer}</p>
            </article>
          ))}
          {page.total > PAGE_SIZE && (
            <nav className="pages" aria-label="대화 기록 페이지">
              <button disabled={!offset} onClick={() => changePage(offset - PAGE_SIZE)}>
                <ChevronLeft size={16} /> 이전
              </button>
              <span>{offset / PAGE_SIZE + 1} / {Math.ceil(page.total / PAGE_SIZE)}</span>
              <button disabled={offset + PAGE_SIZE >= page.total} onClick={() => changePage(offset + PAGE_SIZE)}>
                다음 <ChevronRight size={16} />
              </button>
            </nav>
          )}
        </>
      )}
    </section>
  )
}
