"use client";

import { useEffect, useState } from "react";

export default function LocalWorkspace() {
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (process.env.NEXT_PUBLIC_NATIVE_WORKSPACE !== "1") {
      window.location.replace("/");
      return;
    }
    const target = new URLSearchParams(location.search).get("next") || "/";
    const next = new URL(target, location.origin);
    fetch("/api/auth/local-workspace", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })
      .then(response => {
        if (!response.ok) throw Error();
        location.replace(next.origin === location.origin ? next.href : "/");
      }).catch(() => setFailed(true));
  }, []);
  return <main className="grid min-h-screen place-content-center text-center">
    {failed ? <button onClick={() => location.reload()}>Couldn’t open the local workspace. Try again</button>
      : <p>Opening Super Clip…</p>}
  </main>;
}
