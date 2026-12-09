export interface Account {
  id: string;
  email: string;
  role: "user" | "admin";
  status: "pending" | "active" | "locked";
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AccessSession {
  accessToken: string;
  expiresAt: number;
  user: Account;
}

export const NEW_PASSWORD_MIN = 15;
export const PASSWORD_MAX = 128;
const EMAIL_TOKEN = /^[A-Za-z0-9_-]{43}$/;

export function isEmailToken(value: string): boolean {
  return EMAIL_TOKEN.test(value);
}

export function validEmail(value: string): boolean {
  return value.trim().length <= 320 && /^[^\s@]+@[^\s@]+$/u.test(value.trim());
}

export function validPassword(value: string, isNew = false): boolean {
  const length = Array.from(value).length;
  return length >= (isNew ? NEW_PASSWORD_MIN : 1) && length <= PASSWORD_MAX;
}

export function asRecord(value: unknown): Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}

function isDate(value: unknown): value is string {
  return typeof value === "string" && Number.isFinite(Date.parse(value));
}

export function parseAccount(value: unknown): Account | null {
  const { id, email, role, status, verified_at, created_at, updated_at } = asRecord(value);
  if (
    typeof id !== "string" || !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id) ||
    typeof email !== "string" || !validEmail(email) ||
    (role !== "user" && role !== "admin") ||
    (status !== "active" && status !== "locked" && status !== "pending") ||
    (verified_at !== null && !isDate(verified_at)) || !isDate(created_at) || !isDate(updated_at)
  ) return null;
  return { id, email, role, status, verified_at, created_at, updated_at };
}

export function parseAccessSession(value: unknown): AccessSession | null {
  const { access_token, token_type, expires_in, user } = asRecord(value);
  const account = parseAccount(user);
  if (
    !account || account.status !== "active" || token_type !== "Bearer" ||
    typeof access_token !== "string" || !/^[\w-]+\.[\w-]+\.[\w-]+$/.test(access_token) ||
    typeof expires_in !== "number" || !Number.isInteger(expires_in) || expires_in < 0 || expires_in > 900
  ) return null;
  return { accessToken: access_token, expiresAt: Date.now() + expires_in * 1000, user: account };
}
