"""Shared exam/homework exception types across platforms."""


class ExamError(RuntimeError):
    pass


class ExamServiceError(ExamError):
    """Authentication, rate limits or unavailable transport affect the queue."""


class TaskUnavailableError(ExamError):
    """The catalog window/type forbids opening this task; other tasks may run."""

    def __init__(self, message, failure_class="eligibility"):
        super().__init__(message)
        self.failure_class = failure_class or "eligibility"
