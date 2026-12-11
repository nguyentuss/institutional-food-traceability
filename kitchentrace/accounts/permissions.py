"""Central permission matrix. All views consult this module; no scattered role checks."""

from kitchentrace.core.enums import Role

# action -> roles allowed
MATRIX = {
    "receiving.create": [
        Role.KITCHEN_STAFF,
        Role.STOREKEEPER,
        Role.SITE_MANAGER,
        Role.FOOD_SERVICE_MANAGER,
        Role.ORG_ADMIN,
    ],
    "batch.create": [
        Role.KITCHEN_STAFF,
        Role.STOREKEEPER,
        Role.FOOD_SERVICE_MANAGER,
        Role.ORG_ADMIN,
    ],
    "session.create": [
        Role.KITCHEN_STAFF,
        Role.STOREKEEPER,
        Role.SITE_MANAGER,
        Role.FOOD_SERVICE_MANAGER,
        Role.ORG_ADMIN,
    ],
    "sample.create": [
        Role.KITCHEN_STAFF,
        Role.STOREKEEPER,
        Role.FOOD_SERVICE_MANAGER,
        Role.ORG_ADMIN,
    ],
    "trace.view": [
        Role.STOREKEEPER,
        Role.SITE_MANAGER,
        Role.FOOD_SERVICE_MANAGER,
        Role.INCIDENT_MANAGER,
        Role.AUTHORITY_READONLY,
        Role.ORG_ADMIN,
        Role.KITCHEN_STAFF,
    ],
    "exceptions.view": [
        Role.STOREKEEPER,
        Role.SITE_MANAGER,
        Role.FOOD_SERVICE_MANAGER,
        Role.INCIDENT_MANAGER,
        Role.ORG_ADMIN,
    ],
    "incident.create": [
        Role.SITE_MANAGER,
        Role.FOOD_SERVICE_MANAGER,
        Role.INCIDENT_MANAGER,
        Role.ORG_ADMIN,
        Role.KITCHEN_STAFF,
        Role.STOREKEEPER,
    ],
    "incident.transition": [Role.INCIDENT_MANAGER, Role.FOOD_SERVICE_MANAGER, Role.ORG_ADMIN],
    "hold.manage": [Role.INCIDENT_MANAGER, Role.FOOD_SERVICE_MANAGER, Role.ORG_ADMIN],
    "hold.confirm": [
        Role.STOREKEEPER,
        Role.SITE_MANAGER,
        Role.INCIDENT_MANAGER,
        Role.FOOD_SERVICE_MANAGER,
        Role.ORG_ADMIN,
        Role.KITCHEN_STAFF,
    ],
    "notify.send": [Role.INCIDENT_MANAGER, Role.FOOD_SERVICE_MANAGER, Role.ORG_ADMIN],
    "evidence.view": [
        Role.STOREKEEPER,
        Role.SITE_MANAGER,
        Role.FOOD_SERVICE_MANAGER,
        Role.INCIDENT_MANAGER,
        Role.AUTHORITY_READONLY,
        Role.ORG_ADMIN,
        Role.KITCHEN_STAFF,
    ],
    "evidence.create": [
        Role.KITCHEN_STAFF,
        Role.STOREKEEPER,
        Role.SITE_MANAGER,
        Role.FOOD_SERVICE_MANAGER,
        Role.INCIDENT_MANAGER,
        Role.ORG_ADMIN,
    ],
    "report.view": [
        Role.FOOD_SERVICE_MANAGER,
        Role.INCIDENT_MANAGER,
        Role.AUTHORITY_READONLY,
        Role.ORG_ADMIN,
        Role.SITE_MANAGER,
    ],
    "admin.manage": [Role.ORG_ADMIN],
}

MUTATING_ACTIONS = {
    "receiving.create",
    "batch.create",
    "session.create",
    "sample.create",
    "incident.create",
    "incident.transition",
    "hold.manage",
    "hold.confirm",
    "notify.send",
    "evidence.create",
}


def can(role, action):
    return role in MATRIX.get(action, [])


def is_readonly(role):
    return role == Role.AUTHORITY_READONLY
