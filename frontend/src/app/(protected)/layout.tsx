import type { Metadata } from "next";

import { ProtectedShell } from "@/components/ProtectedShell";

export const metadata: Metadata = { robots: { index: false, follow: false } };

export default function ProtectedLayout({ children }: LayoutProps<"/">) {
  return <ProtectedShell>{children}</ProtectedShell>;
}
