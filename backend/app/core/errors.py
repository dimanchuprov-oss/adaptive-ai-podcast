class DomainError(Exception):
    """Base error that can be mapped to a public API error."""

class AccessDeniedError(DomainError):
    pass

class GenerationCancelled(DomainError):
    pass
