import WalletView from "./wallet";
import { Bookmark, Files, Wallet, SlidersHorizontal } from "lucide-react";
import { notFound, redirect } from "next/navigation";
import { Header } from "../shell";
import { request, workspaceRole } from "../request";
import RunSettings from "./run-settings";
import type { Options } from "./run-types";
import Editor from "./editor";
import Library from "./library";
import { libraryItem, type Discovery, type LibraryState, type Prompt } from "./types";

async function read<T>(path: string): Promise<T> {
  const response = await request(path, path.startsWith("/prompts/discover?") ? { signal: AbortSignal.timeout(25000) } : {});
  if (!response.ok) notFound();
  return response.json();
}

export default async function Prompts({ searchParams }: PageProps<"/prompts">) {
  const role = await workspaceRole();
  if (!role) redirect("/");
  if (role === "admin") redirect("/admin");
  const { id, offset, view, cursor, filter, q, collection, rank, category, creator } = await searchParams;
  const searchable = view === "explore" || view === "featured" || view === "search";
  const section = searchable || view === "saved" ? view : "mine";
  const query = searchable && typeof q === "string" ? q.trim().slice(0, 500) : "";
  const selected = section === "saved" && typeof collection === "string" ? collection : "bookmarks";
  const collections = () => read<string[]>("/prompts/collections");
  let content;
  if (view === "credits") {
    const start = Number(offset);
    content = <WalletView offset={Number.isInteger(start) && start > 0 && start <= 2147483647 ? start : 0} />;
  } else if (view === "settings" || id !== undefined || view === "new") {
    if (view === "settings") {
      content = <RunSettings options={await read<Options>("/runs/settings")} />;
    } else {
      if (id !== undefined && (typeof id !== "string" || !/^[a-f0-9-]{36}$/.test(id))) notFound();
      const [options, [history, state, names]] = await Promise.all([
        read<Options>(id ? `/runs/settings?prompt=${id}` : "/runs/settings"),
        id ? Promise.all([
          read<Prompt[]>(`/prompts/${id}/versions`),
          read<LibraryState>(`/prompts/${id}/library`),
          collections(),
        ]) : [[], null, []] as [Prompt[], null, string[]],
      ]);
      content = (
        <Editor
          key={`${id}-${history[0]?.version}`}
          options={{ ...options, localMailbox: (process.env.SMTP_HOST || "mailpit") === "mailpit" }}
          history={history}
          state={state}
          collections={names}
        />
      );
    }
  } else if (searchable) {
    const sort = view === "search" ? "relevance" : view === "featured" ? "featured" :
      typeof rank === "string" && ["starred", "executed", "trending"].includes(rank) ? rank : "recent";
    const topic = typeof category === "string" ? category : "";
    const handle = typeof creator === "string" ? creator : "";
    const params = new URLSearchParams({ q: query, rank: sort, category: topic, creator: handle });
    const { items, ...results } = await read<Discovery>(`/prompts/discover?${params}`);
    content = <Library section={section} query={query} items={items} collections={[]} selected=""
      discovery={results} sort={sort} category={topic} creator={handle} />;
  } else if (section === "saved") {
    const [items, names] = await Promise.all([
      read<Prompt[]>(`/prompts/saved?collection=${encodeURIComponent(selected)}`), collections(),
    ]);
    content = <Library items={items.map(libraryItem)} section={section} query={query}
      collections={names} selected={selected} />;
  } else {
    const term = typeof filter === "string" ? filter.trim().slice(0, 500) : "";
    const params = new URLSearchParams({ q: term });
    if (typeof cursor === "string") params.set("cursor", cursor);
    const response = await request(`/prompts/mine?${params}`);
    const link = (token: string | null) => {
      const search = new URLSearchParams();
      if (term) search.set("filter", term);
      if (token) search.set("cursor", token);
      return search.size ? `/prompts?${search}` : "/prompts";
    };
    if (response.status === 422 && cursor !== undefined) redirect(link(null));
    if (!response.ok) notFound();
    const items: Prompt[] = await response.json();
    if (cursor && !items.length) redirect(link(null));
    const previous = response.headers.get("X-Previous-Cursor");
    const next = response.headers.get("X-Next-Cursor");
    content = <Library items={items.map(libraryItem)} section="mine" query={term}
      collections={[]} selected="" previous={previous && link(previous)} next={next && link(next)} />;
  }

  return (
    <>
      <Header query={query} />
      <main className="studio">
        <aside>
          <nav aria-label="Prompt library">
            <a href="/prompts" aria-current={section === "mine" && view !== "settings" && view !== "credits" ? "page" : undefined}>
              <Files /> My prompts
            </a>
            <a href="/prompts?view=saved" aria-current={section === "saved" ? "page" : undefined}>
              <Bookmark /> Bookmarks
            </a>
            <a href="/prompts?view=credits" aria-current={view === "credits" ? "page" : undefined}>
              <Wallet /> Credits
            </a>
            <a href="/prompts?view=settings" aria-current={view === "settings" ? "page" : undefined}>
              <SlidersHorizontal /> Run settings
            </a>
          </nav>
        </aside>
        {content}
      </main>
    </>
  );
}
