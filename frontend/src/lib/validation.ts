// Rules and messages mirror the backend validation in app/api/schemas.
import { z } from "zod";

const email = z
  .string()
  .trim()
  .min(1, "Email is required.")
  .pipe(z.email("Please enter a valid email address."));

const name = z
  .string()
  .trim()
  .min(1, "Name is required.")
  .min(2, "Name must be at least 2 characters long.")
  .max(100, "Name must be at most 100 characters long.");

const newPassword = z
  .string()
  .min(1, "Password is required.")
  .min(8, "Password must be at least 8 characters long.")
  .max(128, "Password must be at most 128 characters long.")
  .regex(/[A-Za-z]/, "Password must contain at least one letter.")
  .regex(/\d/, "Password must contain at least one number.");

const passwordsMatch = {
  path: ["confirmPassword"],
  error: "Passwords don't match.",
};

export const loginSchema = z.object({
  email,
  password: z.string().min(1, "Password is required."),
});

export const registerSchema = z
  .object({
    name,
    email,
    password: newPassword,
    confirmPassword: z.string().min(1, "Please confirm your password."),
  })
  .refine((data) => data.password === data.confirmPassword, passwordsMatch);

export const forgotPasswordSchema = z.object({ email });

export const resetPasswordSchema = z
  .object({
    password: newPassword,
    confirmPassword: z.string().min(1, "Please confirm your password."),
  })
  .refine((data) => data.password === data.confirmPassword, passwordsMatch);

export const profileSchema = z.object({ name });

export type LoginValues = z.infer<typeof loginSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;
export type ForgotPasswordValues = z.infer<typeof forgotPasswordSchema>;
export type ResetPasswordValues = z.infer<typeof resetPasswordSchema>;
export type ProfileValues = z.infer<typeof profileSchema>;
