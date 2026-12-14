export interface ApiSuccess<T> {
  message: string;
  data: T | null;
}

export interface FieldError {
  field: string;
  message: string;
}

export interface ApiErrorBody {
  message: string;
  code: string;
  errors: FieldError[];
}

export type UserRole = "user" | "admin";

export interface User {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  is_email_verified: boolean;
  created_at: string;
}

export interface UserPage {
  items: User[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface Session {
  id: string;
  device: string;
  ip_address: string | null;
  last_active_at: string;
  current: boolean;
}
