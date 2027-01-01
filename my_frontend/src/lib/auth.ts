import { storageKey } from "./site";

export type UserRole = "HR" | "Employee";

const TOKEN_KEY = storageKey("access_token");
const ASSESSMENT_SESSION_PREFIX = storageKey("assessment-session:");

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

interface TokenData {
  role?: string;
  iat?: number;
  exp?: number;
}

function decode(token: string): TokenData | null {
  try {
    return JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))) as TokenData;
  } catch {
    return null;
  }
}

/** True once more than half of a still valid token's lifetime has passed. */
export function needsRefresh(token: string): boolean {
  const data = decode(token);
  if (!data?.exp || !data.iat) return false;
  const now = Date.now() / 1000;
  return now < data.exp && now > (data.iat + data.exp) / 2;
}

/** Role from the JWT payload (not verified here; the backend checks it). */
export function getRole(): UserRole | null {
  const token = getToken();
  const data = token ? decode(token) : null;

  if (!data || (data.exp && data.exp * 1000 < Date.now())) {
    return null;
  }
  return data.role === "HR" || data.role === "Employee" ? data.role : null;
}

/** Where a user lands after login. */
export function homePathFor(role: UserRole | null): string {
  return role === "Employee" ? "/my/assessments" : "/dashboard";
}

// ─── Assessment session tokens (per browser tab) ─────────────────────────────

export function getAssessmentSession(assessmentId: number): string | null {
  return sessionStorage.getItem(`${ASSESSMENT_SESSION_PREFIX}${assessmentId}`);
}

export function setAssessmentSession(assessmentId: number, token: string): void {
  sessionStorage.setItem(`${ASSESSMENT_SESSION_PREFIX}${assessmentId}`, token);
}

export function clearAssessmentSession(assessmentId: number): void {
  sessionStorage.removeItem(`${ASSESSMENT_SESSION_PREFIX}${assessmentId}`);
}

export function logout(): void {
  localStorage.removeItem(TOKEN_KEY);

  // Don't let the next account on this tab reuse an open assessment session
  Object.keys(sessionStorage)
    .filter((key) => key.startsWith(ASSESSMENT_SESSION_PREFIX))
    .forEach((key) => sessionStorage.removeItem(key));
}
