"use client";

import { useEffect, useState, useTransition } from "react";
import { deliveries, retryDelivery, sendResult, type Delivery } from "./email-actions";
import type { Run } from "./run-types";

export default function EmailResult({ run, localMailbox }: { run: Run; localMailbox?: boolean }) {
  const [open, expand] = useState(false);
  const [external, specify] = useState(false);
  const [address, edit] = useState("");
  const [mode, choose] = useState<Delivery["format"]>("link");
  const [rows, list] = useState<Delivery[]>([]);
  const [notice, notify] = useState("");
  const [pending, start] = useTransition();
  const [revision, reload] = useState(0);

  useEffect(() => {
    if (!open) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const items = await deliveries(run.id);
        if (!active) return;
        list(items);
        if (items.some(item => ["queued", "sending", "retrying"].includes(item.status))) {
          timer = setTimeout(refresh, 3000);
        }
      } catch {
        if (active) notify("Delivery status unavailable. Reopen to refresh.");
      }
    }
    void refresh();
    return () => { active = false; clearTimeout(timer); };
  }, [open, revision, run.id]);

  function submit(retry?: string) {
    notify("");
    start(async () => {
      try {
        const error = retry ? (await retryDelivery(retry) ? "" : "Retry unavailable.") :
          await sendResult(run.id, mode, external ? address.trim() : null);
        notify(error || (retry ? "Retry queued." : "Delivery listed below. Duplicate requests share one email."));
        if (!error) { edit(""); specify(false); choose("link"); }
      } catch {
        notify("Check delivery status before trying again.");
      }
      reload(value => value + 1);
    });
  }

  if (run.cancel_requested || ["failed", "cancelled"].includes(run.status)) return null;
  return <details className="email-result" onToggle={e => expand(e.currentTarget.open)}>
    <summary>Email result</summary>
    <form onSubmit={e => { e.preventDefault(); submit(); }}>
      {localMailbox && <small>Local testing only. Mailpit captures these messages at 127.0.0.1:8025. Anyone with access to that inbox can read them.</small>}
      <label>Recipient
        <select disabled={pending} value={external ? "other" : "self"} onChange={e => specify(e.target.value === "other")}>
          <option value="self">My verified email</option>
          <option value="other">Another address</option>
        </select>
      </label>
      {external && <label>Email address
        <input type="email" required disabled={pending} maxLength={254} value={address}
          onChange={e => edit(e.target.value)} />
      </label>}
      <label>Include
        <select disabled={pending} value={mode} onChange={e => choose(e.target.value === "link" ? "link" : "response")}>
          <option value="link">Private result link</option>
          <option value="response">Full response</option>
        </select>
      </label>
      <small>{mode === "link" ? "Requires sign-in with the recipient’s verified email. Links expire with the run." :
        "Shares all generated text, including any thinking output. Anyone with the email can read it."}</small>
      {!run.finished_at && <small>Delivery starts only if this run completes.</small>}
      <button className="secondary" disabled={pending}>{pending ? "Working…" : "Queue email"}</button>
    </form>
    <small role="status">{notice}</small>
    {rows.map(item => <div className="run-cost" key={item.id}>
      <strong>{item.recipient}</strong>
      <span>{item.format} · {item.status} · Attempts {item.attempts}</span>
      {item.status === "unknown" && <small>Delivery uncertain. Check the inbox before sending again.</small>}
      {item.status === "failed" && item.attempts < 5 &&
        <button className="secondary" disabled={pending} onClick={() => submit(item.id)}>Retry email</button>}
    </div>)}
  </details>;
}
