from uuid import UUID


class AuthError(Exception):
    def __init__(self, principal_id: UUID) -> None:
        super().__init__(str(principal_id))
        self.principal_id = principal_id


class UnknownPrincipal(AuthError):
    """No principal with this id."""


class InactivePrincipal(AuthError):
    """The principal exists but is deactivated."""
