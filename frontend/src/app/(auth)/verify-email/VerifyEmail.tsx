"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { FullPageSpinner } from "@/components/ui/Spinner";
import { authApi } from "@/lib/api/endpoints";
import { notifyError, notifySuccess } from "@/lib/notify";
import { useAuthStore } from "@/store/auth-store";

type Status = "verifying" | "verified" | "failed";

export function VerifyEmail() {
  const token = useSearchParams().get("token");
  const [status, setStatus] = useState<Status>(token ? "verifying" : "failed");
  const [errorMessage, setErrorMessage] = useState("This verification link is invalid or incomplete.");
  const requested = useRef(false); // StrictMode runs effects twice; the token is single-use
  const signedIn = useAuthStore((state) => state.user !== null);

  useEffect(() => {
    if (!token || requested.current) return;
    requested.current = true;

    authApi
      .verifyEmail(token)
      .then(({ message }) => {
        notifySuccess(message);
        const { user, setUser } = useAuthStore.getState();
        if (user) setUser({ ...user, is_email_verified: true });
        setStatus("verified");
      })
      .catch((error: unknown) => {
        notifyError(error);
        if (error instanceof Error) setErrorMessage(error.message);
        setStatus("failed");
      });
  }, [token]);

  if (status === "verifying") return <FullPageSpinner label="Verifying your email…" />;

  return (
    <div className="space-y-4 text-sm">
      {status === "verified" ? (
        <p className="rounded-lg bg-emerald-50 p-4 text-emerald-800">
          Your email address is verified. You now have full access to your account.
        </p>
      ) : (
        <div className="space-y-1 rounded-lg bg-red-50 p-4 text-red-800">
          <p>{errorMessage}</p>
          <p>If your email isn&apos;t verified yet, you can send a new link from your dashboard.</p>
        </div>
      )}
      {/* /login sends people who are still logged in straight on to the dashboard. */}
      <Link
        href={signedIn ? "/dashboard" : "/login"}
        className="inline-block font-semibold text-indigo-600 hover:text-indigo-700"
      >
        {signedIn ? "Continue to your dashboard →" : "Continue to log in →"}
      </Link>
    </div>
  );
}
