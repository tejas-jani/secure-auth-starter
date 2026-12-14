import toast from "react-hot-toast";
import type { FieldValues, Path, UseFormSetError } from "react-hook-form";

import { ApiError } from "./api/client";

const FALLBACK_ERROR = "Something went wrong. Please try again.";

export function notifySuccess(message: string) {
  toast.success(message);
}

/** Errors with the same code replace each other instead of stacking. */
export function notifyError(error: unknown) {
  if (error instanceof ApiError) {
    toast.error(error.message, { id: error.code });
  } else {
    toast.error(FALLBACK_ERROR, { id: "unexpected_error" });
  }
}

/** `fieldMap` maps backend field names to form field names, e.g. new_password → password. */
export function applyServerFieldErrors<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fieldMap: Record<string, Path<T>> = {},
) {
  if (!(error instanceof ApiError)) return;
  for (const { field, message } of error.fieldErrors) {
    setError(fieldMap[field] ?? (field as Path<T>), { type: "server", message });
  }
}
