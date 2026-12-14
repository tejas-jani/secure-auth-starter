import type { MetadataRoute } from "next";

import { ENV } from "@/config/ENV";

// Only the public pages: everything else needs a session or a one-time link.
export default function sitemap(): MetadataRoute.Sitemap {
  return ["/login", "/register", "/forgot-password"].map((path) => ({
    url: `${ENV.SITE_URL}${path}`,
    changeFrequency: "yearly",
  }));
}
