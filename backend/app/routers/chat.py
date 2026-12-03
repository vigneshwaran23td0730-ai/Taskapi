from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import ChatMessage, User
from app.schemas import ChatAskRequest, ChatHistoryResponse, ChatMessageResponse, ErrorResponse
from app.services.ai_service import AIService, get_ai_service

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post(
    "/ask",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ask AI question",
    responses={
        401: {"model": ErrorResponse, "description": "Missing or invalid JWT token"},
        422: {"model": ErrorResponse, "description": "Validation error"},
        502: {"model": ErrorResponse, "description": "AI provider error"},
    },
)
async def ask_ai_question(
    payload: ChatAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIService = Depends(get_ai_service),
) -> ChatMessageResponse:
    """Submit a question to the AI assistant and store the Q&A pair in PostgreSQL."""
    recent_rows = db.execute(
        select(ChatMessage.question, ChatMessage.answer)
        .where(ChatMessage.user_id == current_user.id)
        .order_by(desc(ChatMessage.created_at), desc(ChatMessage.id))
        .limit(4)
    ).all()
    recent_history = list(reversed([(row[0], row[1]) for row in recent_rows]))

    ai_result = await ai_service.ask(
        question=payload.question,
        history=recent_history,
        override_provider=payload.provider,
        override_api_key=payload.api_key,
        override_model=payload.model,
    )

    record = ChatMessage(
        user_id=current_user.id,
        question=payload.question,
        answer=ai_result.answer,
        provider=ai_result.provider,
        model_used=ai_result.model_used,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return ChatMessageResponse.model_validate(record)


@router.get(
    "/history",
    response_model=ChatHistoryResponse,
    summary="Retrieve chat history",
    responses={
        401: {"model": ErrorResponse, "description": "Missing or invalid JWT token"},
    },
)
def get_chat_history(
    limit: int = Query(default=50, ge=1, le=100, description="Maximum number of messages to return"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
    order: Literal["asc", "desc"] = Query(
        default="desc",
        description="Sort order by creation timestamp ('asc' or 'desc')",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatHistoryResponse:
    """Retrieve paginated chat history for the currently authenticated user."""
    total = db.scalar(
        select(func.count(ChatMessage.id)).where(ChatMessage.user_id == current_user.id)
    ) or 0

    order_clauses = (
        (asc(ChatMessage.created_at), asc(ChatMessage.id))
        if order == "asc"
        else (desc(ChatMessage.created_at), desc(ChatMessage.id))
    )
    rows = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.user_id == current_user.id)
        .order_by(*order_clauses)
        .offset(offset)
        .limit(limit)
    ).all()

    return ChatHistoryResponse(
        items=[ChatMessageResponse.model_validate(item) for item in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.delete(
    "/history/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a single chat message",
    responses={
        401: {"model": ErrorResponse, "description": "Missing or invalid JWT token"},
        404: {"model": ErrorResponse, "description": "Chat message not found"},
    },
)
def delete_chat_message(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a specific chat message owned by the authenticated user."""
    record = db.scalar(
        select(ChatMessage).where(
            ChatMessage.id == message_id,
            ChatMessage.user_id == current_user.id,
        )
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat message not found.",
        )
    db.delete(record)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
