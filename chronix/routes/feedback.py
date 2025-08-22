from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from chronix.logger import log
from chronix.models.db import db_manager
from chronix.models.user import User
from chronix.services.email.ops.email_ops import send_invite_email
from chronix.services.notification import create_notification_service
from chronix.utils.auth import get_current_user

router = APIRouter()


class FeedbackRequest(BaseModel):
    name: str
    email: str
    feedback_type: str
    subject: str
    message: str


class InviteUserRequest(BaseModel):
    email: str
    name: str


@router.post("/feedback")
async def submit_feedback(feedback: FeedbackRequest):
    notification_service = create_notification_service()
    await notification_service.emit(
        f"Feedback received: from {feedback.name} <{feedback.email}> ({feedback.feedback_type}) - {feedback.subject}: {feedback.message}"
    )
    log.info(
        f"Feedback submitted by {feedback.name} ({feedback.email}) data is ({feedback.feedback_type}) - {feedback.subject}: {feedback.message}"
    )
    return {"message": "Feedback submitted successfully"}


@router.post("/invite/user")
async def invite_user(invite: InviteUserRequest,
                      background_tasks: BackgroundTasks,
                      current_user=Depends(get_current_user)):
    if not invite.email or not invite.name:
        raise HTTPException(status_code=400,
                            detail="Email and name are required")
    notification_service = create_notification_service()
    async with db_manager.get_session() as session:
        result = await session.execute(
            select(User).where(User.email == invite.email))
        user = result.scalar_one_or_none()
        if user:
            await notification_service.emit(
                f"Invite failed: {invite.name} <{invite.email}> already exists. Invited by {current_user.email} {current_user.name}"
            )
            return {"message": "User invited successfully"}

    await notification_service.emit(
        f"User invited: {invite.name} <{invite.email}> by {current_user.email} {current_user.name}"
    )
    background_tasks.add_task(send_invite_email, invite.email, invite.name,
                              current_user.email, current_user.name)
    log.info(
        f"User invited: {invite.name} <{invite.email}> by {current_user.email} {current_user.name}"
    )

    return {"message": "User invited successfully"}
