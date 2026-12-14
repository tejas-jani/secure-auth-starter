"use client";

import Link from "next/link";

import { formatDate, formatRole } from "@/lib/format";
import { useAuthStore } from "@/store/auth-store";

export function Dashboard() {
  const user = useAuthStore((state) => state.user);
  if (!user) return null;

  const cards = [
    {
      title: "Your profile",
      body: "See your account details and update your name.",
      href: "/profile",
      cta: "Open profile",
    },
    ...(user.role === "admin"
      ? [{ title: "User management", body: "Browse every registered user.", href: "/admin/users", cta: "View users" }]
      : []),
  ];

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Hello, {user.name} 👋</h1>
        <p className="mt-1 text-slate-500">Member since {formatDate(user.created_at)}</p>
      </div>

      <dl className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-xl bg-white p-5 ring-1 ring-slate-200">
          <dt className="text-sm text-slate-500">Account role</dt>
          <dd className="mt-1 text-lg font-semibold">{formatRole(user.role)}</dd>
        </div>
        <div className="rounded-xl bg-white p-5 ring-1 ring-slate-200">
          <dt className="text-sm text-slate-500">Email status</dt>
          <dd
            className={`mt-1 text-lg font-semibold ${user.is_email_verified ? "text-emerald-600" : "text-amber-600"}`}
          >
            {user.is_email_verified ? "Verified" : "Not verified yet"}
          </dd>
        </div>
      </dl>

      <div className="grid gap-4 sm:grid-cols-2">
        {cards.map((card) => (
          <div key={card.href} className="rounded-xl bg-white p-5 ring-1 ring-slate-200">
            <h2 className="font-semibold">{card.title}</h2>
            <p className="mt-1 text-sm text-slate-500">{card.body}</p>
            <Link
              href={card.href}
              className="mt-4 inline-block text-sm font-semibold text-indigo-600 hover:text-indigo-700"
            >
              {card.cta} →
            </Link>
          </div>
        ))}
      </div>
    </div>
  );
}
