"use client";

import { useState } from "react";

export function AuditDates({ period, start, end }: { period: string; start: string; end: string }) {
  const [range, setRange] = useState(period);
  return <>
    <label>Date range (UTC)
      <select name="period" value={range} onChange={event => setRange(event.target.value)}>
        <option value="all">All time</option>
        <option value="today">Today</option>
        <option value="7">Last 7 days</option>
        <option value="30">Last 30 days</option>
        <option value="custom">Custom dates</option>
      </select>
    </label>
    {range === "custom" && <>
      <label>From<input type="date" name="start" required defaultValue={start} /></label>
      <label>Through<input type="date" name="end" required defaultValue={end} /></label>
    </>}
  </>;
}
