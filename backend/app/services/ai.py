"""Tầng tích hợp AI chuẩn DIP (Protocol + Async + Fallback an toàn + Audit Log)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import date
import json
import time
from typing import Protocol
import httpx
from app.core.config import settings
from app.core.security import ai_limiter
from app.domain.enums import AIFeature, AIStatus, EnrollStatus, PathStatus
from app.domain.errors import NotFoundError, RateLimitError
from app.models.entities import AIInteractionLog, User
from app.repositories.interfaces import (
    IAIInteractionLogRepository, IAttendanceRepository, IClassRepository,
    ICourseRepository, IEnrollmentRepository, IStudentRepository, IUnitOfWork,
)
from app.services.catalog_services import AcademicCatalogService, StudentPortalService


@dataclass
class AIRequest:
    feature: AIFeature
    system_prompt: str
    prompt: str
    context: dict = field(default_factory=dict)
    max_tokens: int = 500
    temperature: float = 0.4


@dataclass
class AIResponse:
    content: str
    provider: str
    model: str
    status: AIStatus = AIStatus.SUCCESS
    token_usage: int | None = None
    latency_ms: int = 0


class IAIProvider(Protocol):
    """Giao diện trừu tượng cho mọi nhà cung cấp AI (OpenAI / Gemini / Local LLM / Fallback)."""

    async def complete(self, req: AIRequest) -> AIResponse: ...
    async def stream(self, req: AIRequest) -> AsyncIterator[str]: ...


class RuleBasedFallbackAIProvider:
    """Bộ sinh phản hồi nội bộ theo luật miền Tiếng Anh khi chưa cấu hình API Key hoặc LLM lỗi."""

    provider_name = "rule-fallback"
    model_name = "httt24-domain-heuristics-v1"

    def _build_text(self, req: AIRequest) -> str:
        ctx = req.context
        if req.feature == AIFeature.ROADMAP_ADVICE:
            name = ctx.get("student_name", "Học viên")
            track = ctx.get("roadmap_track", "")
            score = ctx.get("placement_score")
            goal = ctx.get("target_goal") or "nâng cao năng lực"
            courses = ctx.get("track_courses", [])
            steps = ctx.get("current_steps", [])
            completed = {s["course_id"] for s in steps if s.get("status") == PathStatus.COMPLETED.value}
            next_course = next((c for c in courses if c["id"] not in completed), courses[0] if courses else None)
            if score is not None and score >= 5.5 and len(courses) >= 3 and courses[0]["id"] not in completed:
                suggested = next((c for c in courses if c["level_order"] >= 2 and c["id"] not in completed), next_course)
                score_note = f"Với điểm đầu vào {score}/10, học viên có thể cân nhắc bắt đầu từ chặng nền nâng cao"
            else:
                suggested = next_course
                score_note = (
                    f"Với điểm đầu vào {score}/10"
                    if score is not None
                    else "Chưa có điểm đầu vào, nên đánh giá nhanh kỹ năng trước khi xếp lớp"
                )
            rec_name = f"{suggested['course_code']} – {suggested['name']}" if suggested else "chưa có khóa phù hợp"
            return (
                f"Đề xuất lộ trình cho {name} (nhánh {track}, mục tiêu: {goal}): "
                f"{score_note}, khuyến nghị ưu tiên chặng '{rec_name}'. "
                f"Hiện đã hoàn thành {len(completed)}/{len(steps) or len(courses)} chặng trong lộ trình."
            )

        if req.feature == AIFeature.GRADE_COMMENT:
            student = ctx.get("student_name", "Học viên")
            course = ctx.get("course_name", "khóa học")
            total = ctx.get("total_score", 0)
            att = ctx.get("attendance_score", 0)
            quiz = ctx.get("quiz_score", 0)
            final = ctx.get("final_score", 0)
            skills = ctx.get("skill_scores") or {}
            strengths = []
            focus = []
            if att >= 8:
                strengths.append("chuyên cần tốt")
            elif att < 7:
                focus.append("duy trì đi học đều hơn")
            if quiz >= 7.5:
                strengths.append("nắm bài nhanh qua các bài kiểm tra ngắn")
            elif quiz < 6:
                focus.append("ôn lại từ vựng và ngữ pháp trọng tâm")
            if final >= 7.5:
                strengths.append("kết quả cuối kỳ vững")
            elif final > 0 and final < 6:
                focus.append("luyện đề và kỹ năng làm bài tổng hợp trước kỳ thi")
            if isinstance(skills, dict) and skills:
                weak_skill = min(skills.items(), key=lambda kv: kv[1])[0]
                focus.append(f"tăng cường luyện thêm kỹ năng {weak_skill}")
            s_part = ", ".join(strengths) if strengths else "có tinh thần tham gia lớp"
            f_part = "; ".join(focus) if focus else "tiếp tục giữ vững phong độ ở chặng tiếp theo"
            return f"{student} ({course}, tổng kết {total}): {s_part}. Cần {f_part}."

        if req.feature == AIFeature.RISK_SUMMARY:
            cls_code = ctx.get("class_code", "")
            at_risk = [r for r in ctx.get("students", []) if r.get("risk_level") != "LOW"]
            if not at_risk:
                return f"Lớp {cls_code} hiện ổn định, chưa ghi nhận học viên có dấu hiệu rủi ro nghỉ học hay trượt môn."
            names = ", ".join(f"{r['student']} ({r['risk_level']})" for r in at_risk[:5])
            return f"Lớp {cls_code} có {len(at_risk)} học viên cần giáo vụ/giảng viên theo sát sớm: {names}."

        return "Hệ thống đã tổng hợp dữ liệu học vụ hiện tại theo phân quyền tài khoản của bạn."

    async def complete(self, req: AIRequest) -> AIResponse:
        t0 = time.perf_counter()
        content = self._build_text(req)
        ms = int((time.perf_counter() - t0) * 1000)
        return AIResponse(
            content=content,
            provider=self.provider_name,
            model=self.model_name,
            status=AIStatus.FALLBACK,
            token_usage=None,
            latency_ms=ms,
        )

    async def stream(self, req: AIRequest) -> AsyncIterator[str]:
        text = self._build_text(req)
        for token in text.split(" "):
            yield token + " "


class OpenAICompatibleAIProvider:
    """Client bất đồng bộ gọi API chuẩn OpenAI Chat Completions (OpenAI / Groq / Gemini-compat / Ollama)."""

    provider_name = "openai-compatible"

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 25.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def _payload(self, req: AIRequest, stream: bool = False) -> dict:
        ctx_str = json.dumps(req.context, ensure_ascii=False, default=str)
        return {
            "model": self.model,
            "temperature": req.temperature,
            "max_tokens": req.max_tokens,
            "stream": stream,
            "messages": [
                {"role": "system", "content": req.system_prompt},
                {"role": "user", "content": f"{req.prompt}\n\nNgữ cảnh dữ liệu JSON:\n{ctx_str}"},
            ],
        }

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    async def complete(self, req: AIRequest) -> AIResponse:
        t0 = time.perf_counter()
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            res = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=self._payload(req, stream=False),
            )
            res.raise_for_status()
            data = res.json()
        ms = int((time.perf_counter() - t0) * 1000)
        content = data["choices"][0]["message"]["content"].strip()
        usage = (data.get("usage") or {}).get("total_tokens")
        return AIResponse(
            content=content,
            provider=self.provider_name,
            model=self.model,
            status=AIStatus.SUCCESS,
            token_usage=usage,
            latency_ms=ms,
        )

    async def stream(self, req: AIRequest) -> AsyncIterator[str]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=self._payload(req, stream=True),
            ) as res:
                res.raise_for_status()
                async for line in res.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    chunk = line[6:].strip()
                    if chunk == "[DONE]":
                        break
                    delta = json.loads(chunk)["choices"][0].get("delta", {}).get("content")
                    if delta:
                        yield delta


def default_ai_provider() -> IAIProvider:
    if settings.AI_PROVIDER.lower() == "openai" and settings.AI_API_KEY:
        return OpenAICompatibleAIProvider(
            base_url=settings.AI_BASE_URL,
            api_key=settings.AI_API_KEY,
            model=settings.AI_MODEL,
            timeout=settings.AI_TIMEOUT_SECONDS,
        )
    return RuleBasedFallbackAIProvider()


class AICopilotService:
    """Điều phối AI theo ngữ cảnh dữ liệu học vụ: rate-limit theo user, fallback an toàn & audit log."""

    def __init__(
        self,
        uow: IUnitOfWork,
        provider: IAIProvider,
        ai_logs: IAIInteractionLogRepository,
        students: IStudentRepository,
        courses: ICourseRepository,
        enrollments: IEnrollmentRepository,
        attendances: IAttendanceRepository,
        classes: IClassRepository,
        portal: StudentPortalService,
        catalog: AcademicCatalogService,
    ):
        self.uow = uow
        self.provider = provider
        self.ai_logs = ai_logs
        self.students = students
        self.courses = courses
        self.enrollments = enrollments
        self.attendances = attendances
        self.classes = classes
        self.portal = portal
        self.catalog = catalog
        self._fallback = RuleBasedFallbackAIProvider()

    def _enforce_rate_limit(self, user_id: int) -> None:
        key = f"ai:user:{user_id}"
        retry_after = ai_limiter.consume(key)
        if retry_after > 0:
            raise RateLimitError(
                f"Đã vượt giới hạn gọi AI ({settings.AI_RATE_LIMIT_MAX} lượt/giờ). Thử lại sau {retry_after} giây.",
                retry_after=retry_after,
            )

    async def _run_and_log(self, user: User, student_id: int | None, req: AIRequest) -> AIResponse:
        self._enforce_rate_limit(user.id)
        err_msg: str | None = None
        try:
            resp = await self.provider.complete(req)
        except Exception as exc:
            err_msg = str(exc)[:500]
            resp = await self._fallback.complete(req)
            resp.status = AIStatus.FALLBACK

        self.ai_logs.create(
            AIInteractionLog(
                user_id=user.id,
                student_id=student_id,
                feature=req.feature,
                provider=resp.provider,
                model=resp.model,
                prompt_summary=req.prompt[:1000],
                response_text=resp.content,
                status=resp.status,
                latency_ms=resp.latency_ms,
                token_usage=resp.token_usage,
                error_message=err_msg,
            )
        )
        self.uow.commit()
        return resp

    async def suggest_roadmap(self, student_id: int, user: User, focus_note: str | None = None) -> dict:
        s = self.students.get_by_id(student_id)
        if not s:
            raise NotFoundError(f"Không tìm thấy học viên #{student_id}.")
        track_courses = [
            {
                "id": c.id,
                "course_code": c.course_code,
                "name": c.name,
                "level_order": c.level_order,
                "duration_sessions": c.duration_sessions,
                "target_cefr_or_band": c.target_cefr_or_band,
                "description": c.description,
            }
            for c in self.courses.by_track(s.roadmap_track)
        ]
        steps = self.portal.roadmap(s.id)
        context = {
            "student_code": s.student_code,
            "student_name": s.user.full_name,
            "roadmap_track": s.roadmap_track,
            "placement_score": s.placement_score,
            "target_goal": s.target_goal,
            "focus_note": focus_note,
            "current_steps": steps,
            "track_courses": track_courses,
        }
        req = AIRequest(
            feature=AIFeature.ROADMAP_ADVICE,
            system_prompt="Bạn là cố vấn học thuật trung tâm Anh ngữ HTTT24. Tư vấn ngắn gọn, sát trình độ và mục tiêu học viên.",
            prompt=f"Đề xuất lộ trình học tối ưu cho học viên {s.student_code} ({s.roadmap_track})."
            + (f" Lưu ý thêm: {focus_note}" if focus_note else ""),
            context=context,
        )
        resp = await self._run_and_log(user, s.id, req)
        return {
            "student_id": s.id,
            "roadmap_track": s.roadmap_track,
            "advice": resp.content,
            "provider": resp.provider,
            "model": resp.model,
            "status": resp.status.value,
            "latency_ms": resp.latency_ms,
        }

    async def suggest_grade_comment(self, enrollment_id: int, user: User, tone: str = "constructive") -> dict:
        e = self.catalog.get_enrollment_checked(enrollment_id, user)
        g = e.grade
        c = e.klass.course
        context = {
            "student_name": e.student.user.full_name,
            "class_code": e.klass.class_code,
            "course_name": c.name,
            "course_category": c.category.value,
            "attended_sessions": e.attended_sessions,
            "total_sessions": e.total_sessions,
            "attendance_score": g.attendance_score,
            "quiz_score": g.quiz_score,
            "midterm_score": g.midterm_score,
            "final_score": g.final_score,
            "total_score": g.total_score,
            "grade_rank": g.grade_rank,
            "skill_scores": g.skill_scores,
            "tone": tone,
        }
        req = AIRequest(
            feature=AIFeature.GRADE_COMMENT,
            system_prompt="Bạn là giảng viên trung tâm Anh ngữ. Viết nhận xét bảng điểm 2-3 câu bằng tiếng Việt khích lệ và chỉ rõ hướng cải thiện.",
            prompt=f"Gợi ý nhận xét bảng điểm cho {e.student.user.full_name} lớp {e.klass.class_code} (giọng văn: {tone}).",
            context=context,
            max_tokens=220,
        )
        resp = await self._run_and_log(user, e.student_id, req)
        return {
            "enrollment_id": e.id,
            "suggested_comment": resp.content,
            "provider": resp.provider,
            "model": resp.model,
            "status": resp.status.value,
        }

    async def class_risk_summary(self, class_id: int, user: User) -> dict:
        cls = self.classes.get_by_id(class_id)
        if not cls:
            raise NotFoundError(f"Không tìm thấy lớp #{class_id}.")
        self.catalog.assert_can_manage_class(user, cls)
        enrollments = [e for e in self.enrollments.active_gradebook(class_id) if e.status != EnrollStatus.DROPPED]
        stats_map = self.attendances.stats_by_enrollments([e.id for e in enrollments])
        today = date.today()
        items = []
        for e in enrollments:
            att = stats_map.get(e.id, {})
            absences = att.get("ABSENT", 0)
            overdue = bool(e.tuition and e.tuition.is_overdue(today))
            g = e.grade
            low_score = g.total_score > 0 and g.total_score < cls.course.passing_score
            reasons = []
            risk_pts = 0
            if absences >= 2:
                reasons.append(f"Vắng {absences} buổi")
                risk_pts += 2
            if low_score or (g.midterm_score > 0 and g.midterm_score < 5.5):
                reasons.append(f"Điểm thấp (GK={g.midterm_score}, Tổng={g.total_score})")
                risk_pts += 2
            if overdue:
                reasons.append("Học phí quá hạn")
                risk_pts += 1
            level = "HIGH" if risk_pts >= 3 else "MEDIUM" if risk_pts >= 1 else "LOW"
            items.append(
                {
                    "enrollment_id": e.id,
                    "student_code": e.student.student_code,
                    "student": e.student.user.full_name,
                    "absences": absences,
                    "total_score": g.total_score,
                    "is_overdue": overdue,
                    "risk_level": level,
                    "reasons": reasons,
                }
            )
        req = AIRequest(
            feature=AIFeature.RISK_SUMMARY,
            system_prompt="Bạn là trợ lý điều phối đào tạo. Tóm tắt ngắn các học viên cần hỗ trợ trong lớp.",
            prompt=f"Phân tích rủi ro học tập lớp {cls.class_code} ({len(items)} học viên).",
            context={"class_code": cls.class_code, "students": items},
            max_tokens=300,
        )
        resp = await self._run_and_log(user, None, req)
        return {
            "class_id": cls.id,
            "class_code": cls.class_code,
            "summary": resp.content,
            "students": items,
            "provider": resp.provider,
            "status": resp.status.value,
        }

    def list_logs(self, feature: str | None = None, q: str | None = None) -> list[AIInteractionLog]:
        return self.ai_logs.list_filtered(feature=feature, q=q, limit=500)
