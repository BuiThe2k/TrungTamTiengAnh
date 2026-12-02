class DomainError(Exception):
    """Vi phạm luật nghiệp vụ -> HTTP 400."""


class NotFoundError(DomainError):
    """Không tìm thấy -> HTTP 404."""


class PermissionDenied(DomainError):
    """Không đủ quyền / sai chủ sở hữu -> HTTP 403."""


class ConflictError(DomainError):
    """Xung đột lịch -> HTTP 409."""

    def __init__(self, messages: list[str]):
        super().__init__("; ".join(messages))
        self.messages = messages


class RateLimitError(DomainError):
    """Vượt ngưỡng tần suất -> HTTP 429."""

    def __init__(self, message: str, retry_after: int = 60):
        super().__init__(message)
        self.retry_after = retry_after
