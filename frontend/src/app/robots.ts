import type { MetadataRoute } from "next";

import { ENV } from "@/config/ENV";

// Signed-in pages and one-time links have nothing worth indexing.
export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: ["/login", "/register", "/forgot-password"],
      disallow: ["/dashboard", "/profile", "/admin", "/reset-password", "/verify-email"],
    },
    sitemap: `${ENV.SITE_URL}/sitemap.xml`,
  };
}
