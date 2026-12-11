"""Errors that a rule of the domain raises. A view catches `DomainError` only."""

from typing import Any


class DomainError(Exception):
    """A rule of the domain refused the action. The message is safe to show to a user."""


class HeldLotError(DomainError): ...


class IllegalTransition(DomainError): ...


class TransitionBlocked(DomainError):
    def __init__(self, unmet: list[Any]):
        self.unmet = unmet
        super().__init__("; ".join(str(requirement) for requirement in unmet))


class ProvenanceError(DomainError): ...


class NotificationBlocked(DomainError):
    def __init__(self, unmet: list[Any]):
        self.unmet = unmet
        super().__init__("; ".join(str(requirement) for requirement in unmet))


class UploadRejected(DomainError): ...
