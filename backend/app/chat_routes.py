
import re
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.models import User
from app.agent_service import authenticated_mcp_session, run_agent_turn

router = APIRouter()

conversation_histories = {}
pending_confirmations = {}


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None


def is_explicit_confirmation(message: str) -> bool:
    """Accept clear affirmative order-placement messages only."""
    normalised = message.strip().lower()
    normalised = re.sub(r"[.!]+$", "", normalised)

    accepted = {
        "yes",
        "yes place the order",
        "yes, place the order",
        "place the order",
        "confirm",
        "confirm order",
        "i confirm",
        "i confirm the order",
        "go ahead and place the order",
        "please place the order",
    }

    return normalised in accepted


@router.post("/api/chat")
async def chat(
    payload: ChatRequest,
    request: Request,
    user: User = Depends(get_current_user),
):
    authorization = request.headers.get("Authorization", "")
    scheme, separator, token = authorization.partition(" ")

    if not separator or scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=401,
            detail="A valid bearer token is required.",
        )

    conversation_id = payload.conversation_id or str(uuid4())
    history_key = (user.id, conversation_id)

    history = conversation_histories.get(history_key, [])
    confirmation_key = history_key

    saved_confirmation_id = pending_confirmations.get(
        confirmation_key
    )

    explicit_yes = is_explicit_confirmation(payload.message)

    allow_place_order = bool(
        explicit_yes and saved_confirmation_id
    )

    # Do not let an affirmative response without a pending preview
    # accidentally become an order-placement instruction.
    if explicit_yes and not saved_confirmation_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "There is no pending order preview to confirm. "
                "Please generate an order preview first."
            ),
        )

    try:
        async with authenticated_mcp_session(token.strip()) as session:
            if allow_place_order:
                # Explicit user confirmation: execute directly through MCP.
                tool_result = await session.call_tool(
                    "place_order",
                    arguments={
                        "confirmation_id": saved_confirmation_id
                    },
                )

                structured = getattr(
                    tool_result,
                    "structuredContent",
                    None,
                )

                if structured is not None:
                    order_result = structured
                else:
                    order_result = {
                        "content": [
                            item.text
                            for item in tool_result.content
                            if hasattr(item, "text")
                        ]
                    }

                # The confirmation is single-use. Clear it after the
                # authorised attempt, whether it succeeds or fails.
                pending_confirmations.pop(confirmation_key, None)

                return {
                    "conversation_id": conversation_id,
                    "reply": (
                        "Order placement result:\n"
                        + str(order_result)
                    ),
                }

            result = await run_agent_turn(
                session,
                payload.message,
                history=history,
            )

            conversation_histories[history_key] = result["history"]

            new_confirmation_id = result.get(
                "pending_confirmation_id"
            )

            if new_confirmation_id:
                pending_confirmations[confirmation_key] = (
                    new_confirmation_id
                )

            return {
                "conversation_id": conversation_id,
                "reply": result["reply"],
            }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Chat processing failed. Please try again.",
        )
