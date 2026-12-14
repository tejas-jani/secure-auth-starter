import type { Metadata } from "next";
import Link from "next/link";

import { GoBackButton } from "@/components/GoBackButton";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <main className="relative flex flex-1 items-center justify-center overflow-hidden px-4 py-16">
      {/* Soft background shapes */}
      <div
        aria-hidden
        className="pointer-events-none absolute -top-32 -left-32 h-96 w-96 rounded-full bg-indigo-200/50 blur-3xl"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute -right-24 -bottom-32 h-96 w-96 rounded-full bg-violet-200/50 blur-3xl"
      />

      <div className="relative w-full max-w-lg text-center">
        <Link href="/dashboard" className="text-lg font-bold text-indigo-600">
          AuthApp
        </Link>

        <div className="mx-auto mt-10 flex h-16 w-16 items-center justify-center rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
          <svg
            aria-hidden
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-8 w-8 text-indigo-600"
          >
            <circle cx="11" cy="11" r="7" />
            <path d="m20 20-3.5-3.5" />
            <path d="M9 9.5c.4-1 1.2-1.5 2.1-1.5 1.2 0 2.1.8 2.1 1.9 0 1.6-2.1 1.8-2.1 3.1" />
            <path d="M11.1 15.2h.01" />
          </svg>
        </div>

        <p className="mt-8 bg-linear-to-r from-indigo-600 to-violet-500 bg-clip-text text-8xl font-extrabold tracking-tight text-transparent sm:text-9xl">
          404
        </p>
        <h1 className="mt-4 text-2xl font-semibold text-slate-900 sm:text-3xl">
          We can&apos;t find that page
        </h1>
        <p className="mx-auto mt-3 max-w-md text-slate-600">
          The link may be broken, or the page may have been moved. Check the address, or head
          back to somewhere familiar.
        </p>

        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <Link
            href="/dashboard"
            className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
          >
            Go to your dashboard
          </Link>
          <GoBackButton />
        </div>
      </div>
    </main>
  );
}
