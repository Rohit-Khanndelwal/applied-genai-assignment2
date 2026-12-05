from enum import Enum


class Environment(str, Enum):
    prod = "prod"
    uat = "uat"
    dev = "dev"
    dr = "dr"


class Priority(str, Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class Impact(str, Enum):
    enterprise = "enterprise"
    multiple_users = "multiple_users"
    single_user = "single_user"


class Urgency(str, Enum):
    critical = "critical"
    high = "high"
    low = "low"


class Service(str, Enum):
    core_banking = "core_banking"
    internet_banking = "internet_banking"
    mobile_banking = "mobile_banking"
    upi_payments = "upi_payments"
    card_switch = "card_switch"
    atm_network = "atm_network"
    loan_origination = "loan_origination"
    data_warehouse = "data_warehouse"
    email_collab = "email_collab"
    identity_access = "identity_access"
    other = "other"


INCIDENT_ID_RE = r"^INC\d{7}$"
CHANGE_ID_RE = r"^CHG\d{7}$"


class TimelineEvent(dict):
    """Placeholder base; TimelineEvent is a pydantic model in extractor.py."""
