"use server";

import { revalidatePath } from "next/cache";
import { request } from "../request";

const uuid = /^[a-f0-9-]{36}$/;

export type Delivery = {
  id: string;
  recipient: string;
  format: "link" | "response";
  status: "queued" | "sending" | "retrying" | "failed" | "sent" | "unknown" | "cancelled";
  attempts: number;
};

export async function deliveries(run: string): Promise<Delivery[]> {
  if (typeof run !== "string" || !uuid.test(run)) return [];
  const response = await request(`/runs/${run}/emails`);
  if (!response.ok) throw new Error("Delivery history unavailable");
  return response.json();
}

export async function sendResult(run: string, format: Delivery["format"], recipient: string | null): Promise<string> {
  if (typeof run !== "string" || !uuid.test(run) || !["link", "response"].includes(format)) return "Invalid request.";
  if (recipient !== null && (typeof recipient !== "string" || recipient.length > 254 ||
      !/^[a-zA-Z0-9_+%-]+(?:\.[a-zA-Z0-9_+%-]+)*@(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$/.test(recipient) ||
      recipient.split("@")[0].length > 64)) return "Enter one valid email address.";
  const response = await request(`/runs/${run}/emails`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ format, recipient }),
  });
  if (!response.ok) {
    const { detail }: { detail: unknown } = await response.json();
    return typeof detail === "string" ? detail : "Unable to queue delivery.";
  }
  revalidatePath("/prompts");
  return "";
}

export async function retryDelivery(id: string): Promise<boolean> {
  if (typeof id !== "string" || !uuid.test(id)) return false;
  const response = await request(`/emails/${id}/retry`, { method: "POST" });
  if (response.ok) revalidatePath("/prompts");
  return response.ok;
}
