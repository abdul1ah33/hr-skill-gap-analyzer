import api from "../services/api";
import { getToken } from "./auth";
import { language } from "./i18n";

// Arabic names of skills, positions, departments and occupations, by the
// English name in lower case
const arabicNames = new Map<string, string>();

/** Before the first page is shown and after signing in. Without them, names stay English. */
export async function loadNames(): Promise<void> {
  if (language !== "ar" || !getToken()) return;
  try {
    const { data } = await api.get<Record<string, string>>("/translations/names");
    for (const [english, arabic] of Object.entries(data)) arabicNames.set(english.toLowerCase(), arabic);
  } catch {
    // The app still works, with English names
  }
}

/** The name of a skill, position or department in the current language. */
export function tn(name: string | null | undefined): string {
  if (!name) return "";
  return arabicNames.get(name.trim().toLowerCase()) ?? name;
}
