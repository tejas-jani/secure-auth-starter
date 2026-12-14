"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { FullPageSpinner } from "@/components/ui/Spinner";
import { adminApi } from "@/lib/api/endpoints";
import type { UserPage } from "@/lib/api/types";
import { formatDate, formatRole } from "@/lib/format";
import { notifyError } from "@/lib/notify";

const PAGE_SIZE = 10;

export function UsersTable() {
  const router = useRouter();
  const page = Math.max(1, Number.parseInt(useSearchParams().get("page") ?? "", 10) || 1);
  const [result, setResult] = useState<UserPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    adminApi
      .listUsers(page, PAGE_SIZE)
      .then(({ data }) => {
        if (!cancelled) setResult(data);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        notifyError(error);
        setFailed(true);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [page]);

  const goToPage = (next: number) => {
    setLoading(true);
    setFailed(false);
    router.push(`/admin/users?page=${next}`, { scroll: false }); // the page survives a reload
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Users</h1>
        {result && (
          <p className="mt-1 text-slate-500">
            {result.total} registered user{result.total === 1 ? "" : "s"}
          </p>
        )}
      </div>

      {loading && !result ? (
        <FullPageSpinner label="Loading users…" />
      ) : failed ? (
        <p className="rounded-lg bg-red-50 p-4 text-sm text-red-800">
          We couldn&apos;t load the user list. Please try again.
        </p>
      ) : (
        result && (
          <>
            <div
              className={`overflow-x-auto rounded-xl bg-white ring-1 ring-slate-200 ${loading ? "opacity-60" : ""}`}
            >
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-slate-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">Name</th>
                    <th className="px-4 py-3 font-medium">Email</th>
                    <th className="px-4 py-3 font-medium">Role</th>
                    <th className="px-4 py-3 font-medium">Verified</th>
                    <th className="px-4 py-3 font-medium">Joined</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.items.map((user) => (
                    <tr key={user.id}>
                      <td className="px-4 py-3 font-medium text-slate-900">{user.name}</td>
                      <td className="px-4 py-3 text-slate-600">{user.email}</td>
                      <td className="px-4 py-3">{formatRole(user.role)}</td>
                      <td className="px-4 py-3">{user.is_email_verified ? "Yes" : "No"}</td>
                      <td className="px-4 py-3 text-slate-600">{formatDate(user.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-between text-sm text-slate-600">
              <span>
                Page {result.page} of {result.total_pages}
              </span>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  disabled={loading || page <= 1}
                  onClick={() => goToPage(page - 1)}
                >
                  Previous
                </Button>
                <Button
                  variant="secondary"
                  disabled={loading || page >= result.total_pages}
                  onClick={() => goToPage(page + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          </>
        )
      )}
    </div>
  );
}
