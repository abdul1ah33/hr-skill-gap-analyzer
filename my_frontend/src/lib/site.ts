/** The folder the site runs under: "" normally, "/demo" when built with VITE_BASE=/demo/. */
export const BASE = import.meta.env.BASE_URL.replace(/\/$/, "");

/**
 * The name of something saved in the browser. Two copies on one domain share
 * that storage, so a copy in a folder puts its own name in front
 * (index.html does the same).
 */
export function storageKey(name: string): string {
  return BASE ? `${BASE.slice(1)}:${name}` : name;
}
