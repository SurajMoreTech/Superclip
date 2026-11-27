// @vitest-environment node
import { afterEach, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { middleware } from "./middleware";

afterEach(() => vi.unstubAllEnvs());

it("opens protected local links through the workspace and rejects an unrelated host", () => {
  vi.stubEnv("NEXT_PUBLIC_NATIVE_WORKSPACE", "1");
  const open = middleware(new NextRequest("http://localhost:3001/admin/ai", {
    headers: { host: "localhost:3001" },
  }));
  expect(open.headers.get("location")).toBe("http://localhost:3001/local-workspace?next=%2Fadmin%2Fai");
  const other = middleware(new NextRequest("http://example.test/admin/ai", {
    headers: { host: "example.test" },
  }));
  expect(other.status).toBe(403);
});

it("keeps product-update opt-outs reachable in landing-only mode", () => {
  vi.stubEnv("NEXT_PUBLIC_LANDING_ONLY_MODE", "true");
  for (const method of ["GET", "POST"]) {
    const response = middleware(new NextRequest(
      "https://app.example.com/email/product-updates/unsubscribe?token=v1.signed", { method },
    ));
    expect(response.headers.get("x-middleware-next")).toBe("1");
  }
  const blocked = middleware(new NextRequest("https://app.example.com/dashboard"));
  expect(blocked.status).toBe(307);
});
