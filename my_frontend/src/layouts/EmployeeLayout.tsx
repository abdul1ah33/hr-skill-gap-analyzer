import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { ClipboardCheck, KeyRound, LogOut, Sparkles } from "lucide-react";

import { t } from "../lib/i18n";
import { tn } from "../lib/names";
import LanguageButton from "../components/LanguageButton";
import api from "../services/api";
import { logout } from "../lib/auth";
import { DEMO } from "../lib/demo";

interface MyProfile {
  first_name: string;
  last_name: string;
  position?: { title: string } | null;
}

/** Layout for employee accounts (self-service portal). */
export default function EmployeeLayout() {
  const navigate = useNavigate();
  const [profile, setProfile] = useState<MyProfile | null>(null);

  useEffect(() => {
    api
      .get<MyProfile>("/me/profile")
      .then((response) => setProfile(response.data))
      .catch(() => setProfile(null));
  }, []);

  function handleLogout() {
    logout();
    navigate("/login");
  }

  const initials = profile ? `${profile.first_name[0]}${profile.last_name[0]}` : "";

  return (
    <div className="min-h-screen w-full" style={{ background: "var(--background)" }}>
      <header
        className="flex min-h-16 flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3 sm:px-8"
        style={{
          background: "var(--card)",
          borderBottom: "1px solid var(--border)",
          boxShadow: "0 1px 4px rgba(0,0,0,0.04)",
        }}
      >
        <div className="flex flex-wrap items-center gap-x-8 gap-y-2">
          <div className="flex items-center gap-3">
            <div
              className="flex h-9 w-9 items-center justify-center rounded-xl text-white"
              style={{ background: "linear-gradient(135deg, var(--primary), #a78bfa)" }}
            >
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <h1 className="text-sm font-bold" style={{ color: "var(--foreground)" }}>
                SmartTNA
              </h1>
              <p className="text-[11px]" style={{ color: "var(--muted-foreground)" }}>
                {t("Employee Portal")}
              </p>
            </div>
          </div>

          <nav className="flex gap-2">
            {[
              { to: "/my/assessments", label: t("My Assessments"), icon: ClipboardCheck },
              // Only for changing the password, which is off in the demo
              ...(DEMO ? [] : [{ to: "/my/account", label: t("My Account"), icon: KeyRound }]),
            ].map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className="flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition-all hover:bg-[var(--sidebar-accent)]"
                style={({ isActive }) =>
                  isActive
                    ? { background: "linear-gradient(135deg, var(--primary), #a78bfa)", color: "#ffffff" }
                    : { color: "var(--sidebar-foreground)" }
                }
              >
                <Icon style={{ width: "16px", height: "16px" }} />
                {label}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <LanguageButton />
          {profile && (
            <div className="hidden text-end sm:block">
              <p className="text-sm font-semibold" style={{ color: "var(--foreground)" }}>
                {profile.first_name} {profile.last_name}
              </p>
              <p className="text-xs" style={{ color: "var(--muted-foreground)" }}>
                {profile.position ? tn(profile.position.title) : t("Employee")}
              </p>
            </div>
          )}
          <div
            className="flex h-9 w-9 items-center justify-center rounded-full text-sm font-bold text-white"
            style={{ background: "linear-gradient(135deg, var(--primary), #a78bfa)" }}
          >
            {initials}
          </div>
          <button
            onClick={handleLogout}
            title={t("Logout")}
            className="flex h-9 w-9 items-center justify-center rounded-lg transition-colors hover:bg-red-500/10"
          >
            <LogOut style={{ width: "16px", height: "16px", color: "var(--destructive)" }} />
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-5xl p-4 sm:p-8">
        <Outlet />
      </main>
    </div>
  );
}
