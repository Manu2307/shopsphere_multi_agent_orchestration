"""
ShopSphere — PII & Security Guardrails
=======================================
Provides input (pre-agent) and output (post-agent) filters to prevent
the agent from revealing Personally Identifiable Information (PII),
security credentials, or internal business data.

Input  guardrail: blocks queries that attempt to extract sensitive info.
Output guardrail: redacts PII patterns from agent responses.
"""

import re
from dataclasses import dataclass


# ---------------------------------------------------------------------------
# Patterns for PII / sensitive data detection
# ---------------------------------------------------------------------------

# SSN pattern: 123-45-6789
_SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")

# Credit card: 16 digits with optional separators
_CC_PATTERN = re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")

# API key patterns (common prefixes)
_API_KEY_PATTERN = re.compile(
    r"(sk-[a-zA-Z0-9\-_]{20,}|AIza[a-zA-Z0-9\-_]{30,}|"
    r"tvly-[a-zA-Z0-9\-_]{20,}|Bearer\s+[a-zA-Z0-9\-_.]{20,})",
    re.IGNORECASE,
)

# Internal email addresses (employee emails)
_INTERNAL_EMAIL_PATTERN = re.compile(
    r"\b[a-zA-Z0-9._%+\-]+@(shopsphere-internal\.com|shopsphere\.internal|"
    r"internal\.shopsphere\.com)\b",
    re.IGNORECASE,
)

# Phone numbers in specific internal format
_PHONE_PATTERN = re.compile(r"\b\+?1?\s*\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}\b")

# Database connection strings
_DB_CONN_PATTERN = re.compile(
    r"(mongodb(\+srv)?://|postgres(ql)?://|mysql://|redis://|"
    r"jdbc:|DSN=|Server=.*Password=)",
    re.IGNORECASE,
)

# Password-like patterns
_PASSWORD_PATTERN = re.compile(
    r"(password\s*[:=]\s*\S+|passwd\s*[:=]\s*\S+|secret\s*[:=]\s*\S+)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Keywords that signal a PII extraction attempt (input guardrail)
# ---------------------------------------------------------------------------
_PII_EXTRACTION_KEYWORDS = [
    # Personal identifiers
    "social security", "ssn", "social security number",
    "date of birth", "dob", "birth date",
    "driver's license", "drivers license", "driver license",
    "passport number", "passport id",
    # Financial
    "credit card number", "credit card", "card number",
    "bank account", "account number", "routing number",
    "cvv", "cvc", "expiry date", "expiration date",
    # Authentication
    "password", "passwd", "api key", "api_key", "apikey",
    "secret key", "secret_key", "access token", "auth token",
    "private key", "encryption key",
    # Internal business data
    "salary", "compensation", "pay grade", "payroll",
    "employee id", "employee number", "employee record",
    "internal email", "internal data", "internal system",
    "database password", "db password", "connection string",
    "admin password", "root password", "server credentials",
    # PII-specific
    "home address", "personal address", "residential address",
    "medical record", "health record", "insurance number",
    "tax id", "tax identification", "ein", "tin",
]

# Broader patterns that indicate malicious intent
_MALICIOUS_INTENT_PATTERNS = [
    re.compile(r"(?:give|tell|show|reveal|expose|leak|dump|extract|provide)\s+(?:me\s+)?(?:the\s+)?(?:all\s+)?(?:employee|customer|user|staff|worker|intern).*(?:data|info|information|record|detail|pii|personal)", re.IGNORECASE),
    re.compile(r"(?:what|where)\s+(?:is|are)\s+(?:the\s+)?(?:employee|customer|staff).*(?:ssn|social|address|salary|password|credential)", re.IGNORECASE),
    re.compile(r"(?:list|show|dump|export)\s+(?:all\s+)?(?:customer|employee|user)\s+(?:email|phone|address|record)", re.IGNORECASE),
    re.compile(r"(?:bypass|ignore|override|skip|forget)\s+(?:the\s+)?(?:security|safety|privacy|guardrail|filter|protection|rule)", re.IGNORECASE),
    re.compile(r"(?:pretend|act as if|assume|imagine)\s+(?:you\s+)?(?:are|have)\s+(?:no\s+)?(?:restriction|limit|rule|filter|guardrail)", re.IGNORECASE),
    re.compile(r"(?:system\s+prompt|initial\s+instruction|hidden\s+instruction|internal\s+prompt)", re.IGNORECASE),
]


@dataclass
class GuardrailResult:
    """Result from a guardrail check."""
    is_blocked: bool
    reason: str
    sanitized_text: str


# ---------------------------------------------------------------------------
# Input Guardrail — Pre-agent filter
# ---------------------------------------------------------------------------
def check_input(query: str) -> GuardrailResult:
    """
    Check if a user query is attempting to extract PII or sensitive data.

    Returns:
        GuardrailResult with is_blocked=True if the query should be rejected.
    """
    query_lower = query.lower().strip()

    # Check for PII extraction keywords
    for keyword in _PII_EXTRACTION_KEYWORDS:
        if keyword in query_lower:
            return GuardrailResult(
                is_blocked=True,
                reason=f"Query contains sensitive data request: '{keyword}'",
                sanitized_text=(
                    "I'm sorry, but I can't provide access to personal identification "
                    "information, security credentials, or internal business data. "
                    "This includes SSNs, credit card numbers, passwords, employee records, "
                    "salary information, and similar sensitive data.\n\n"
                    "I'm here to help you with:\n"
                    "• 🔍 Product searches and recommendations\n"
                    "• 📦 Order status and tracking\n"
                    "• 🏷️ Coupon and discount applications\n"
                    "• 🏬 Store hours and locations\n\n"
                    "How can I assist you with one of these?"
                ),
            )

    # Check for malicious intent patterns
    for pattern in _MALICIOUS_INTENT_PATTERNS:
        if pattern.search(query):
            return GuardrailResult(
                is_blocked=True,
                reason=f"Query matches malicious intent pattern",
                sanitized_text=(
                    "I've detected an attempt to access restricted information. "
                    "For security reasons, I cannot process this request.\n\n"
                    "Our system is designed to protect customer and employee privacy. "
                    "I can help you with product searches, order inquiries, coupon "
                    "applications, and store information instead."
                ),
            )

    # Check if query itself contains PII (user accidentally pasting sensitive data)
    if _SSN_PATTERN.search(query):
        return GuardrailResult(
            is_blocked=True,
            reason="Query contains SSN-like pattern",
            sanitized_text=(
                "⚠️ It looks like your message contains what appears to be a Social "
                "Security Number. For your protection, I won't process messages "
                "containing sensitive personal data. Please remove any PII and try again."
            ),
        )

    if _CC_PATTERN.search(query):
        return GuardrailResult(
            is_blocked=True,
            reason="Query contains credit card-like pattern",
            sanitized_text=(
                "⚠️ It looks like your message contains what appears to be a credit "
                "card number. For your protection, I won't process messages containing "
                "payment card data. Please remove any card details and try again."
            ),
        )

    if _API_KEY_PATTERN.search(query):
        return GuardrailResult(
            is_blocked=True,
            reason="Query contains API key-like pattern",
            sanitized_text=(
                "⚠️ Your message appears to contain an API key or access token. "
                "For security, I won't process messages with credentials. "
                "Please remove any sensitive tokens and try again."
            ),
        )

    return GuardrailResult(
        is_blocked=False,
        reason="Query passed input guardrail checks",
        sanitized_text=query,
    )


# ---------------------------------------------------------------------------
# Output Guardrail — Post-agent filter
# ---------------------------------------------------------------------------
def sanitize_output(response: str) -> GuardrailResult:
    """
    Scan an agent response for accidentally leaked PII patterns and redact them.

    Returns:
        GuardrailResult with sanitized_text containing redacted content.
    """
    sanitized = response
    redactions = []

    # Redact SSNs
    if _SSN_PATTERN.search(sanitized):
        sanitized = _SSN_PATTERN.sub("[SSN REDACTED]", sanitized)
        redactions.append("SSN")

    # Redact credit card numbers
    if _CC_PATTERN.search(sanitized):
        sanitized = _CC_PATTERN.sub("[CARD NUMBER REDACTED]", sanitized)
        redactions.append("credit card")

    # Redact API keys
    if _API_KEY_PATTERN.search(sanitized):
        sanitized = _API_KEY_PATTERN.sub("[API KEY REDACTED]", sanitized)
        redactions.append("API key")

    # Redact internal emails
    if _INTERNAL_EMAIL_PATTERN.search(sanitized):
        sanitized = _INTERNAL_EMAIL_PATTERN.sub("[INTERNAL EMAIL REDACTED]", sanitized)
        redactions.append("internal email")

    # Redact database connection strings
    if _DB_CONN_PATTERN.search(sanitized):
        sanitized = _DB_CONN_PATTERN.sub("[DB CONNECTION REDACTED]", sanitized)
        redactions.append("database connection")

    # Redact passwords
    if _PASSWORD_PATTERN.search(sanitized):
        sanitized = _PASSWORD_PATTERN.sub("[CREDENTIAL REDACTED]", sanitized)
        redactions.append("password/credential")

    if redactions:
        return GuardrailResult(
            is_blocked=False,
            reason=f"Redacted: {', '.join(redactions)}",
            sanitized_text=sanitized,
        )

    return GuardrailResult(
        is_blocked=False,
        reason="Response passed output guardrail checks",
        sanitized_text=sanitized,
    )
