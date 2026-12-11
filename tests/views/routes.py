"""One row for each URL name. The policy tests and the tenant tests build their cases from it."""

from dataclasses import dataclass

from django.urls import reverse

from kitchentrace.core.policy import Permission as P

# Object fixture name -> name of the URL argument
URL_ARGUMENT = {
    "lot": "lot_id",
    "session": "session_id",
    "meal": "meal_id",
    "incident": "pk",
    "hold": "hid",
    "evidence": "pk",
    "line": "pk",
    "lot_pk": "pk",
    "sample": "pk",
    "delivery": "pk",
    "meal_pk": "pk",
    "session_pk": "pk",
    "account": "pk",
}


@dataclass(frozen=True)
class Route:
    name: str
    permission: P | None  # None means that a login is sufficient
    write_permission: P | None = None
    kwargs: tuple[str, ...] = ()  # names of the object fixtures, for example ("incident",)
    post_only: bool = False
    self_service: bool = False  # a page where each user changes own account, also a read-only role
    fragment: bool = False  # a GET that returns a piece of a page for htmx

    @property
    def needed_for_post(self) -> P | None:
        """The permission that a POST needs."""
        return self.write_permission or self.permission

    def url(self, objects) -> str:
        return reverse(self.name, kwargs={URL_ARGUMENT[k]: objects[k].pk for k in self.kwargs})


ROUTES: list[Route] = [
    Route("home", None),
    Route("receiving", P.RECEIVING_VIEW),
    Route("receiving_new", P.RECEIVING_CREATE),
    Route("receiving_row", P.RECEIVING_CREATE, fragment=True),
    Route("batches", P.BATCH_VIEW),
    Route("batch_new", P.BATCH_CREATE),
    Route("batch_lot_options", P.BATCH_CREATE, fragment=True),
    Route("sessions", P.SESSION_VIEW),
    Route("session_new", P.SESSION_CREATE),
    Route("samples", P.SAMPLE_VIEW),
    Route("sample_new", P.SAMPLE_CREATE),
    Route("exceptions", P.EXCEPTION_VIEW),
    Route("exception_lot_code", P.EXCEPTION_RESOLVE, kwargs=("lot_pk",)),
    Route("exception_sample_link", P.EXCEPTION_RESOLVE, kwargs=("sample",)),
    Route("exception_line_settle", P.EXCEPTION_RESOLVE, kwargs=("line",)),
    Route("exception_duplicate", P.EXCEPTION_RESOLVE, kwargs=("delivery",)),
    Route("exception_meal_batches", P.EXCEPTION_RESOLVE, kwargs=("meal_pk",)),
    Route("exception_session_counts", P.EXCEPTION_RESOLVE, kwargs=("session_pk",)),
    Route("trace_explorer", P.TRACE_VIEW),
    Route("trace_forward", P.TRACE_VIEW, kwargs=("lot",)),
    Route("trace_backward_session", P.TRACE_VIEW, kwargs=("session",)),
    Route("trace_backward_meal", P.TRACE_VIEW, kwargs=("meal",)),
    Route("incident_list", P.INCIDENT_VIEW),
    Route("incident_new", P.INCIDENT_CREATE),
    Route("incident_lot_options", P.INCIDENT_CREATE, fragment=True),
    Route("incident_detail", P.INCIDENT_VIEW, kwargs=("incident",)),
    Route("incident_transition", P.INCIDENT_TRANSITION, kwargs=("incident",)),
    Route("incident_trace", P.INCIDENT_VIEW, kwargs=("incident",)),
    Route("incident_holds", P.INCIDENT_VIEW, kwargs=("incident",)),
    Route("hold_new", P.HOLD_MANAGE, kwargs=("incident",)),
    Route("hold_bulk_new", P.HOLD_MANAGE, kwargs=("incident",)),
    Route("hold_confirm", P.HOLD_CONFIRM, kwargs=("incident", "hold"), post_only=True),
    Route("hold_release", P.HOLD_MANAGE, kwargs=("incident", "hold"), post_only=True),
    Route("incident_notify", P.NOTIFY_SEND, kwargs=("incident",)),
    Route("evidence_list", P.EVIDENCE_VIEW),
    Route("evidence_new", P.EVIDENCE_CREATE),
    Route("incident_report", P.REPORT_VIEW, kwargs=("incident",)),
    Route("audit_list", P.AUDIT_VIEW),
    Route("evidence_file", P.EVIDENCE_VIEW, kwargs=("evidence",)),
    Route("hold_file", P.INCIDENT_VIEW, kwargs=("incident", "hold")),
    Route("delivery_line_photo", P.RECEIVING_VIEW, kwargs=("line",)),
    Route("password_change", None, self_service=True),
    Route("otp_setup", None, self_service=True),
    Route("otp_verify", None, self_service=True),
    Route("user_list", P.USER_MANAGE),
    Route("user_new", P.USER_MANAGE),
    Route("user_edit", P.USER_MANAGE, kwargs=("account",)),
    Route("user_reset_password", P.USER_MANAGE, kwargs=("account",), post_only=True),
]
