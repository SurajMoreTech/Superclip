"use client";

import { useEffect, useState } from "react";
import { ArrowDown, ArrowUp, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const providers = { gemini: "Gemini", openai: "OpenAI", anthropic: "Anthropic", groq: "Groq", ollama: "Ollama", custom: "Custom provider" };
type Provider = keyof typeof providers;
const groups = { main_models: "Main models", cheap_models: "Economy models", audio_models: "Audio models" };
type Group = keyof typeof groups;
type Settings = Record<Group, string[]> & {
  provider: Provider; base_url: string | null; has_key: boolean; key_hint: string | null;
  last_tested_at: string | null; last_error: string | null;
};
type Model = {
  id: string; display_name: string;
  capabilities: { audio_input: boolean; image_input: boolean; long_context: boolean; fast_cheap: boolean };
};
const selectStyle = "h-9 rounded-md border border-input bg-background px-3 text-sm focus-visible:outline-ring";

async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch("/api/ai/" + path, {
    method, cache: "no-store",
    ...(body ? { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}),
  });
  const data = await response.json();
  if (!response.ok) {
    const detail = data?.error || data?.detail;
    throw new Error(typeof detail === "string" ? detail : "The request failed. Try again.");
  }
  return data;
}

export function AISettingsForm() {
  const [active, setActive] = useState<Provider>();
  const [settings, setSettings] = useState<Settings>();
  const [saved, setSaved] = useState<Settings>();
  const [key, setKey] = useState("");
  const [models, setModels] = useState<Model[]>();
  const [group, setGroup] = useState<Group>("main_models");
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let live = true;
    request<Settings>("settings").then(value => {
      if (live) { setSettings(value); setSaved(value); setActive(value.provider); }
    }).catch(() => { if (live) setError("Could not load your AI settings."); });
    return () => { live = false; };
  }, [reload]);

  async function run(action: () => Promise<void>) {
    setBusy(true); setMessage(""); setError("");
    try { await action(); } catch (err) {
      setError(err instanceof Error ? err.message : "The request failed.");
    } finally { setBusy(false); }
  }
  if (!settings || !saved) return (
    <section role="status" className="space-y-3 rounded-2xl border p-5 text-sm">
      <p>{error || "Loading settings…"}</p>
      {error && <Button variant="outline" onClick={() => { setError(""); setReload(reload + 1); }}>Retry</Button>}
    </section>
  );
  const editable = settings;
  const provider = editable.provider;
  const baseUrl = editable.base_url?.trim() ?? "";
  const accessChanged = !!key.trim() || baseUrl !== (saved.base_url?.trim() ?? "");
  const dirty = accessChanged || active !== provider || Object.keys(groups).some(
    name => editable[name as Group].join("\n") !== saved[name as Group].join("\n")
  );
  const chain = editable[group];
  const distinctModels = new Set(Object.keys(groups).flatMap(name => editable[name as Group]));
  const visible = models?.filter(m => (group !== "audio_models" || m.capabilities.audio_input) &&
    (m.id + " " + m.display_name).toLowerCase().includes(search.toLowerCase()));
  const access = { provider, ...(key.trim() ? { api_key: key.trim() } : {}),
    ...(provider === "custom" || provider === "ollama" ? { base_url: baseUrl || null } : {}) };

  function changeChain(value: string[]) {
    setSettings({ ...editable, [group]: value });
    setMessage(""); setError("");
  }
  function move(index: number, offset: number) {
    const next = [...chain];
    [next[index], next[index + offset]] = [next[index + offset], next[index]];
    changeChain(next);
  }
  async function selectProvider(next: Provider) {
    setKey("");
    await run(async () => {
      const value = await request<Settings>("settings?provider=" + next);
      setSettings(value); setSaved(value); setModels(undefined); setSearch(""); setGroup("main_models");
    });
  }
  async function discover() {
    await run(async () => {
      setModels(undefined);
      if (accessChanged) {
        const value = await request<Settings>("settings", "PATCH", access);
        setSaved(value);
        setSettings({ ...editable, base_url: value.base_url, has_key: value.has_key, key_hint: value.key_hint });
        setKey("");
      }
      const result = await request<{ models: Model[] }>("models?provider=" + provider);
      setModels(result.models); setSearch("");
      setMessage(`${result.models.length} compatible models found.`);
    });
  }
  async function save() {
    await run(async () => {
      const value = await request<Settings>("settings", "PATCH", {
        ...access, main_models: editable.main_models, cheap_models: editable.cheap_models, audio_models: editable.audio_models,
      });
      setSaved(value); setSettings(value); setActive(value.provider); setKey("");
      setMessage("Model preferences saved.");
    });
  }
  async function test() {
    await run(async () => {
      const result = await request<{ ok: boolean; model: string; latency_ms: number; error: string | null }>("test", "POST", {});
      const value = await request<Settings>("settings");
      setSaved(value); setSettings(value);
      if (!result.ok) throw new Error(result.error || "Connection test failed.");
      setMessage(`${result.model} returned valid JSON in ${result.latency_ms} ms.`);
    });
  }

  return (
    <fieldset disabled={busy} className="min-w-0 space-y-5">
      <section className="space-y-4 rounded-2xl border p-5">
        <h2 className="text-sm font-semibold">Provider access</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="grid gap-1.5 text-sm">Provider
            <select className={selectStyle} value={provider} onChange={e => void selectProvider(e.target.value as Provider)}>
              {Object.entries(providers).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="grid gap-1.5 text-sm">API key
            <Input className="ph-no-capture" autoComplete="new-password" autoCapitalize="none" spellCheck={false}
              type="password" value={key} onChange={e => setKey(e.target.value)}
              placeholder={editable.has_key ? `Saved key •••• ${editable.key_hint?.slice(-4) ?? ""}` : "Enter a provider key"} />
          </label>
          {(provider === "custom" || provider === "ollama") && <label className="grid gap-1.5 text-sm sm:col-span-2">API base URL
            <Input type="url" value={editable.base_url ?? ""} onChange={e => setSettings({ ...editable, base_url: e.target.value })} />
          </label>}
        </div>
        <Button variant="outline" onClick={() => void discover()}>{accessChanged ? "Save access and find models" : "Find models"}</Button>
      </section>

      <section className="space-y-4 rounded-2xl border p-5">
        <h2 className="text-sm font-semibold">Model priority</h2>
        <p className="text-sm text-muted-foreground">Super Clip tries each list in order. Choose up to five distinct models across all lists.</p>
        <div className="flex flex-wrap gap-1" role="group" aria-label="Model role">
          {(Object.keys(groups) as Group[]).map(name => <Button size="sm" key={name} variant={group === name ? "secondary" : "ghost"}
            aria-pressed={group === name} onClick={() => { setGroup(name); setSearch(""); }}>{groups[name]}</Button>)}
        </div>
        <p className="text-xs text-muted-foreground">{group === "main_models" ? "Clip selection, campaign checks, titles and hooks."
          : group === "cheap_models" ? "Caption cleanup and tags. Main models follow this list."
          : "Audio-capable models for timing short clips."}</p>
        <ol aria-label={groups[group] + " in priority order"} className="divide-y rounded-lg border">
          {chain.map((id, index) => <li key={id} className="flex items-center gap-2 px-2 py-1.5">
            <span className="w-6 text-center font-mono text-xs text-muted-foreground">{index + 1}</span>
            <span className="min-w-0 flex-1 break-all font-mono text-sm">{id}</span>
            <Button size="icon-sm" variant="ghost" aria-label={`Move ${id} up`} disabled={index === 0} onClick={() => move(index, -1)}><ArrowUp /></Button>
            <Button size="icon-sm" variant="ghost" aria-label={`Move ${id} down`} disabled={index === chain.length - 1} onClick={() => move(index, 1)}><ArrowDown /></Button>
            <Button size="icon-sm" variant="ghost" aria-label={`Remove ${id}`} onClick={() => changeChain(chain.filter(value => value !== id))}><X /></Button>
          </li>)}
        </ol>
        {!chain.length && <p className="text-sm text-muted-foreground">No models selected for this role.</p>}
        {models && <div className="space-y-2">
          <Input type="search" aria-label="Search available models" placeholder="Search available models" value={search} onChange={e => setSearch(e.target.value)} />
          <div className="max-h-64 overflow-auto rounded-lg border" role="group" aria-label="Available models">
            {visible?.map(m => <label key={m.id} className="flex cursor-pointer items-start gap-3 border-b p-3 text-sm last:border-0 hover:bg-muted/30">
              <input type="checkbox" className="mt-1" checked={chain.includes(m.id)}
                disabled={!distinctModels.has(m.id) && distinctModels.size >= 5}
                onChange={e => changeChain(e.target.checked ? [...chain, m.id] : chain.filter(id => id !== m.id))} />
              <span className="min-w-0 break-words">{m.display_name}
                <span className="block break-all font-mono text-xs text-muted-foreground">{m.id}</span>
              </span>
            </label>)}
            {!visible?.length && <p className="p-3 text-sm text-muted-foreground">No matching models.</p>}
          </div>
        </div>}
        <div className="flex flex-wrap gap-2">
          <Button disabled={!dirty || !editable.main_models.length} onClick={() => void save()}>Save preferences</Button>
          <Button variant="outline" disabled={dirty || !editable.main_models.length} onClick={() => void test()}>Test connection</Button>
        </div>
        {editable.last_tested_at && <p className="text-xs text-muted-foreground">Last test {new Date(editable.last_tested_at).toLocaleString()} · {editable.last_error || "Passed"}</p>}
      </section>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      <p role="status" className="text-sm text-muted-foreground">{busy ? "Working…" : message}</p>
    </fieldset>
  );
}
