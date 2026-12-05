"""Application error types."""

class KintsugiError(Exception):
    """Base error with stable API code."""
    code = "kintsugi_error"

class NotFoundError(KintsugiError):
    """Requested resource was not found."""
    code = "not_found"

class ValidationError(KintsugiError):
    """Request or domain validation failed."""
    code = "validation_error"
