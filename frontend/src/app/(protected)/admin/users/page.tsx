import type { Metadata } from "next";
import { Suspense } from "react";

import { FullPageSpinner } from "@/components/ui/Spinner";

import { UsersTable } from "./UsersTable";

export const metadata: Metadata = { title: "Users" };

export default function AdminUsersPage() {
  return (
    <Suspense fallback={<FullPageSpinner label="Loading users…" />}>
      <UsersTable />
    </Suspense>
  );
}
