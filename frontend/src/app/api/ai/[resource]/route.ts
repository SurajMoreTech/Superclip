import { NextResponse } from "next/server";
import { requireAnnouncementAdmin as requireAdmin } from "@/server/announcements";
import { createTextProxyResponse, fetchBackend } from "@/server/backend-api";
import { getServerSession } from "@/server/session";

const methods: Record<string, readonly string[]> = {
  settings: ["GET", "PATCH"], models: ["GET"], test: ["POST"], usage: ["GET"],
};
type Context = { params: Promise<{ resource: string }> };

async function proxy(request: Request, { params }: Context) {
  const { resource } = await params;
  if (!Object.hasOwn(methods, resource)) return new Response(null, { status: 404 });
  if (!methods[resource].includes(request.method)) return new Response(null, { status: 405 });
  const write = request.method !== "GET";
  const denied = await requireAdmin(write ? request : undefined);
  if (denied) return denied;
  const userId = (await getServerSession())?.user?.id;
  if (!userId) return new Response(null, { status: 401 });
  if (write && request.headers.get("content-type")?.split(";")[0].trim() !== "application/json") {
    return NextResponse.json({ error: "Send a JSON request." }, { status: 415 });
  }
  try {
    const query = new URLSearchParams();
    const allowed = resource === "usage" ? ["task_id", "campaign_id", "limit"] : ["provider"];
    const incoming = new URL(request.url).searchParams;
    for (const name of allowed) {
      const value = incoming.get(name);
      if (!write && value) query.set(name, value);
    }
    const path = `/api/ai/${resource}${query.size ? "?" + query.toString() : ""}`;
    const upstream = await fetchBackend(path, {
      userId, teamId: null, method: request.method, cache: "no-store",
      ...(write ? { body: await request.text(), extraHeaders: { "Content-Type": "application/json" } } : {}),
    });
    // Validation errors may include a copy of the user's input.
    if (upstream.status === 422) {
      return NextResponse.json({ error: "Check the provider, model lists and filter values." }, { status: 422 });
    }
    const response = await createTextProxyResponse(upstream);
    response.headers.set("Cache-Control", "private, no-store");
    return response;
  } catch {
    return NextResponse.json({ error: "The AI settings service could not be reached." }, { status: 502 });
  }
}

export { proxy as GET, proxy as PATCH, proxy as POST };
