import { AuditDates } from "./audit-dates";
import { actions } from "./activity-labels";
import { request } from "../request";
import { ActivityFeed, type Activity } from "./activity-feed";

type AuditEntry = Omit<Activity, "user" | "category">;
type EventRow = Pick<Activity, "occurred_at" | "category" | "correlation_id"> & {
  actor: string | null; event_type: string;
};
const pageSize = 25;
type Filters = {
  period?: string; start?: string; end?: string;
  page?: number; snapshot?: string; search?: string; show?: string;
  actor?: string; trace?: string; history?: boolean; preview?: boolean;
};
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const logs = "/admin?view=logs";
const prompts = logs + "&source=prompts";

function validDate(value: string) {
  if (!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value) || value.startsWith("0000")) return false;
  const day = new Date(value + "T00:00:00Z");
  return Number.isFinite(day.getTime()) && day.toISOString().slice(0, 10) === value;
}

const cards = [
  ["all", "Total", "Total requests"],
  ["success", "Success", "Successful or accepted"],
  ["issues", "Issues", "Problems"],
  ["attention", "Attention", "Needs attention"],
];

async function usernames() {
  const response = await request("/admin/users?offset=0&limit=100");
  const names = new Map<string, string>();
  if (response.ok) {
    const { users }: { users: { id: string; username: string }[] } = await response.json();
    for (const user of users) names.set(user.id, user.username);
  }
  return names;
}

async function promptHistory(preview: boolean): Promise<AuditEntry[]> {
  const events: EventRow[] = await (await request("/admin/logs?limit=" + (preview ? 5 : 100))).json();
  return events.map(({ actor, event_type, ...event }) => ({
    ...event, actor_id: actor, action: event_type, status: null, target_id: null,
  }));
}

export async function Audit({
  actor = "", trace = "", history = false, preview = false, page = 1,
  snapshot = "", search = "", show = "all", period = "all", start = "", end = "",
}: Filters) {
  if (!["today", "7", "30", "custom"].includes(period)) period = "all";
  if (period !== "all" && period !== "custom") {
    // Anchor presets while paging, including across UTC midnight.
    const last = snapshot && validDate(end) ? new Date(end + "T00:00:00Z") : new Date();
    end = last.toISOString().slice(0, 10);
    last.setUTCDate(last.getUTCDate() - (period === "today" ? 0 : Number(period) - 1));
    start = last.toISOString().slice(0, 10);
  }
  const validDates = period === "all" || (validDate(start) && validDate(end) && start <= end);
  const validIds = [actor, trace].every(value => !value || uuid.test(value));
  const valid = history || (validIds && validDates);
  let totals: number[] = [];
  const names = await usernames();
  const params = new URLSearchParams({ view: "logs" });
  if (actor) params.set("actor", actor);
  if (trace) params.set("trace", trace);
  const reset = "/admin?" + params;
  let rows: AuditEntry[] = [];
  let more = false;
  if (history) {
    rows = await promptHistory(preview);
  } else if (valid) {
    const query = new URLSearchParams({ limit: String(pageSize), offset: String((page - 1) * pageSize) });
    query.set("summary", "true");
    if (period !== "all") {
      params.set("period", period);
      for (const [name, value] of Object.entries({ start, end })) {
        query.set(name, value);
        params.set(name, value);
      }
    }
    if (actor) query.set("actor_id", actor);
    if (trace) query.set("correlation_id", trace);
    if (/^\d{1,19}$/.test(snapshot) && BigInt(snapshot) <= 9223372036854775807n) query.set("snapshot", snapshot);
    if (["issues", "success", "changes", "attention"].includes(show)) {
      query.set("show", show);
      params.set("show", show);
    }
    if (search) {
      query.set("search", search);
      params.set("search", search);
      const term = search.toLowerCase();
      for (const [id, name] of names) {
        if (name.toLowerCase().includes(term)) query.append("matching_users", id);
      }
      for (const [route, label] of Object.entries(actions)) {
        if (label.toLowerCase().includes(term)) query.append("matching_actions", route);
      }
    }
    const response = await request("/admin/audit?" + query);
    rows = await response.json();
    totals = cards.map(([, header]) => Number(response.headers.get("X-Audit-" + header)));
    more = response.headers.get("X-Has-More") === "true";
    const boundary = response.headers.get("X-Audit-Snapshot");
    if (boundary) params.set("snapshot", boundary);
  }
  function filterLink(value: string) {
    const next = new URLSearchParams(params);
    next.set("show", value);
    return "/admin?" + next;
  }
  const link = (number: number) => "/admin?" + params + "&page=" + number;
  const pages = valid && !history && (more || page > 1) && <nav className="row audit-pages" aria-label="Audit log pages">
      {page > 1 ? <a className="secondary" rel="prev" href={link(page - 1)}>Previous</a> : <span />}
      <span aria-current="page">Page {page}</span>
      {more ? <a className="secondary" rel="next" href={link(page + 1)}>Next</a> : <span />}
    </nav>;
  const account = (id: string) => names.get(id.toLowerCase()) ?? "User " + id.slice(0, 8);
  const entries = rows.map(row => ({
    ...row, user: row.actor_id ? account(row.actor_id) : history ? "System" : "Unverified visitor",
  }));
  return <article className="activity-panel">
    {preview ? <div className="row"><h2>Recent activity</h2><a href={prompts}>View prompt history</a></div> : <>
      <nav className="activity-nav" aria-label="Activity type">
        <a href={logs} aria-current={!history ? "page" : undefined}>User requests</a>
        <a href={prompts} aria-current={history ? "page" : undefined}>Prompt history</a>
      </nav>
      <div>
        <h2>{history ? "Prompt history" : trace ? "Related requests" : actor && valid ? "Requests by " + account(actor) : "Recent activity"}</h2>
        <p>{history ? "See when prompts were created, updated or added to search." :
          trace ? "These requests share a correlation ID. One page visit can trigger several requests." :
          "Each row shows one request, including automatic checks. Open a row for details and related requests."}</p>
      </div>
      {!history && <>
        {(actor || trace) && <a href={logs}>Show all recent requests</a>}
        <details className="activity-lookup" open={!validIds}>
          <summary>Find older requests by ID</summary>
          <form className="audit-filters" action="/admin" method="get">
            <input type="hidden" name="view" value="logs" />
            <label>User ID<input name="actor" defaultValue={actor} placeholder="Any user" /></label>
            <label>Correlation ID<input name="trace" defaultValue={trace} placeholder="Any request" /></label>
            <button className="primary" type="submit">Find requests</button>
          </form>
          {!validIds && <p role="alert">Use the full ID from an expanded activity row, including the dashes.</p>}
        </details>
      </>}
    </>}
    {!history && valid && <>
      <nav aria-label="Request totals" className="audit-cards">
        {cards.map(([value, , label], i) => (
          <a key={value} href={filterLink(value)} aria-current={show === value ? "true" : undefined}>
            <span>{label}</span><strong>{totals[i].toLocaleString("en-US")}</strong>
          </a>
        ))}
      </nav>
      <small>{period === "all" ? "All dates" : start + " through " + end + " UTC"} · Needs attention includes server errors, failed runs and failed or unconfirmed email deliveries.</small>
    </>}
    {!history && validIds && !validDates && <p role="alert">Choose both dates. The end date must be on or after the start date.</p>}
    {validIds && !history && <form className="activity-controls" action="/admin" method="get">
      <input type="hidden" name="view" value="logs" />
      {actor && <input type="hidden" name="actor" value={actor} />}
      {trace && <input type="hidden" name="trace" value={trace} />}
      <label>Search activity
        <input type="search" name="search" placeholder="Username, action or ID" maxLength={100} defaultValue={search} />
      </label>
      <AuditDates period={period} start={start} end={end} />
      <label>Show
        <select name="show" defaultValue={show}>
          <option value="all">All requests</option>
          <option value="issues">Problems only</option>
          <option value="success">Successful or accepted</option>
          <option value="attention">Needs attention</option>
          <option value="changes">Actions beyond viewing</option>
        </select>
      </label>
      <button className="primary" type="submit">Apply</button>
      {(search || show !== "all" || period !== "all") && <a className="secondary" href={reset}>Clear filters</a>}
    </form>}
    {pages}
    {valid && <ActivityFeed entries={entries} history={history} preview={preview} />}
    {rows.length > 10 && pages}
  </article>;
}
