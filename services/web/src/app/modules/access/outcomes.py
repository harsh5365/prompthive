"""Translate only recognized errors. Never pass through exception or provider text."""

from dataclasses import replace

from app.modules.access.audit_entry import AuditEntry

CODES = {
    "Insufficient platform credits.": "insufficient_credits",
    "Platform spending cap reached.": "spending_cap",
    "Platform execution is disabled.": "platform_disabled",
    "Platform pricing unavailable.": "platform_disabled",
    "Platform funding unavailable for this model.": "platform_disabled",
    "Model unavailable. Choose another model.": "model_unavailable",
    "Model disabled.": "model_unavailable",
    "Local model unavailable": "local_model",
    "Personal key unavailable.": "personal_key",
    "Save a personal key first": "personal_key",
    "Save a personal key in Run settings first.": "personal_key",
    "Cannot read saved key. Replace it.": "personal_key",
    "Invalid provider key format": "personal_key",
    "Provider rejected the saved key": "personal_key",
    "Provider rejected the credentials.": "credentials",
    "Provider rate limit reached.": "provider_limit",
    "Cannot connect to provider.": "provider_connection",
    "Provider validation unavailable. Try again later.": "provider_connection",
    "Worker interrupted. Submission may have reached the provider.": "interrupted",
    "Stream interrupted. Submission was not retried.": "interrupted",
    "Verify your account email before sending to yourself.": "verify_email",
    "Enter one valid email address.": "invalid_email",
    "Limit of 10 emails per run reached.": "email_limit",
    "Invalid variables": "variables",
    "Check template variables and message length": "variables",
    "Prompt unavailable": "prompt_unavailable",
    "Prompt unavailable.": "prompt_unavailable",
    "Prompt not found": "prompt_unavailable",
    "Administrator role required": "admin_required",
    "Grant ID already used": "duplicate_grant",
    "Search temporarily unavailable": "search_offline",
    "Queue monitor unavailable": "queue_monitor",
    "Queue command unconfirmed": "queue_unknown",
    "Failure no longer eligible for retry": "retry_unavailable",
    "Identity provider unavailable": "identity_offline",
    "Account directory unavailable": "identity_offline",
    "User directory unavailable": "identity_offline",
    "Rate limiter unavailable": "limiter_offline",
}

DEFAULTS = {
    401: "sign_in", 403: "permission", 404: "unavailable", 409: "conflict",
    422: "invalid_input", 429: "rate_limit", 503: "service_unavailable",
}

# Reason, who can help, next step, whether a retry is appropriate after that step.
GUIDANCE: dict[str, tuple[str, str, str, bool]] = {
    "insufficient_credits": ("The account lacks enough credits for this run.", "Administrator",
        "Check the balance and estimated cost. Review whether to grant more credits.", True),
    "spending_cap": ("The platform spending limit was reached.", "Administrator",
        "Review the credit policy and current spending before another run.", True),
    "platform_disabled": ("Platform funding is unavailable for this request.", "Administrator",
        "Check pricing, model availability and platform funding settings.", True),
    "model_unavailable": ("The selected model is unavailable.", "Administrator",
        "Check enabled models or ask the user to choose another model.", True),
    "local_model": ("The local model could not complete the request.", "Technical support",
        "Check the local model service and model installation.", True),
    "personal_key": ("The saved personal key is missing or unusable.", "User",
        "Save and validate a personal key in Run settings. Keep the key private.", True),
    "credentials": ("The provider rejected the credentials.", "Account owner",
        "Check which account funded the run and validate its provider key.", True),
    "provider_limit": ("The model provider limited requests.", "User",
        "Wait for the provider limit to reset and check the run history.", True),
    "provider_connection": ("The model provider could not be reached.", "Technical support",
        "Check provider availability and confirm the request did not complete.", True),
    "interrupted": ("The run was interrupted. The provider may have received it.", "Technical support",
        "Check provider usage and charges before considering another run.", False),
    "verify_email": ("The account needs a verified email address.", "User",
        "Verify the account email before requesting delivery.", True),
    "invalid_email": ("The recipient address was invalid.", "User",
        "Enter one valid email address.", True),
    "email_limit": ("This run reached its limit of ten emails.", "User",
        "Check existing deliveries for this run.", False),
    "variables": ("The prompt inputs could not be used.", "User",
        "Check the template variables and message length.", True),
    "prompt_unavailable": ("The prompt is missing or inaccessible.", "User",
        "Check the prompt link and ask the owner about access.", True),
    "admin_required": ("This action requires administrator access.", "Administrator",
        "Review the user’s role and whether they need this permission.", True),
    "duplicate_grant": ("This credit grant ID was already used.", "Administrator",
        "Check the account ledger to avoid granting credits twice.", False),
    "search_offline": ("Prompt search is temporarily unavailable.", "Technical support",
        "Check the search service before repeating the search.", True),
    "queue_monitor": ("The background job monitor is unavailable.", "Technical support",
        "Check the queue service and worker connections.", True),
    "queue_unknown": ("The queue command could not be confirmed.", "Administrator",
        "Check the queue state before sending another command.", False),
    "retry_unavailable": ("This job is no longer eligible for retry.", "Administrator",
        "Refresh the queue and check the job’s current state.", False),
    "identity_offline": ("The account service is unavailable.", "Technical support",
        "Check the sign-in service and account directory.", True),
    "limiter_offline": ("Request limits could not be checked.", "Technical support",
        "Check the rate limiting service.", True),
    "sign_in": ("The request did not include valid sign-in credentials.", "User",
        "Sign in again before repeating the action.", True),
    "permission": ("This account lacks the required access.", "Administrator",
        "Check whether the account has the appropriate role.", True),
    "unavailable": ("The requested item is missing or inaccessible.", "User",
        "Check the link and access permissions.", True),
    "conflict": ("This action conflicts with the current state.", "Administrator",
        "Review related requests before making another change.", False),
    "invalid_input": ("The app could not accept the submitted details.", "User",
        "Check required fields, allowed values and formatting.", True),
    "rate_limit": ("Too many requests arrived in a short period.", "User",
        "Wait for the request limit to reset.", True),
    "service_unavailable": ("A required service was unavailable.", "Technical support",
        "Check service health and confirm the action did not already complete.", False),
    "database_error": ("The database could not complete the operation.", "Technical support",
        "Check database health and confirm whether the change was saved before retrying.", False),
    "server_error": ("An unexpected server error prevented a normal response.", "Technical support",
        "Use the correlation ID to investigate. Check for completed changes before retrying.", False),
    "request_failed": ("The app could not complete this request.", "Technical support",
        "Review related requests and share the correlation ID with support.", False),
    "run_failed": ("The background run failed after submission.", "Technical support",
        "Check worker health, provider usage and charges before resubmitting.", False),
    "email_failed": ("The email delivery failed.", "User",
        "Check the recipient and delivery history. Use Retry there if available.", True),
    "email_exhausted": ("Email delivery failed and reached its attempt limit.", "Technical support",
        "Check the mail service and delivery history.", False),
    "email_unknown": ("The mail service did not confirm delivery.", "Technical support",
        "Check delivery records to avoid sending a duplicate.", False),
}


def failure_code(status: int, detail: object = None) -> str | None:
    if status < 400:
        return None
    if isinstance(detail, str) and detail in CODES:
        return CODES[detail]
    return DEFAULTS.get(status, "server_error" if status >= 500 else "request_failed")


def explain(entry: AuditEntry) -> AuditEntry:
    code = entry.error_code or failure_code(entry.status)
    if not code:
        return entry
    reason, owner, step, retry = GUIDANCE.get(code, GUIDANCE["request_failed"])
    severity = "error" if entry.status >= 500 or entry.job_status in ("failed", "unknown") else "warning"
    if code == "database_error":
        severity = "critical"
    return replace(entry, error_code=code, failure_reason=reason, responsible=owner,
                   next_step=step, retryable=retry, severity=severity)
