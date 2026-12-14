// The only file that reads process.env (enforced by ESLint). NEXT_PUBLIC_* values are inlined
// at build time, so each one must be read with its full literal name.
export const ENV = {
  API_URL: process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1",
  // Public address of the app, used for absolute URLs in the sitemap and robots.txt.
  SITE_URL: (process.env.SITE_URL ?? "http://localhost:3000").replace(/\/$/, ""),
  IS_DEVELOPMENT: process.env.NODE_ENV === "development",
} as const;
