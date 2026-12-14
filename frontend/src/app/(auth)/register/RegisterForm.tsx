"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { useRevalidateConfirmPassword } from "@/hooks/useRevalidateConfirmPassword";
import { ApiError } from "@/lib/api/client";
import { authApi } from "@/lib/api/endpoints";
import { applyServerFieldErrors, notifyError, notifySuccess } from "@/lib/notify";
import { registerSchema, type RegisterValues } from "@/lib/validation";

export function RegisterForm() {
  const router = useRouter();
  const form = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    mode: "onChange",
    defaultValues: { name: "", email: "", password: "", confirmPassword: "" },
  });
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = form;
  useRevalidateConfirmPassword(form);

  const onSubmit = async ({ name, email, password }: RegisterValues) => {
    try {
      const { message } = await authApi.register({ name, email, password });
      notifySuccess(message);
      reset(); // visited pages stay mounted in the background; don't leave the passwords there
      router.push("/login");
    } catch (error) {
      if (error instanceof ApiError && error.code === "email_taken") {
        setError("email", { type: "server", message: error.message });
      }
      applyServerFieldErrors(error, setError);
      notifyError(error);
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
      <FormField
        label="Full name"
        autoComplete="name"
        placeholder="Jane Doe"
        registration={register("name")}
        error={errors.name}
      />
      <FormField
        label="Email"
        type="email"
        autoComplete="email"
        placeholder="you@example.com"
        registration={register("email")}
        error={errors.email}
      />
      <FormField
        label="Password"
        type="password"
        autoComplete="new-password"
        hint="At least 8 characters, with a letter and a number."
        registration={register("password")}
        error={errors.password}
      />
      <FormField
        label="Confirm password"
        type="password"
        autoComplete="new-password"
        registration={register("confirmPassword")}
        error={errors.confirmPassword}
      />
      <Button type="submit" className="w-full" loading={isSubmitting} loadingText="Creating account…">
        Create account
      </Button>
    </form>
  );
}
