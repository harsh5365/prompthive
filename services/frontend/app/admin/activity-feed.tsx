"use client";

import { Timeline } from "./timeline";
import { useEffect, useState } from "react";
import { ChevronDown, CircleCheck, CircleAlert, Clock, Search } from "lucide-react";
import { activityLabel, outcome } from "./activity-labels";

export type Activity = {
  occurred_at: string;
  actor_id: string | null;
  action: string;
  target_id: string | null;
  status: number | null;
  correlation_id: string | null;
  category?: string | null;
  user: string;
  duration_ms?: number | null;
  error_code?: string | null;
  failure_reason?: string | null;
  responsible?: string | null;
  next_step?: string | null;
  severity?: string;
  retryable?: boolean | null;
  job_id?: string | null;
  job_status?: string | null;
};

const jobLabels: Record<string, string> = {
  failed: "Failed", unknown: "Delivery unconfirmed", sent: "Email sent",
  completed: "Completed", queued: "Queued", running: "Running", sending: "Sending",
  retrying: "Retry scheduled", cancelled: "Cancelled",
};

const helpLinks: Record<string, [string, string]> = {
  insufficient_credits: ["users", "Review user credits"],
  spending_cap: ["credits", "Review credit policy"],
  platform_disabled: ["models", "Review models"],
  model_unavailable: ["models", "Review models"],
  admin_required: ["users", "View users"],
  permission: ["users", "View users"],
  interrupted: ["queues", "Check workers"],
  run_failed: ["queues", "Check workers"],
  queue_unknown: ["queues", "Check queues"],
  retry_unavailable: ["queues", "Check queues"],
};

function Explanation({ row }: { row: Activity }) {
  const link = helpLinks[row.error_code ?? ""];
  if (row.failure_reason) return (
    <div className="audit-explanation">
      <strong>What happened</strong>
      <p>{row.job_status && "The request was accepted. "}{row.failure_reason}</p>
      <strong>What to do next</strong>
      <p>{row.next_step}</p>
      <dl>
        <dt>Who can help</dt><dd>{row.responsible}</dd>
        <dt>Try again?</dt><dd>{row.retryable ? "Yes, after following the steps above." : "Hold off until the issue has been reviewed."}</dd>
        <dt>Severity</dt><dd className="audit-severity">{row.severity}</dd>
      </dl>
      {link && <a href={"/admin?view=" + link[0]}>{link[1]}</a>}
    </div>
  );
  if (row.job_id) return <p>The request was accepted. {row.job_status
    ? "Current job status — " + (jobLabels[row.job_status] ?? row.job_status)
    : "The job record is no longer available."}</p>;
  return <p>{outcome(row.status).help}</p>;
}

export function ActivityFeed({ entries, history, preview }: {
  entries: Activity[]; history: boolean; preview: boolean;
}) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [zone, setZone] = useState("UTC");
  useEffect(() => setZone(Intl.DateTimeFormat().resolvedOptions().timeZone), []);
  const date = new Intl.DateTimeFormat("en", {
    timeZone: zone, month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  });
  const matches = !history ? entries : entries.filter(row =>
    [row.user, activityLabel(row.action), row.category, row.actor_id, row.correlation_id, row.action]
      .join(" ").toLowerCase().includes(search.trim().toLowerCase())
  );
  const start = (page - 1) * 10;
  const visible = history ? matches.slice(start, start + 10) : matches;

  return <>
    {!preview && <>
      {history && <div className="activity-controls">
        <label><Search aria-hidden="true" /> Search recent activity
          <input type="search" placeholder="Username, action or ID" value={search}
            onChange={event => { setSearch(event.target.value); setPage(1); }} />
        </label>
      </div>}
      <div className="row activity-count">
        <small role="status">{visible.length} {visible.length === 1 ? "record" : "records"} on this page</small>
        <small>Times in {zone.replaceAll("_", " ")}</small>
      </div>
    </>}
    {!matches.length && <p>{entries.length ? "No matches. Try a shorter name or clear the filters." : "No activity to show here yet."}</p>}
    <div className="activity-list">
      {visible.map(row => {
        const result = outcome(row.status);
        const issue = !!row.failure_reason || (row.status ?? 0) >= 400;
        const label = row.job_status ? jobLabels[row.job_status] ?? row.job_status : result.label;
        const Icon = issue ? CircleAlert : row.status === 202 && !["sent", "completed", "cancelled"].includes(row.job_status ?? "") ? Clock : CircleCheck;
        return <details className="activity-row" key={row.occurred_at + row.action + row.correlation_id}>
          <summary>
            <span className="activity-description">
              <strong>{activityLabel(row.action)}</strong>
              <span>{row.user}{row.category && " · " + row.category}</span>
            </span>
            <span className={issue ? "result issue" : "result"}><Icon aria-hidden="true" />{label}</span>
            <time dateTime={row.occurred_at}>{date.format(new Date(row.occurred_at))}</time>
            <ChevronDown aria-hidden="true" />
          </summary>
          <div className="activity-detail">
            <Explanation row={row} />
            <div className="activity-links">
              {row.actor_id && <a href={"/admin?view=logs&actor=" + row.actor_id}>View this user’s requests</a>}
              {row.correlation_id && <a href={"/admin?view=logs&trace=" + row.correlation_id}>View related requests</a>}
            </div>
            {row.correlation_id && <Timeline trace={row.correlation_id} zone={zone} user={row.user} actor={row.actor_id} />}
            <details className="audit-technical">
              <summary>Technical details</summary>
              <dl>
              <dt>Exact time</dt><dd>{new Date(row.occurred_at).toISOString().replace("T", " ").replace("Z", " UTC")}</dd>
              <dt>{history ? "Event" : "Request"}</dt><dd>{row.action} {row.status}</dd>
              {row.duration_ms != null && <><dt>Response time</dt><dd>{row.duration_ms} ms</dd></>}
              {row.error_code && <><dt>Error code</dt><dd>{row.error_code}</dd></>}
              {row.job_id && <><dt>Job ID</dt><dd>{row.job_id}</dd></>}
              {row.actor_id && <><dt>User ID</dt><dd>{row.actor_id}</dd></>}
              {row.target_id && <><dt>Item ID</dt><dd>{row.target_id}</dd></>}
              {row.correlation_id && <><dt>Correlation ID</dt><dd>{row.correlation_id}</dd></>}
              </dl>
            </details>
          </div>
        </details>;
      })}
    </div>
    {history && matches.length > 10 && <nav className="row" aria-label="Prompt history pages">
      <button className="secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</button>
      <span aria-live="polite">Page {page} of {Math.ceil(matches.length / 10)}</span>
      <button className="secondary" disabled={start + 10 >= matches.length} onClick={() => setPage(page + 1)}>Next</button>
    </nav>}
  </>;
}
