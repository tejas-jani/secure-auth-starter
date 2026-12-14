"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/Button";
import { ENV } from "@/config/ENV";
import { FormField } from "@/components/ui/FormField";
import { authApi } from "@/lib/api/endpoints";
import { applyServerFieldErrors, notifyError, notifySuccess } from "@/lib/notify";
import { forgotPasswordSchema, type ForgotPasswordValues } from "@/lib/validation";

export function ForgotPasswordForm() {
  const [sentTo, setSentTo] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<ForgotPasswordValues>({
    resolver: zodResolver(forgotPasswordSchema),
    mode: "onChange",
    defaultValues: { email: "" },
  });

  const onSubmit = async ({ email }: ForgotPasswordValues) => {
    try {
      const { message } = await authApi.forgotPassword(email);
      notifySuccess(message);
      setSentTo(email);
    } catch (error) {
      applyServerFieldErrors(error, setError);
      notifyError(error);
    }
  };

  if (sentTo) {
    return (
      <div className="space-y-3 rounded-lg bg-indigo-50 p-4 text-sm text-indigo-900">
        <p>
          If an account exists for <strong>{sentTo}</strong>, a reset link is on its way. The link
          expires in 30 minutes.
        </p>
        {ENV.IS_DEVELOPMENT && (
          <p className="text-indigo-700">
            Development: without SMTP, the link is printed in the email worker log.
          </p>
        )}
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
      <FormField
        label="Email"
        type="email"
        autoComplete="email"
        placeholder="you@example.com"
        registration={register("email")}
        error={errors.email}
      />
      <Button type="submit" className="w-full" loading={isSubmitting} loadingText="Sending link…">
        Send reset link
      </Button>
    </form>
  );
}
