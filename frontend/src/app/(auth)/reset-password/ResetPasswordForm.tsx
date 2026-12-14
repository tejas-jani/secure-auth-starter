"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { useRevalidateConfirmPassword } from "@/hooks/useRevalidateConfirmPassword";
import { ApiError } from "@/lib/api/client";
import { authApi } from "@/lib/api/endpoints";
import { applyServerFieldErrors, notifyError, notifySuccess } from "@/lib/notify";
import { resetPasswordSchema, type ResetPasswordValues } from "@/lib/validation";

export function ResetPasswordForm() {
  const router = useRouter();
  const token = useSearchParams().get("token");
  const form = useForm<ResetPasswordValues>({
    resolver: zodResolver(resetPasswordSchema),
    mode: "onChange",
    defaultValues: { password: "", confirmPassword: "" },
  });
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = form;
  useRevalidateConfirmPassword(form);
  const [linkRejected, setLinkRejected] = useState(false);

  if (!token || linkRejected) {
    return (
      <div className="space-y-4 text-sm text-slate-600">
        <p>
          {linkRejected
            ? "This password reset link is invalid, has expired or was already used."
            : "This password reset link is invalid or incomplete."}
        </p>
        <Link href="/forgot-password" className="font-semibold text-indigo-600 hover:text-indigo-700">
          Request a new link
        </Link>
      </div>
    );
  }

  const onSubmit = async ({ password }: ResetPasswordValues) => {
    try {
      const { message } = await authApi.resetPassword({ token, new_password: password });
      notifySuccess(message);
      reset(); // visited pages stay mounted in the background; don't leave the passwords there
      router.replace("/login");
    } catch (error) {
      applyServerFieldErrors(error, setError, { new_password: "password" });
      notifyError(error);
      if (error instanceof ApiError && error.code === "invalid_token") setLinkRejected(true);
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
      <FormField
        label="New password"
        type="password"
        autoComplete="new-password"
        hint="At least 8 characters, with a letter and a number."
        registration={register("password")}
        error={errors.password}
      />
      <FormField
        label="Confirm new password"
        type="password"
        autoComplete="new-password"
        registration={register("confirmPassword")}
        error={errors.confirmPassword}
      />
      <Button type="submit" className="w-full" loading={isSubmitting} loadingText="Saving…">
        Reset password
      </Button>
    </form>
  );
}
