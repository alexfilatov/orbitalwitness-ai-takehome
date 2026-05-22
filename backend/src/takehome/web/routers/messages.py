from __future__ import annotations

import json
from collections.abc import AsyncIterator

import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import StreamingResponse

from takehome.db.models import Message
from takehome.db.session import get_session
from takehome.services.conversation import get_conversation, update_conversation
from takehome.services.llm import generate_title
from takehome.services.qa import answer_question
from takehome.web.serializers import UtcDatetime, _to_utc_iso

logger = structlog.get_logger()

router = APIRouter(tags=["messages"])


# --------------------------------------------------------------------------- #
# Schemas
# --------------------------------------------------------------------------- #


class MessageOut(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    sources_cited: int
    citations: list[dict[str, object]] = []
    created_at: UtcDatetime

    model_config = {"from_attributes": True}


class MessageCreate(BaseModel):
    content: str


# --------------------------------------------------------------------------- #
# Endpoints
# --------------------------------------------------------------------------- #


@router.get(
    "/api/conversations/{conversation_id}/messages",
    response_model=list[MessageOut],
)
async def list_messages(
    conversation_id: str,
    session: AsyncSession = Depends(get_session),
) -> list[MessageOut]:
    """List all messages in a conversation, ordered by creation time."""
    # Verify the conversation exists
    conversation = await get_conversation(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
    )
    result = await session.execute(stmt)
    messages = list(result.scalars().all())

    return [
        MessageOut(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,
            content=m.content,
            sources_cited=m.sources_cited,
            citations=m.citations,
            created_at=m.created_at,
        )
        for m in messages
    ]


@router.post("/api/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: str,
    body: MessageCreate,
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    """Send a user message and stream back the AI response via SSE."""
    # Verify the conversation exists
    conversation = await get_conversation(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Save the user message
    user_message = Message(
        conversation_id=conversation_id,
        role="user",
        content=body.content,
    )
    session.add(user_message)
    await session.commit()
    await session.refresh(user_message)

    logger.info("User message saved", conversation_id=conversation_id, message_id=user_message.id)

    # Load conversation history (exclude the message we just saved, it will be the user_message param)
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .where(Message.id != user_message.id)
        .order_by(Message.created_at.asc())
    )
    result = await session.execute(stmt)
    history_messages = list(result.scalars().all())

    conversation_history: list[dict[str, str]] = [
        {"role": m.role, "content": m.content} for m in history_messages
    ]

    # Determine if this is the first user message (for title generation)
    user_msg_count = sum(1 for m in history_messages if m.role == "user")
    is_first_message = user_msg_count == 0

    async def event_stream() -> AsyncIterator[str]:
        """Generate SSE events with the agentic answer and verified citations."""
        from takehome.db.session import async_session as session_factory

        # Build a short plain-text history for the agent.
        history = "\n".join(
            f"{m['role'].capitalize()}: {m['content']}" for m in conversation_history
        )

        answer = ""
        citations: list[dict[str, object]] = []
        try:
            async with session_factory() as work_session:
                answer, citations = await answer_question(
                    work_session, conversation_id, body.content, history
                )
        except Exception:
            logger.exception("Error answering question", conversation_id=conversation_id)
            answer = "I'm sorry, an error occurred while generating a response. Please try again."

        # Stream the answer text in word groups so the UI still animates.
        words = answer.split(" ")
        for i in range(0, len(words), 6):
            piece = " ".join(words[i : i + 6])
            if i + 6 < len(words):
                piece += " "
            yield f"data: {json.dumps({'type': 'content', 'content': piece})}\n\n"

        # Emit verified citations.
        yield f"data: {json.dumps({'type': 'citations', 'citations': citations})}\n\n"

        async with session_factory() as save_session:
            assistant_message = Message(
                conversation_id=conversation_id,
                role="assistant",
                content=answer,
                sources_cited=len(citations),
                citations=citations,
            )
            save_session.add(assistant_message)
            await save_session.commit()
            await save_session.refresh(assistant_message)

            if is_first_message:
                try:
                    title = await generate_title(body.content)
                    await update_conversation(save_session, conversation_id, title)
                except Exception:
                    logger.exception("Failed to generate title", conversation_id=conversation_id)

            yield f"data: {json.dumps({'type': 'message', 'message': {'id': assistant_message.id, 'conversation_id': assistant_message.conversation_id, 'role': assistant_message.role, 'content': assistant_message.content, 'sources_cited': assistant_message.sources_cited, 'citations': assistant_message.citations, 'created_at': _to_utc_iso(assistant_message.created_at)}})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'sources_cited': len(citations), 'message_id': assistant_message.id})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
