import Link from "next/link";
import { AISettingsForm } from "@/components/admin/ai-settings-form";

export default function AISettingsPage() {
  return <>
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="font-display text-3xl font-bold">AI models</h1>
      <Link className="text-sm font-medium text-brand hover:underline" href="/admin/ai/usage">View AI usage →</Link>
    </header>
    <AISettingsForm />
  </>;
}
