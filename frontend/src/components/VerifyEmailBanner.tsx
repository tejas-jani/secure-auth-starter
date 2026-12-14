"use client";

import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { ApiError } from "@/lib/api/client";
import { authApi, usersApi } from "@/lib/api/endpoints";
import { notifyError, notifySuccess } from "@/lib/notify";
import { useAuthStore } from "@/store/auth-store";

export function VerifyEmailBanner({ email }: { email: string }) {
  const [sending, setSending] = useState(false);
  const setUser = useAuthStore((state) => state.setUser);

  const resend = async () => {
    setSending(true);
    try {
      const { message } = await authApi.resendVerification();
      notifySuccess(message);
    } catch (error) {
      notifyError(error);
      if (error instanceof ApiError && error.code === "already_verified") {
        // Verified in another tab: refresh the user so the banner goes away.
        const { data } = await usersApi.me().catch(() => ({ data: null }));
        if (data) setUser(data);
      }
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="border-b border-amber-200 bg-amber-50">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm text-amber-900">
        <p>
          Please verify <strong>{email}</strong> to unlock all features. Check your inbox for the
          link.
        </p>
        <Button variant="secondary" onClick={resend} loading={sending} loadingText="Sending…">
          Resend link
        </Button>
      </div>
    </div>
  );
}
