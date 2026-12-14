export const DEFAULT_AUTHENTICATED_PATH = "/dashboard";

// Only same-site relative paths, to prevent open redirects.
export function safeRedirectPath(next: string | null): string {
  if (next && next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/\\")) {
    return next;
  }
  return DEFAULT_AUTHENTICATED_PATH;
}
