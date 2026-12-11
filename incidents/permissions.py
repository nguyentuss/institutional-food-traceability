from accounts.permissions import can


def can_view_trace(role):
    return can(role, "trace.view")


def can_transition(role):
    return can(role, "incident.transition")


def can_hold(role):
    return can(role, "hold.manage")


def can_notify(role):
    return can(role, "notify.send")
