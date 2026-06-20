"""The fixed list of email categories for the Mining Cadastre Office.

This is the single source of truth. The classifier prompt, the validation,
and the dashboard all rely on these exact values.
"""

from enum import Enum


class Category(str, Enum):
    VIP = "vip"                             # important people, e.g. ministers, CEOs
    LEGAL_OR_LAW_SUIT = "legal_or_law_suit"   # legal threats, court cases
    CONTRACT = "contract"                     # contract drafting, review, negotiation
    NEW_APPLICATION = "new_application"          # licence / lease / permit requests
    RENEWAL = "renewal"                          # title renewals
    TRANSFER_ASSIGNMENT = "transfer_assignment"  # change of ownership
    RELINQUISHMENT = "relinquishment"            # surrendering part/all of a title
    APPLICATION_STATUS = "application_status"     # "where is my application?"
    FEE_PAYMENT = "fee_payment"                   # service fees, payment proof
    COMPLIANCE_REPORT = "compliance_report"       # mandatory reports / submissions
    DISPUTE_COMPLAINT = "dispute_complaint"       # overlapping claims, boundaries
    GENERAL_ENQUIRY = "general_enquiry"           # info / how-to questions
    JOB_APPLICATION = "job_application"           # CVs / recruitment
    SPAM = "spam"                               # junk mail, phishing, scams
    OTHER = "other"                               # fallback / unrelated


# Set of valid string values, used to validate the LLM output.
VALID_CATEGORIES = {c.value for c in Category}

# Categories where searching the regulation/FAQ documents helps answer the email.
RAG_CATEGORIES = {
    Category.APPLICATION_STATUS.value,
    Category.FEE_PAYMENT.value,
    Category.GENERAL_ENQUIRY.value,
}

# High-stakes categories that should be clearly flagged for an officer.
# (In this build everything waits for human approval; this flag just
# lets the dashboard highlight the important ones.)
HIGH_PRIORITY_CATEGORIES = {
    Category.NEW_APPLICATION.value,
    Category.DISPUTE_COMPLAINT.value,
    Category.COMPLIANCE_REPORT.value,
    Category.TRANSFER_ASSIGNMENT.value,
    Category.RELINQUISHMENT.value,
}
