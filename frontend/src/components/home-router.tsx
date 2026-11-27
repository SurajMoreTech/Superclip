"use client";

import dynamic from "next/dynamic";
import { useEffect } from "react";

import LandingPage from "@/components/landing-page";
import { useSession } from "@/lib/auth-client";
import { isLandingOnlyModeEnabled } from "@/lib/app-flags";

const HomeApp = dynamic(() => import("@/components/home-app"), {
  ssr: false,
});

export function HomeRouter() {
  const { data: session, isPending } = useSession();
  const native = process.env.NEXT_PUBLIC_NATIVE_WORKSPACE === "1";
  useEffect(() => {
    if (native && !isPending && !session?.user) window.location.replace("/local-workspace");
  }, [native, isPending, session]);
  if (native && !session?.user) return null;

  if (!isLandingOnlyModeEnabled && !isPending && session?.user) {
    return <HomeApp />;
  }

  return <LandingPage />;
}
