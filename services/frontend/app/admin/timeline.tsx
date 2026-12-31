"use client";

import { useState } from "react";
import { activityLabel, outcome } from "./activity-labels";
import { loadTimeline, type Step } from "./timeline-action";

export function Timeline({ trace, zone, user, actor }: {
  trace: string; zone: string; user: string; actor: string | null;
}) {
  const [steps, setSteps] = useState<Step[]>();
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  async function load() {
    setLoading(true);
    setFailed(false);
    try {
      setSteps(await loadTimeline(trace));
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  }
  const date = new Intl.DateTimeFormat("en", {
    timeZone: zone, month: "short", day: "numeric", hour: "numeric", minute: "2-digit", second: "2-digit",
  });
  return <details className="audit-timeline" onToggle={event => {
    if (event.currentTarget.open && !steps && !loading) void load();
  }}>
    <summary>Activity timeline</summary>
    {loading && <p role="status">Loading related activity…</p>}
    {failed && <p role="alert">Couldn’t load activity. <button onClick={load}>Try again</button></p>}
    {steps && <>
      <p>Recorded steps sharing this correlation ID, oldest first. Times in {zone.replaceAll("_", " ")}.</p>
      {!steps.length && <p>No linked steps were found.</p>}
      <ol>
        {steps.slice(0, 100).map((step, index) => (
          <li key={index} className={(step.status ?? 0) >= 400 || /\.(failed|unknown)$/.test(step.action) ? "problem" : ""}>
            <time dateTime={step.occurred_at}>{date.format(new Date(step.occurred_at))}</time>
            <div>
              <strong>{activityLabel(step.action)}</strong>
              {step.status !== null && <span> · {outcome(step.status).label}
                {" · "}{!step.actor_id ? "Unverified visitor" : step.actor_id === actor ? user : "User " + step.actor_id.slice(0, 8)}
              </span>}
            </div>
          </li>
        ))}
      </ol>
      {steps.length > 100 && <p>Showing the first 100 steps. See related requests for more.</p>}
    </>}
  </details>;
}
