import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { getServerSession } from "@/server/session";
import { fetchBackend } from "@/server/backend-api";

type Event = {
  created_at: string; task_type: string; provider: string; model: string; requested_model: string | null;
  task_id: string | null; campaign_id: string | null; status: string; latency_ms: number;
  input_tokens: number; output_tokens: number; attempt: number; is_fallback: boolean;
  error_type: string | null; estimated_cost: number | null;
};
type Usage = { events: Event[]; totals: { attempts: number; input_tokens: number; output_tokens: number; estimated_cost: number | null } };
type Filters = { task_id?: string; campaign_id?: string };
const number = new Intl.NumberFormat();
const cost = (usd: number | null) => usd == null ? "Unavailable" : new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", maximumFractionDigits: 6,
}).format(usd);

export default async function AIUsagePage({ searchParams }: { searchParams: Promise<Filters> }) {
  const session = await getServerSession();
  if (!(session?.user as { is_admin?: boolean } | undefined)?.is_admin) return null;
  const filters = await searchParams;
  const query = new URLSearchParams({ limit: "100" });
  if (filters.task_id?.trim()) query.set("task_id", filters.task_id.trim());
  if (filters.campaign_id?.trim()) query.set("campaign_id", filters.campaign_id.trim());
  let usage: Usage | undefined;
  let error = "";
  try {
    const response = await fetchBackend("/api/ai/usage?" + query, { userId: session!.user.id, teamId: null, cache: "no-store" });
    if (response.ok) usage = await response.json() as Usage;
    else error = response.status === 422 ? "Check your video and campaign IDs." : "Could not load AI usage.";
  } catch { error = "The AI usage service could not be reached."; }
  return <>
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="font-display text-3xl font-bold">AI usage</h1>
      <Link className="text-sm font-medium text-brand hover:underline" href="/admin/ai">Model settings →</Link>
    </header>
    <form action="/admin/ai/usage" role="search" className="flex flex-wrap items-end gap-3 rounded-2xl border p-4">
      <label className="grid flex-1 gap-1.5 text-sm">Video task ID<Input name="task_id" defaultValue={filters.task_id} /></label>
      <label className="grid flex-1 gap-1.5 text-sm">Campaign ID<Input name="campaign_id" defaultValue={filters.campaign_id} /></label>
      <Button>Filter</Button>
      <Button variant="ghost" asChild><Link href="/admin/ai/usage">Reset</Link></Button>
    </form>
    {error && <p className="text-sm text-destructive" role="alert">{error}</p>}
    {usage && <>
      <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {Object.entries({ Attempts: number.format(usage.totals.attempts), "Input tokens": number.format(usage.totals.input_tokens),
          "Output tokens": number.format(usage.totals.output_tokens), "Estimated cost": cost(usage.totals.estimated_cost) }).map(([title, value]) =>
          <div className="rounded-xl border p-4" key={title}><dt className="text-xs text-muted-foreground">{title}</dt>
            <dd className="mt-1 font-mono text-xl tabular-nums">{value}</dd></div>)}
      </dl>
      <section className="overflow-hidden rounded-2xl border">
        <h2 className="border-b p-4 text-sm font-semibold">Recent attempts <span className="font-normal text-muted-foreground">· latest 100</span></h2>
        {usage.events.length === 0 ? <p className="p-5 text-sm">No AI attempts recorded for these filters.</p> : <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-muted/30 text-xs text-muted-foreground"><tr>
              {["When / task", "Video / campaign", "Provider / model", "Result", "Latency", "Tokens in / out", "Est. cost"].map(h =>
                <th key={h} scope="col" className="px-4 py-2 font-medium">{h}</th>)}
            </tr></thead>
            <tbody className="divide-y">{usage.events.map((event, index) => <tr key={index} className="align-top [&>td]:px-4 [&>td]:py-3">
              <td className="whitespace-nowrap"><time dateTime={event.created_at}>{new Date(event.created_at).toISOString().replace("T", " ").slice(0, 19)} UTC</time>
                <small className="block text-muted-foreground">{event.task_type.replaceAll("_", " ")}</small></td>
              <td>{event.task_id ? <Link className="text-brand hover:underline" href={`/tasks/${encodeURIComponent(event.task_id)}`}>{event.task_id}</Link> : "—"}
                <small className="block text-muted-foreground">{event.campaign_id || "—"}</small></td>
              <td>{event.provider} <span className="block font-mono text-xs">{event.model}</span>
                {event.requested_model && event.requested_model !== event.model && <small>Requested {event.requested_model}</small>}</td>
              <td>{event.status}<small className="block text-muted-foreground">Attempt {event.attempt}{event.is_fallback && " · fallback"}</small>
                {event.error_type && <small className="block">{event.error_type}</small>}</td>
              <td className="whitespace-nowrap">{number.format(event.latency_ms)} ms</td>
              <td className="whitespace-nowrap">{number.format(event.input_tokens)} / {number.format(event.output_tokens)}</td>
              <td>{cost(event.estimated_cost)}</td>
            </tr>)}</tbody>
          </table>
        </div>}
      </section>
    </>}
  </>;
}
