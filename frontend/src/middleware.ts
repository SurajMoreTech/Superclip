import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { getSessionCookie } from "better-auth/cookies";

const PUBLIC_FILE = /\.(.*)$/;

export function middleware(request: NextRequest) {
  if (process.env.NEXT_PUBLIC_NATIVE_WORKSPACE === "1") {
    const host = request.headers.get("host");
    if (host === "127.0.0.1:3001" && request.method === "GET") {
      return NextResponse.redirect(new URL(request.nextUrl.pathname + request.nextUrl.search, "http://localhost:3001"));
    }
    if (host !== "localhost:3001") return new NextResponse(null, { status: 403 });
    const pathname = request.nextUrl.pathname;
    if (["/affiliate", "/settings/creator-program", "/pricing"].some(path => pathname === path || pathname.startsWith(path + "/"))) {
      return NextResponse.redirect(new URL("/settings", "http://localhost:3001"));
    }
    const authPage = ["/sign-in","/sign-up"].includes(pathname);
    if (request.method === "GET" && (authPage || (!getSessionCookie(request) &&
        !pathname.startsWith("/api/") && !pathname.startsWith("/_next/") &&
        pathname !== "/local-workspace" && !PUBLIC_FILE.test(pathname)))) {
      const entry = new URL("/local-workspace", "http://localhost:3001");
      if (!authPage) entry.searchParams.set("next", pathname + request.nextUrl.search);
      return NextResponse.redirect(entry);
    }
  }
  const isLandingOnlyModeEnabled =
    process.env.NEXT_PUBLIC_LANDING_ONLY_MODE === "true";

  if (!isLandingOnlyModeEnabled) {
    return NextResponse.next();
  }

  const { pathname } = request.nextUrl;

  if (
    pathname === "/" ||
    pathname === "/status" ||
    pathname.startsWith("/_next") ||
    pathname.startsWith("/api/billing/webhook") ||
    pathname.startsWith("/ingest/") ||
    // Opt-outs (including mailbox one-click POSTs) must work in every mode.
    pathname === "/email/product-updates/unsubscribe" ||
    PUBLIC_FILE.test(pathname)
  ) {
    return NextResponse.next();
  }

  if (pathname.startsWith("/api")) {
    return NextResponse.json(
      { error: "Super Clip is in landing-page-only mode." },
      { status: 503 }
    );
  }

  const url = request.nextUrl.clone();
  url.pathname = "/";
  url.search = "";
  return NextResponse.redirect(url);
}

export const config = {
  matcher: "/:path*",
};
