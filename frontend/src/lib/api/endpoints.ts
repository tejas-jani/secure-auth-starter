import { apiRequest } from "./client";
import type { Session, User, UserPage } from "./types";

// On these endpoints a 401 means bad credentials, not an expired token, so don't refresh.
const publicCall = { refreshOnUnauthorized: false } as const;

export const authApi = {
  register: (body: { name: string; email: string; password: string }) =>
    apiRequest<User>("/auth/register", { method: "POST", body, ...publicCall }),

  login: (body: { email: string; password: string }) =>
    apiRequest<User>("/auth/login", { method: "POST", body, ...publicCall }),

  logout: () => apiRequest<null>("/auth/logout", { method: "POST", ...publicCall }),

  logoutAll: () => apiRequest<null>("/auth/logout-all", { method: "POST" }),

  sessions: () => apiRequest<Session[]>("/auth/sessions"),

  revokeSession: (id: string) =>
    apiRequest<null>(`/auth/sessions/${encodeURIComponent(id)}`, { method: "DELETE" }),

  verifyEmail: (token: string) =>
    apiRequest<null>("/auth/verify-email", { method: "POST", body: { token }, ...publicCall }),

  resendVerification: () => apiRequest<null>("/auth/resend-verification", { method: "POST" }),

  forgotPassword: (email: string) =>
    apiRequest<null>("/auth/forgot-password", { method: "POST", body: { email }, ...publicCall }),

  resetPassword: (body: { token: string; new_password: string }) =>
    apiRequest<null>("/auth/reset-password", { method: "POST", body, ...publicCall }),
};

export const usersApi = {
  me: () => apiRequest<User>("/users/me"),
  updateMe: (body: { name: string }) =>
    apiRequest<User>("/users/me", { method: "PATCH", body }),
};

export const adminApi = {
  listUsers: (page: number, pageSize = 10) =>
    apiRequest<UserPage>(`/admin/users?page=${page}&page_size=${pageSize}`),
};
