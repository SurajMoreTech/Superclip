import { Github } from "lucide-react";
import { developerBranding as developer } from "@/lib/developer-branding";

export function GitHubLink() {
  return <nav aria-label="Developer links" className="flex items-center gap-2"><a href={developer.repository} target="_blank" rel="noopener noreferrer"
    className="inline-flex items-center gap-2 rounded-md px-3 py-2 text-sm hover:bg-muted">
    <Github className="size-4" aria-hidden />GitHub
  </a><a href={developer.profile} target="_blank" rel="noopener noreferrer"
    className="inline-flex items-center rounded-md border px-3 py-2 text-sm hover:bg-muted">Follow on GitHub</a></nav>;
}

export function DeveloperLinks() {
  return <div className="flex flex-wrap gap-x-5 gap-y-2 text-sm">
    <a className="underline underline-offset-4" href={developer.repository} target="_blank" rel="noopener noreferrer">Star on GitHub</a>
    <a className="underline underline-offset-4" href={developer.profile} target="_blank" rel="noopener noreferrer">Follow on GitHub</a>
    <a className="underline underline-offset-4" href={developer.issues} target="_blank" rel="noopener noreferrer">Report an Issue</a>
    <a className="underline underline-offset-4" href={developer.profile} target="_blank" rel="noopener noreferrer">Developed by {developer.name}</a>
  </div>;
}
