import { create } from "zustand";

import { onSessionExpired } from "@/lib/api/client";
import { usersApi } from "@/lib/api/endpoints";
import type { User } from "@/lib/api/types";

// Tokens are never stored here; they live in httpOnly cookies.
// "idle" means not loaded yet (fresh page load); "error" means loading failed for a
// reason other than authentication.
type AuthStatus = "idle" | "loading" | "authenticated" | "signed_out" | "error";

interface AuthState {
  user: User | null;
  status: AuthStatus;
  // True after "Log out": don't send the next person back to this user's last page.
  loggedOutByUser: boolean;
  setUser: (user: User) => void;
  clear: (options?: { byUser?: boolean }) => void;
  loadUser: () => Promise<void>;
}

export const useAuthStore = create<AuthState>()((set) => ({
  user: null,
  status: "idle",
  loggedOutByUser: false,

  setUser: (user) => set({ user, status: "authenticated", loggedOutByUser: false }),

  clear: ({ byUser = false } = {}) =>
    set({ user: null, status: "signed_out", loggedOutByUser: byUser }),

  loadUser: async () => {
    set({ status: "loading" });
    try {
      const { data } = await usersApi.me();
      set({ user: data, status: "authenticated" });
    } catch (error) {
      set((state) => ({ status: state.status === "signed_out" ? "signed_out" : "error" }));
      throw error;
    }
  },
}));

// ProtectedShell redirects to the login page once the status becomes "signed_out".
onSessionExpired(() => useAuthStore.getState().clear());
