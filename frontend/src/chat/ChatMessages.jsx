import { CircleAlert, LoaderCircle } from 'lucide-react'

export function ChatError({ error }) {
  return (
    <div className="chat-error" role="alert">
      <CircleAlert size={17} aria-hidden="true" />
      <div>{error.message} {error.error_code && <code>{error.error_code}</code>}</div>
    </div>
  )
}

export function ChatTime({ value }) {
  return <time dateTime={value}>{value.slice(0, 10)} {value.slice(11, 16)} UTC</time>
}

export function ChatTurn({ chat }) {
  return (
    <article className="turn">
      <p className="question" aria-label="내 질문">{chat.question}</p>
      <div className="answer">
        <img src="/mori.svg" width="32" height="32" alt="" />
        <div>
          <strong>Mori</strong>
          {chat.created_at && <ChatTime value={chat.created_at} />}
          {chat.answer == null ? (
            <p className="waiting" role="status">
              <LoaderCircle size={16} aria-hidden="true" />답변을 준비하고 있어요…
            </p>
          ) : <p>{chat.answer}</p>}
        </div>
      </div>
    </article>
  )
}
