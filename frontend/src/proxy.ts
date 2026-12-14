import { NextResponse, type NextRequest } from "next/server";

// Optimistic check only: the API validates the tokens. The refresh-token cookie lasts the whole
// session, while the access-token cookie expires after a few minutes. Cookies are scoped to the
// host name, not the port, so the cookie set by the API on localhost:8000 is visible here.
const SESSION_COOKIE = "refresh_token";
const PROTECTED_PREFIXES = ["/dashboard", "/profile", "/admin"];
const GUEST_ONLY_PATHS = ["/login", "/register"];

function matches(pathname: string, prefixes: string[]) {
  return prefixes.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`));
}

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = request.cookies.has(SESSION_COOKIE);

  if (!hasSession && matches(pathname, PROTECTED_PREFIXES)) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("next", `${pathname}${search}`);
    return NextResponse.redirect(loginUrl);
  }

  if (hasSession && matches(pathname, GUEST_ONLY_PATHS)) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*", "/profile/:path*", "/admin/:path*", "/login", "/register"],
};
