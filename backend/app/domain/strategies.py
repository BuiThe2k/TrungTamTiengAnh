"""Strategy + Factory tính điểm đa hình (OCP/LSP): mọi strategy trả điểm chuẩn hóa [0, 10]."""
from abc import ABC, abstractmethod
from app.domain.enums import CourseCategory
from app.domain.errors import DomainError


class IGradingStrategy(ABC):
    @abstractmethod
    def calculate_total(self, grade) -> float:
        """grade cần có attendance_score, quiz_score, midterm_score, final_score (thang 10)."""

    @abstractmethod
    def classify_rank(self, total: float, passing_score: float) -> str: ...


class _Weighted(IGradingStrategy):
    weights = (0.0, 0.0, 0.0, 0.0)  # chuyên cần, quiz, giữa kỳ, cuối kỳ
    cuts = (8.5, 7.5, 6.5, 5.5)      # Xuất sắc, Giỏi, Khá, Đạt
    names = ("Xuất sắc", "Giỏi", "Khá", "Đạt")

    def calculate_total(self, grade) -> float:
        parts = (grade.attendance_score, grade.quiz_score, grade.midterm_score, grade.final_score)
        total = sum(w * (p or 0.0) for w, p in zip(self.weights, parts))
        return round(min(10.0, max(0.0, total)), 2)

    def classify_rank(self, total: float, passing_score: float) -> str:
        if total < passing_score:
            return "Chưa đạt"
        for cut, name in zip(self.cuts[:-1], self.names[:-1]):
            if total >= cut:
                return name
        return self.names[-1]


class AcademicEnglishGrading(_Weighted):
    weights = (0.10, 0.20, 0.30, 0.40)

    @staticmethod
    def to_ielts_band(total: float) -> float:
        """Chỉ để hiển thị tham khảo trên UI/Email."""
        return min(9.0, round(total * 2) / 2)


class CommunicationGrading(_Weighted):
    weights = (0.20, 0.20, 0.20, 0.40)
    cuts = (8.5, 7.0, 6.0, 5.0)


class KidsEnglishGrading(_Weighted):
    weights = (0.20, 0.30, 0.0, 0.50)
    cuts = (8.5, 7.0, 6.0, 5.0)


class GradingStrategyFactory:
    _registry = {
        CourseCategory.ACADEMIC_ENGLISH: AcademicEnglishGrading,
        CourseCategory.COMMUNICATION: CommunicationGrading,
        CourseCategory.KIDS_ENGLISH: KidsEnglishGrading,
    }

    @classmethod
    def create(cls, category) -> IGradingStrategy:
        try:
            return cls._registry[CourseCategory(category)]()
        except (KeyError, ValueError):
            raise DomainError(f"Không có chiến lược tính điểm cho nhóm khóa học: {category}")
