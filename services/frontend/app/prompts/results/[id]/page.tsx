import { notFound, redirect } from "next/navigation";
import { getSession } from "../../../auth/session";
import { request } from "../../../request";

export default async function SharedResult({ params }: PageProps<"/prompts/results/[id]">) {
  const { id } = await params;
  if (!/^[a-f0-9-]{36}$/.test(id)) notFound();
  if (!await getSession()) redirect("/auth/login?result=" + id);
  const response = await request("/emails/" + id + "/result");
  if (response.status === 503) throw new Error("Account directory unavailable");
  if (!response.ok) return <main className="workspace">
    <h1>Result unavailable</h1>
    <p>Use the account with the verified email that received this link. The run may also have expired.</p>
    <a href="/prompts">Go to prompts</a>
  </main>;
  const result: { output: string } = await response.json();
  return <main className="workspace">
    <h1>Shared response</h1>
    <pre className="shared-response">{result.output}</pre>
    <a href="/prompts">Go to prompts</a>
  </main>;
}
