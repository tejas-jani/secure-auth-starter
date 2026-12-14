"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import toast from "react-hot-toast";

import { useAuthStore } from "@/store/auth-store";

export function AdminGuard({ children }: { children: ReactNode }) {
  const router = useRouter();
  const isAdmin = useAuthStore((state) => state.user?.role === "admin");

  useEffect(() => {
    if (!isAdmin) {
      toast.error("This area is only available to administrators.", { id: "admin_only" });
      router.replace("/dashboard");
    }
  }, [isAdmin, router]);

  return isAdmin ? children : null;
}
