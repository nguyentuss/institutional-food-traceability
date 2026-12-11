from kitchentrace.core.errors import (
    DomainError,
    HeldLotError,
    IllegalTransition,
    NotificationBlocked,
    ProvenanceError,
    TransitionBlocked,
    UploadRejected,
)


def test_each_rule_error_is_a_domain_error():
    for error in (HeldLotError, IllegalTransition, ProvenanceError, UploadRejected):
        assert issubclass(error, DomainError)


def test_blocked_errors_keep_the_unmet_requirements():
    blocked = TransitionBlocked(["cần nguyên nhân", "cần tài liệu lab"])
    assert blocked.unmet == ["cần nguyên nhân", "cần tài liệu lab"]
    assert str(blocked) == "cần nguyên nhân; cần tài liệu lab"
    assert isinstance(NotificationBlocked([]), DomainError)
