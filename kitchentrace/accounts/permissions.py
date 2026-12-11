"""Central permission matrix. All views consult this module; no scattered role checks."""

# action -> roles allowed
MATRIX = {
    "receiving.create": [
        "KITCHEN_STAFF",
        "STOREKEEPER",
        "SITE_MANAGER",
        "FOOD_SERVICE_MANAGER",
        "ORG_ADMIN",
    ],
    "batch.create": ["KITCHEN_STAFF", "STOREKEEPER", "FOOD_SERVICE_MANAGER", "ORG_ADMIN"],
    "session.create": [
        "KITCHEN_STAFF",
        "STOREKEEPER",
        "SITE_MANAGER",
        "FOOD_SERVICE_MANAGER",
        "ORG_ADMIN",
    ],
    "sample.create": ["KITCHEN_STAFF", "STOREKEEPER", "FOOD_SERVICE_MANAGER", "ORG_ADMIN"],
    "trace.view": [
        "STOREKEEPER",
        "SITE_MANAGER",
        "FOOD_SERVICE_MANAGER",
        "INCIDENT_MANAGER",
        "AUTHORITY_READONLY",
        "ORG_ADMIN",
        "KITCHEN_STAFF",
    ],
    "exceptions.view": [
        "STOREKEEPER",
        "SITE_MANAGER",
        "FOOD_SERVICE_MANAGER",
        "INCIDENT_MANAGER",
        "ORG_ADMIN",
    ],
    "incident.create": [
        "SITE_MANAGER",
        "FOOD_SERVICE_MANAGER",
        "INCIDENT_MANAGER",
        "ORG_ADMIN",
        "KITCHEN_STAFF",
        "STOREKEEPER",
    ],
    "incident.transition": ["INCIDENT_MANAGER", "FOOD_SERVICE_MANAGER", "ORG_ADMIN"],
    "hold.manage": ["INCIDENT_MANAGER", "FOOD_SERVICE_MANAGER", "ORG_ADMIN"],
    "hold.confirm": [
        "STOREKEEPER",
        "SITE_MANAGER",
        "INCIDENT_MANAGER",
        "FOOD_SERVICE_MANAGER",
        "ORG_ADMIN",
        "KITCHEN_STAFF",
    ],
    "notify.send": ["INCIDENT_MANAGER", "FOOD_SERVICE_MANAGER", "ORG_ADMIN"],
    "evidence.view": [
        "STOREKEEPER",
        "SITE_MANAGER",
        "FOOD_SERVICE_MANAGER",
        "INCIDENT_MANAGER",
        "AUTHORITY_READONLY",
        "ORG_ADMIN",
        "KITCHEN_STAFF",
    ],
    "evidence.create": [
        "KITCHEN_STAFF",
        "STOREKEEPER",
        "SITE_MANAGER",
        "FOOD_SERVICE_MANAGER",
        "INCIDENT_MANAGER",
        "ORG_ADMIN",
    ],
    "report.view": [
        "FOOD_SERVICE_MANAGER",
        "INCIDENT_MANAGER",
        "AUTHORITY_READONLY",
        "ORG_ADMIN",
        "SITE_MANAGER",
    ],
    "admin.manage": ["ORG_ADMIN"],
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
    return role == "AUTHORITY_READONLY"
