export const actions: Record<string, string> = {
  "GET /me": "Check signed-in account",
  "GET /credits": "View credit balance",
  "GET /admin/credits": "View credit policy",
  "PUT /admin/credits": "Update credit policy",
  "GET /runs/settings": "View run settings",
  "PUT /runs/settings": "Update run settings",
  "PUT /runs/keys/{provider}": "Save provider key",
  "DELETE /runs/keys/{provider}": "Remove provider key",
  "POST /runs/keys/{provider}/validate": "Check provider key",
  "POST /runs/estimate": "Estimate run cost",
  "POST /runs": "Submit a prompt run",
  "GET /runs": "View run history",
  "GET /runs/{key}": "View a run",
  "DELETE /runs/{key}": "Delete a run",
  "POST /runs/{key}/cancel": "Cancel a run",
  "GET /runs/{key}/stream": "Follow a live run",
  "POST /runs/{run}/emails": "Request result email",
  "GET /runs/{run}/emails": "Check email deliveries",
  "POST /emails/{key}/retry": "Retry email delivery",
  "GET /emails/{key}/result": "Open emailed result",
  "GET /admin/users": "View users",
  "GET /admin/audit/{trace}/timeline": "View activity timeline",
  "run.queued": "Run queued",
  "run.started": "Run started",
  "run.completed": "Run completed",
  "run.failed": "Run failed",
  "run.cancelled": "Run cancelled",
  "credits.reserved": "Credits reserved",
  "credits.charged": "Reserved credits charged",
  "credits.partial": "Unused credits refunded",
  "credits.refunded": "All reserved credits refunded",
  "email.queued": "Email queued",
  "email.sending": "Sending email",
  "email.sent": "Email sent",
  "email.failed": "Email delivery failed",
  "email.retrying": "Email retry scheduled",
  "email.cancelled": "Email cancelled",
  "email.unknown": "Email delivery unconfirmed",
  "GET /admin/audit": "View activity logs",
  "GET /admin/logs": "View prompt history",
  "GET /admin/analytics": "View activity totals",
  "GET /admin/models": "View model settings",
  "PUT /admin/models/{model}": "Change model availability",
  "PUT /admin/grants/{key}": "Grant credits",
  "GET /admin/queues": "Check background jobs",
  "POST /admin/queues/{key}/retry": "Retry a background job",
  "POST /admin/queues/{queue}/consumption/{action}": "Change queue processing",
  "GET /prompts/explore": "Explore prompts",
  "GET /prompts/saved": "View saved prompts",
  "PUT /prompts/{key}/saved": "Save a prompt",
  "DELETE /prompts/{key}/saved": "Remove a saved prompt",
  "POST /prompts/{key}/versions/{version}/fork": "Copy a prompt",
  "POST /prompts/{key}/versions/{version}/run": "Run a prompt version",
  "PUT /admin/featured/{key}": "Change featured prompt",
  "GET /prompts/collections": "View collections",
  "GET /prompts/{key}/library": "Check prompt in library",
  "PUT /prompts/{key}/star": "Star a prompt",
  "DELETE /prompts/{key}/star": "Remove a star",
  "POST /prompts/{key}/versions/{version}/report": "Report a prompt",
  "POST /prompts": "Create a prompt",
  "GET /prompts": "Search prompts",
  "PUT /prompts/{key}": "Edit a prompt",
  "GET /prompts/{key}": "Open a prompt",
  "GET /prompts/mine": "View personal prompts",
  "GET /prompts/{key}/versions": "View prompt versions",
  "POST /prompts/{key}/versions/{version}/restore": "Restore a prompt version",
  "GET /prompts/discover": "Discover prompts",
  "prompt.created": "Prompt created",
  "prompt.revised": "Prompt updated",
  "indexing.completed": "Search index updated",
};

export function activityLabel(action: string) {
  return actions[action] ?? "Other activity";
}

const reasons: Record<number, string> = {
  401: "The account could not be verified. Ask the person to sign in again.",
  403: "This action requires permission. Check the person’s role if they expected access.",
  404: "The item could not be found or is unavailable to this person.",
  409: "The request conflicts with an existing change. Check the current state before retrying.",
  422: "Some information was missing or invalid. Check the submitted details.",
  429: "Too many requests arrived at once. Wait a minute before trying again.",
};

export function outcome(status: number | null) {
  if (status === null) return { label: "Recorded", help: "This event was saved in prompt history." };
  if (status === 202) return { label: "Accepted", help: "The request was accepted. Background work may still be in progress." };
  if (status < 300) return { label: "Successful", help: "The app handled this request successfully." };
  if (status < 400) return { label: "Redirected", help: "The app directed the request elsewhere." };
  return {
    label: status === 403 ? "Access denied" : status === 401 ? "Sign-in required" :
      status === 429 ? "Rate limited" : status >= 500 ? "Service error" : "Unsuccessful",
    help: reasons[status] ?? "Review related activity. If the problem continues, share the correlation ID with support.",
  };
}
