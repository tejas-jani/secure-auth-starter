"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Spinner } from "@/components/ui/Spinner";
import { authApi, usersApi } from "@/lib/api/endpoints";
import type { Session, User } from "@/lib/api/types";
import { formatDate, formatRelativeTime, formatRole } from "@/lib/format";
import { applyServerFieldErrors, notifyError, notifySuccess } from "@/lib/notify";
import { profileSchema, type ProfileValues } from "@/lib/validation";
import { useAuthStore } from "@/store/auth-store";

export function Profile() {
  const user = useAuthStore((state) => state.user);
  if (!user) return null;

  const details = [
    { label: "Name", value: user.name },
    { label: "Email", value: user.email },
    { label: "Role", value: formatRole(user.role) },
    { label: "Email verified", value: user.is_email_verified ? "Yes" : "No" },
    { label: "Account created", value: formatDate(user.created_at) },
  ];

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-semibold">Your profile</h1>

      <section className="rounded-xl bg-white p-6 ring-1 ring-slate-200">
        <h2 className="font-semibold">Account details</h2>
        <dl className="mt-4 divide-y divide-slate-100">
          {details.map(({ label, value }) => (
            <div key={label} className="grid grid-cols-3 gap-4 py-3 text-sm">
              <dt className="text-slate-500">{label}</dt>
              <dd className="col-span-2 font-medium text-slate-900">{value}</dd>
            </div>
          ))}
        </dl>
      </section>

      <EditNameForm user={user} />
      <SessionsSection />
    </div>
  );
}

function EditNameForm({ user }: { user: User }) {
  const setUser = useAuthStore((state) => state.setUser);
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<ProfileValues>({
    resolver: zodResolver(profileSchema),
    mode: "onChange",
    defaultValues: { name: user.name },
  });

  const onSubmit = async (values: ProfileValues) => {
    try {
      const { message, data } = await usersApi.updateMe(values);
      if (data) {
        setUser(data);
        reset({ name: data.name });
      }
      notifySuccess(message);
    } catch (error) {
      applyServerFieldErrors(error, setError);
      notifyError(error);
    }
  };

  return (
    <section className="rounded-xl bg-white p-6 ring-1 ring-slate-200">
      <h2 className="font-semibold">Edit profile</h2>
      {!user.is_email_verified && (
        <p className="mt-2 text-sm text-amber-700">
          Verify your email address to edit your profile.
        </p>
      )}
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-4 max-w-md space-y-4">
        <FormField
          label="Full name"
          autoComplete="name"
          disabled={!user.is_email_verified}
          registration={register("name")}
          error={errors.name}
        />
        <Button
          type="submit"
          loading={isSubmitting}
          loadingText="Saving…"
          disabled={!user.is_email_verified || !isDirty}
        >
          Save changes
        </Button>
      </form>
    </section>
  );
}

function SessionsSection() {
  const clear = useAuthStore((state) => state.clear);
  const [sessions, setSessions] = useState<Session[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [revoking, setRevoking] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    authApi
      .sessions()
      .then(({ data }) => setSessions(data ?? []))
      .catch((error: unknown) => {
        notifyError(error);
        setFailed(true);
      });
  }, []);

  const revoke = async (id: string) => {
    setRevoking(id);
    try {
      const { message } = await authApi.revokeSession(id);
      notifySuccess(message);
      setSessions((current) => current?.filter((s) => s.id !== id) ?? null);
    } catch (error) {
      notifyError(error);
    } finally {
      setRevoking(null);
    }
  };

  const logoutEverywhere = async () => {
    setLoggingOut(true);
    try {
      const { message } = await authApi.logoutAll();
      notifySuccess(message);
      clear({ byUser: true });
    } catch (error) {
      notifyError(error);
      setLoggingOut(false);
    }
  };

  return (
    <section className="rounded-xl bg-white p-6 ring-1 ring-slate-200">
      <h2 className="font-semibold">Where you&apos;re logged in</h2>
      <p className="mt-2 text-sm text-slate-600">
        Don&apos;t recognise a device, or forgot to log out somewhere? Log it out here.
      </p>

      {failed ? (
        <p className="mt-4 text-sm text-red-700">We couldn&apos;t load your devices.</p>
      ) : !sessions ? (
        <div className="mt-4 flex items-center gap-2 text-sm text-slate-500">
          <Spinner decorative /> Loading your devices…
        </div>
      ) : (
        <ul className="mt-4 divide-y divide-slate-100">
          {sessions.map((session) => (
            <li key={session.id} className="flex items-center justify-between gap-4 py-3">
              <div className="text-sm">
                <p className="font-medium text-slate-900">
                  {session.device}
                  {session.current && (
                    <span className="ml-2 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700">
                      This device
                    </span>
                  )}
                </p>
                <p className="text-slate-500">
                  {session.ip_address ?? "Unknown IP"} ·{" "}
                  {session.current ? "Active now" : `Last active ${formatRelativeTime(session.last_active_at).toLowerCase()}`}
                </p>
              </div>
              {!session.current && (
                <Button
                  variant="secondary"
                  onClick={() => revoke(session.id)}
                  loading={revoking === session.id}
                  loadingText="Logging out…"
                  disabled={revoking !== null}
                >
                  Log out
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}

      <div className="mt-4 border-t border-slate-100 pt-4">
        {confirming ? (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm font-medium text-slate-900">
              Log out of all your devices, including this one?
            </p>
            <Button
              variant="danger"
              onClick={logoutEverywhere}
              loading={loggingOut}
              loadingText="Logging out…"
            >
              Yes, log out everywhere
            </Button>
            <Button variant="ghost" onClick={() => setConfirming(false)} disabled={loggingOut}>
              Cancel
            </Button>
          </div>
        ) : (
          <Button variant="secondary" onClick={() => setConfirming(true)}>
            Log out of all devices
          </Button>
        )}
      </div>
    </section>
  );
}
