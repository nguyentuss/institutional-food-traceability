"""Load-bearing literals — verbatim across milestones. Do not rename without spec change."""

ROLES = [
    "KITCHEN_STAFF",
    "STOREKEEPER",
    "SITE_MANAGER",
    "FOOD_SERVICE_MANAGER",
    "INCIDENT_MANAGER",
    "AUTHORITY_READONLY",
    "ORG_ADMIN",
]
PROVENANCE = ["CONFIRMED", "PROBABLE", "UNCERTAIN", "MISSING", "CONFLICTING", "OUTDATED"]
INCIDENT_STATES = [
    "REPORTED",
    "UNDER_INVESTIGATION",
    "CONTAINED",
    "RESOLVED",
    "DOCUMENTED",
    "FALSE_ALARM",
]
HOLD_STATES = [
    "PENDING",
    "ASSIGNED",
    "IN_PROGRESS",
    "BLOCKED",
    "AWAITING_VERIFICATION",
    "CONFIRMED",
    "ESCALATED",
    "RESOLVED",
]
NOTIF_AUDIENCES = ["INTERNAL", "SITE", "SUPPLIER", "AUTHORITY", "GROUP_REPS"]
EVIDENCE_KINDS = ["DELIVERY", "PHOTO", "LAB", "AUTHORITY", "NOTE", "VERIFICATION"]
BANNED_PHRASES = ["contaminated", "safe to eat", "food poisoning confirmed", "guilty"]
