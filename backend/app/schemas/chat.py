from pydantic import BaseModel, field_validator

QUESTION_MAX_LENGTH = 1000


class ChatRequest(BaseModel):
    question: str

    @field_validator("question")
    @classmethod
    def _check_question(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("질문을 입력해 주세요.")
        if len(v) > QUESTION_MAX_LENGTH:
            raise ValueError(f"질문은 {QUESTION_MAX_LENGTH:,}자 이하로 입력해 주세요.")
        return v


class ChatItem(BaseModel):
    chat_id: int
    question: str
    answer: str
    created_at: str


class ChatResponse(ChatItem):
    pass


class ChatListResponse(BaseModel):
    total: int
    items: list[ChatItem]
