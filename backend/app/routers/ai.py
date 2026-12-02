from fastapi import APIRouter, Depends, Response
from app.core.deps import current_student, get_ai_service, require_roles
from app.domain.enums import AIFeature, Role
from app.models.entities import Student, User
from app.repositories.sql import paginate_items
from app.schemas import (
    AIInteractionLogOut, ClassRiskSummaryOut, RoadmapAdviceIn, RoadmapAdviceOut,
    SuggestCommentIn, SuggestCommentOut,
)
from app.services.ai import AICopilotService

STAFF = (Role.ADMIN, Role.STAFF)
ai_router = APIRouter(prefix="/ai", tags=["AI Copilot"])


@ai_router.post(
    "/students/{sid}/roadmap-advice",
    dependencies=[Depends(require_roles(*STAFF))],
    response_model=RoadmapAdviceOut,
)
async def roadmap_advice(
    sid: int,
    b: RoadmapAdviceIn = RoadmapAdviceIn(),
    user: User = Depends(require_roles(*STAFF)),
    ai: AICopilotService = Depends(get_ai_service),
):
    return await ai.suggest_roadmap(sid, user, focus_note=b.focus_note)


@ai_router.get("/me/roadmap-advice", response_model=RoadmapAdviceOut)
async def my_roadmap_advice(
    s: Student = Depends(current_student),
    user: User = Depends(require_roles(Role.STUDENT)),
    ai: AICopilotService = Depends(get_ai_service),
):
    return await ai.suggest_roadmap(s.id, user)


@ai_router.post(
    "/grades/{eid}/suggest-comment",
    response_model=SuggestCommentOut,
)
async def suggest_grade_comment(
    eid: int,
    b: SuggestCommentIn = SuggestCommentIn(),
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    ai: AICopilotService = Depends(get_ai_service),
):
    return await ai.suggest_grade_comment(eid, user, tone=b.tone)


@ai_router.get(
    "/classes/{cid}/risk-summary",
    response_model=ClassRiskSummaryOut,
)
async def class_risk_summary(
    cid: int,
    user: User = Depends(require_roles(*STAFF, Role.TEACHER)),
    ai: AICopilotService = Depends(get_ai_service),
):
    return await ai.class_risk_summary(cid, user)


@ai_router.get(
    "/logs",
    dependencies=[Depends(require_roles(*STAFF))],
    response_model=list[AIInteractionLogOut],
)
def list_ai_logs(
    response: Response,
    feature: AIFeature | None = None,
    q: str | None = None,
    page: int | None = None,
    page_size: int = 20,
    ai: AICopilotService = Depends(get_ai_service),
):
    rows = ai.list_logs(feature=feature.value if feature else None, q=q)
    paged, total = paginate_items(rows, page, page_size)
    response.headers["X-Total-Count"] = str(total)
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "student_id": l.student_id,
            "feature": l.feature.value,
            "provider": l.provider,
            "model": l.model,
            "prompt_summary": l.prompt_summary,
            "response_text": l.response_text,
            "status": l.status.value,
            "latency_ms": l.latency_ms,
            "token_usage": l.token_usage,
            "error_message": l.error_message,
            "created_at": l.created_at,
        }
        for l in paged
    ]
