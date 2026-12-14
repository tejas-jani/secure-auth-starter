"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Button } from "@/components/ui/Button";
import { FullPageSpinner } from "@/components/ui/Spinner";
import { notifyError } from "@/lib/notify";
import { useAuthStore } from "@/store/auth-store";
import { Navbar } from "./Navbar";
import { VerifyEmailBanner } from "./VerifyEmailBanner";

export function ProtectedShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, status, loggedOutByUser, loadUser } = useAuthStore();

  useEffect(() => {
    if (status === "idle") loadUser().catch(notifyError);
    if (status === "signed_out") {
      router.replace(loggedOutByUser ? "/login" : `/login?next=${encodeURIComponent(pathname)}`);
    }
  }, [status, loggedOutByUser, loadUser, router, pathname]);

  useEffect(() => {
    // Back/Forward can restore this page from the browser's memory with the old user still on
    // screen (e.g. after logging out). Reload it so proxy.ts checks the session again.
    const onPageShow = (event: PageTransitionEvent) => {
      if (event.persisted) window.location.reload();
    };
    window.addEventListener("pageshow", onPageShow);
    return () => window.removeEventListener("pageshow", onPageShow);
  }, []);

  if (status === "error") {
    return (
      <div className="flex flex-1 flex-col items-center justify-center gap-4 py-24 text-slate-600">
        <p>We couldn&apos;t load your account.</p>
        <Button variant="secondary" onClick={() => loadUser().catch(notifyError)}>
          Try again
        </Button>
      </div>
    );
  }

  if (!user) return <FullPageSpinner />;

  return (
    <>
      <Navbar user={user} />
      {!user.is_email_verified && <VerifyEmailBanner email={user.email} />}
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8">{children}</main>
    </>
  );
}
