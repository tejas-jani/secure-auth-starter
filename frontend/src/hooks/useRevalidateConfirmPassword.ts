import { useEffect } from "react";
import type { UseFormReturn } from "react-hook-form";

interface PasswordPair {
  password: string;
  confirmPassword: string;
}

/** Re-checks "confirm password" when "password" changes, once the user has typed in it. */
export function useRevalidateConfirmPassword<T extends PasswordPair>(form: UseFormReturn<T>) {
  const { watch, trigger, getFieldState } = form as unknown as UseFormReturn<PasswordPair>;
  const password = watch("password");

  useEffect(() => {
    if (getFieldState("confirmPassword").isDirty) {
      void trigger("confirmPassword");
    }
  }, [password, trigger, getFieldState]);
}
