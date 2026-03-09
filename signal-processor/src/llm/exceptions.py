from __future__ import annotations


class LLMError(Exception):
    def __init__(self, message: str, provider: str, model: str) -> None:
        self.provider = provider
        self.model = model
        super().__init__(message)


class LLMAuthError(LLMError):
    pass


class LLMRateLimitError(LLMError):
    pass


class LLMTransientError(LLMError):
    pass


class LLMBadRequestError(LLMError):
    pass
