class DomainError(Exception):
    """A business rule refused the request."""


class NotFoundError(DomainError):
    pass


class ForbiddenError(DomainError):
    pass


class InvalidRequestError(DomainError):
    pass


class ConflictError(DomainError):
    pass
