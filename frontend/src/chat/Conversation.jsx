import { useEffect, useRef, useState } from 'react'
import { ArrowUp, BookOpen, Lightbulb, PenLine } from 'lucide-react'
import { sendQuestion } from '../api/chat.js'
import { QUESTION_LIMIT, validateQuestion } from '../validation.js'
import { ChatError, ChatTurn } from './ChatMessages.jsx'

const suggestions = [
  [Lightbulb, '아이디어 찾기', '친구들과 주말에 할 수 있는 색다른 활동을 추천해 줘.'],
  [PenLine, '글쓰기', '오랜 친구에게 보낼 따뜻한 안부 편지를 써 줘.'],
  [BookOpen, '공부 계획', '하루 30분씩 영어를 공부할 일주일 계획을 짜 줘.'],
]

export default function Conversation({ chats, onAnswer, visible }) {
  const [draft, setDraft] = useState('')
  const [pending, setPending] = useState('')
  const [error, setError] = useState(null)
  const [submitted, setSubmitted] = useState(false)
  const request = useRef(null)
  const input = useRef(null)
  const log = useRef(null)
  const { question, length, error: warning } = validateQuestion(draft)
  const showWarning = Boolean(warning) && (submitted || length > QUESTION_LIMIT || draft !== '')
  const started = chats.length > 0 || Boolean(pending)

  useEffect(() => () => request.current?.abort(), [])

  useEffect(() => {
    if (visible && log.current) log.current.scrollTop = log.current.scrollHeight
  }, [chats, pending, visible])

  function edit(value) {
    setDraft(value)
    setSubmitted(false)
    setError(null)
  }

  async function submit(event) {
    event.preventDefault()
    if (request.current) return
    if (warning) {
      setSubmitted(true)
      input.current.focus()
      return
    }
    const controller = new AbortController()
    request.current = controller
    edit('')
    setPending(question)
    try {
      const chat = await sendQuestion(question, controller.signal)
      if (!controller.signal.aborted) onAnswer(chat)
    } catch (problem) {
      if (!controller.signal.aborted) {
        setDraft(draft)
        setError(problem)
      }
    } finally {
      request.current = null
      if (!controller.signal.aborted) {
        setPending('')
        input.current.focus()
      }
    }
  }

  function onKeyDown(event) {
    // Some browsers clear isComposing before the last keydown of a Korean syllable.
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing || event.keyCode === 229) return
    event.preventDefault()
    if (!event.repeat) event.currentTarget.form.requestSubmit()
  }

  return (
    <section className={started ? 'conversation active' : 'conversation welcome'} hidden={!visible} aria-label="Mori와 대화">
      {started ? (
        <div className="thread" role="log" aria-label="현재 대화" ref={log}>
          {chats.map((chat) => <ChatTurn key={chat.chat_id} chat={chat} />)}
          {pending && <ChatTurn chat={{ question: pending }} />}
        </div>
      ) : (
        <div className="greeting">
          <div className="greeting-art" aria-hidden="true" />
          <h1>오늘은 무엇이 궁금하세요?</h1>
        </div>
      )}
      <form className="composer" onSubmit={submit}>
        {error && <ChatError error={error} />}
        <div className="input-box">
          <textarea
            aria-label="질문" placeholder="Mori에게 질문해 보세요" rows={2} ref={input}
            value={draft} readOnly={Boolean(pending)} onChange={(event) => edit(event.target.value)}
            onKeyDown={onKeyDown} aria-describedby="question-info"
            aria-invalid={showWarning}
          />
          <div className="composer-bar" id="question-info">
            {showWarning ? (
              <span className="warning" role="alert">{warning}</span>
            ) : <span className="hint">Enter 전송 · Shift + Enter 줄바꿈</span>}
            <span className="counter">{length.toLocaleString('ko-KR')} / 1,000</span>
            <button className="send" disabled={Boolean(pending)} aria-label="전송" title="전송">
              <ArrowUp size={22} aria-hidden="true" />
            </button>
          </div>
        </div>
      </form>
      {!started && (
        <div className={draft ? 'suggestions has-draft' : 'suggestions'}>
          {suggestions.map(([Icon, label, text]) => (
            <button key={label} onClick={() => {
              edit(text)
              input.current.focus()
            }}><Icon size={16} aria-hidden="true" />{label}</button>
          ))}
        </div>
      )}
    </section>
  )
}
