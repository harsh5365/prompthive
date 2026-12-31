"use server";

import { request } from "../request";

export type Step = {
  occurred_at: string;
  action: string;
  status: number | null;
  actor_id: string | null;
};

export async function loadTimeline(trace: string): Promise<Step[]> {
  if (typeof trace !== "string" || !/^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(trace)) {
    throw new Error("Invalid correlation ID");
  }
  return (await request(`/admin/audit/${trace}/timeline`)).json();
}
