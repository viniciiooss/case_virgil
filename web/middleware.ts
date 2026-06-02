import { NextRequest, NextResponse } from "next/server";

const DEFAULT_PUBLIC_HOSTS = ["localhost:3000", "127.0.0.1:3000"];
const DEFAULT_ADMIN_HOSTS = ["localhost:3001", "127.0.0.1:3001"];

function parseHosts(value: string | undefined, fallback: string[]) {
  return (value || fallback.join(","))
    .split(",")
    .map((host) => host.trim().toLowerCase())
    .filter(Boolean);
}

const publicHosts = parseHosts(process.env.PUBLIC_WEB_HOSTS, DEFAULT_PUBLIC_HOSTS);
const adminHosts = parseHosts(process.env.ADMIN_WEB_HOSTS, DEFAULT_ADMIN_HOSTS);

function configuredUrl(key: "ADMIN_WEB_URL" | "PUBLIC_WEB_URL", fallback: string) {
  const value = process.env[key]?.trim();
  return value && /^https?:\/\//.test(value) ? value.replace(/\/$/, "") : fallback;
}

function hostOf(req: NextRequest) {
  return (req.headers.get("host") || "").toLowerCase();
}

function redirectTo(base: string, pathname: string, req: NextRequest) {
  const url = new URL(base);
  url.pathname = pathname;
  url.search = req.nextUrl.search;
  return NextResponse.redirect(url);
}

export function middleware(req: NextRequest) {
  const host = hostOf(req);
  const pathname = req.nextUrl.pathname;
  const isDashboard = pathname === "/dashboard" || pathname.startsWith("/dashboard/");
  const isAdminHost = adminHosts.includes(host);
  const isPublicHost = publicHosts.includes(host);

  if (isDashboard && !isAdminHost) {
    return redirectTo(configuredUrl("ADMIN_WEB_URL", "http://localhost:3001"), pathname, req);
  }

  if (isAdminHost && !isDashboard) {
    return redirectTo(configuredUrl("ADMIN_WEB_URL", "http://localhost:3001"), "/dashboard", req);
  }

  if (isPublicHost && isDashboard) {
    return redirectTo(configuredUrl("ADMIN_WEB_URL", "http://localhost:3001"), pathname, req);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
