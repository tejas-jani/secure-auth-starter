import { ENV } from "@/config/ENV";

import type { ApiErrorBody, ApiSuccess, FieldError } from "./types";

const API_BASE = ENV.API_URL;

const NETWORK_ERROR_MESSAGE =
  "We couldn't reach the server. Please check your connection and try again.";
const UNEXPECTED_ERROR_MESSAGE = "Something went wrong on our side. Please try again in a moment.";
const SESSION_EXPIRED_MESSAGE = "Your session has expired. Please log in again.";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly fieldErrors: FieldError[] = [],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  /** Set to false for endpoints where 401 means "wrong credentials", not "token expired". */
  refreshOnUnauthorized?: boolean;
}

let sessionExpiredHandler: (() => void) | null = null;

export function onSessionExpired(handler: () => void) {
  sessionExpiredHandler = handler;
}

// Shared by all requests that hit a 401 at the same time, so only one refresh call is made.
let refreshInFlight: Promise<boolean> | null = null;

function refreshSession(): Promise<boolean> {
  refreshInFlight ??= fetch(`${API_BASE}/auth/refresh`, { method: "POST", credentials: "include" })
    .then(async (response) => {
      if (response.ok) return true;
      // Another tab rotated the token a moment ago; its new cookies are already in place.
      const body = (await readJson(response)) as Partial<ApiErrorBody> | null;
      return body?.code === "token_already_rotated";
    })
    .catch(() => false)
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

async function send(path: string, { method = "GET", body }: RequestOptions): Promise<Response> {
  try {
    return await fetch(`${API_BASE}${path}`, {
      method,
      credentials: "include",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network_error", NETWORK_ERROR_MESSAGE);
  }
}

function toApiError(status: number, payload: unknown): ApiError {
  const body = payload as Partial<ApiErrorBody> | null;
  if (body?.message && body.code) {
    return new ApiError(status, body.code, body.message, body.errors ?? []);
  }
  return new ApiError(status, "unexpected_error", UNEXPECTED_ERROR_MESSAGE);
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<ApiSuccess<T>> {
  const { refreshOnUnauthorized = true } = options;

  let response = await send(path, options);

  if (response.status === 401 && refreshOnUnauthorized) {
    if (await refreshSession()) {
      response = await send(path, options);
    }
    if (response.status === 401) {
      sessionExpiredHandler?.();
      throw new ApiError(401, "session_expired", SESSION_EXPIRED_MESSAGE);
    }
  }

  const payload = await readJson(response);
  if (!response.ok) throw toApiError(response.status, payload);
  return payload as ApiSuccess<T>;
}
