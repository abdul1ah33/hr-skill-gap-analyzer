import { isAxiosError } from "axios";
import { t, translateServerMessage } from "./i18n";

/** The backend's error message, or `fallback` when there is none. */
export function getErrorMessage(error: unknown, fallback: string): string {
  if (!isAxiosError(error)) return fallback;
  if (!error.response) return t("Could not reach the server. Check your connection and try again.");

  const detail: unknown = error.response.data?.detail;
  if (typeof detail === "string") return translateServerMessage(detail);

  // FastAPI validation errors: [{ loc: ["body", "phone"], msg: "..." }]
  if (Array.isArray(detail) && detail.length > 0) {
    const { loc, msg } = detail[0] as { loc?: unknown[]; msg?: string };
    const field = String(loc?.at(-1) ?? "").replace(/_/g, " ");
    return msg ? `${field}: ${msg}` : fallback;
  }
  return fallback;
}

/** The machine-readable `code` some errors carry. */
export function getErrorCode(error: unknown): string | undefined {
  return isAxiosError(error) ? error.response?.data?.code : undefined;
}
