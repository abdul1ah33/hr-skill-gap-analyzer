import { useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { getRole } from "../lib/auth";
import { t } from "../lib/i18n";
import { openAsHr } from "../services/demoService";

const linkClass = "shrink-0 rounded-lg bg-white/15 px-3 py-1 font-semibold transition-colors hover:bg-white/25 disabled:opacity-60";

/** On top of every page of the demo, except the public pages and while taking a test. */
export default function DemoBar() {
  const { pathname } = useLocation();
  const [opening, setOpening] = useState(false);
  const role = getRole();

  if (!role || ["/login", "/privacy", "/terms"].includes(pathname) || /^\/assessments\/\d+(\/soft)?$/.test(pathname)) return null;

  return (
    <div className="demo-bar sticky top-0 z-50 flex h-11 items-center justify-between gap-3 bg-[#2b2670] px-4 text-sm text-white">
      <p className="min-w-0 truncate">
        <span className="font-semibold">{t("Demo")}</span>
        <span className="hidden sm:inline"> · {t("Invented people. Everything resets every night.")}</span>
      </p>
      {role === "HR" ? (
        <Link to="/login" className={linkClass}>{t("Try as employee")}</Link>
      ) : (
        <button
          type="button"
          disabled={opening}
          onClick={() => {
            setOpening(true);
            openAsHr().catch(() => setOpening(false));
          }}
          className={linkClass}
        >
          {t("See it as HR")}
        </button>
      )}
    </div>
  );
}
