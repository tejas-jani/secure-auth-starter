"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { authApi } from "@/lib/api/endpoints";
import type { User } from "@/lib/api/types";
import { notifyError, notifySuccess } from "@/lib/notify";
import { useAuthStore } from "@/store/auth-store";

export function Navbar({ user }: { user: User }) {
  const pathname = usePathname();
  const clear = useAuthStore((state) => state.clear);
  const [loggingOut, setLoggingOut] = useState(false);

  const links = [
    { href: "/dashboard", label: "Dashboard" },
    { href: "/profile", label: "Profile" },
    ...(user.role === "admin" ? [{ href: "/admin/users", label: "Users" }] : []),
  ];

  const logout = async () => {
    setLoggingOut(true);
    try {
      const { message } = await authApi.logout();
      notifySuccess(message);
      clear({ byUser: true });
    } catch (error) {
      notifyError(error);
      setLoggingOut(false);
    }
  };

  return (
    <header className="border-b border-slate-200 bg-white">
      <nav className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-3">
        <div className="flex items-center gap-6">
          <Link href="/dashboard" className="text-lg font-bold text-indigo-600">
            AuthApp
          </Link>
          <ul className="flex gap-1">
            {links.map(({ href, label }) => (
              <li key={href}>
                <Link
                  href={href}
                  aria-current={pathname.startsWith(href) ? "page" : undefined}
                  className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                    pathname.startsWith(href)
                      ? "bg-indigo-50 text-indigo-700"
                      : "text-slate-600 hover:bg-slate-100"
                  }`}
                >
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
        <div className="flex items-center gap-3">
          <span className="hidden text-sm text-slate-600 sm:inline">{user.name}</span>
          <Button variant="secondary" onClick={logout} loading={loggingOut} loadingText="Logging out…">
            Log out
          </Button>
        </div>
      </nav>
    </header>
  );
}
