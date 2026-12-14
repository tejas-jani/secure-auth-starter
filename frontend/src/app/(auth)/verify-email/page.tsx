import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthCard } from "@/components/AuthCard";
import { FullPageSpinner } from "@/components/ui/Spinner";
import { VerifyEmail } from "./VerifyEmail";

export const metadata: Metadata = {
  title: "Verify email",
  robots: { index: false, follow: false },
};

export default function VerifyEmailPage() {
  return (
    <AuthCard title="Email verification">
      <Suspense fallback={<FullPageSpinner label="Verifying your email…" />}>
        <VerifyEmail />
      </Suspense>
    </AuthCard>
  );
}
