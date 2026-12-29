import {
  LayoutDashboard,
  Users,
  Building2,
  BriefcaseBusiness,
  Sparkles,
  Settings,
  Search,
  Bell,
  LogOut,
  BarChart3,
  ClipboardCheck,
} from "lucide-react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { t } from "../lib/i18n";
import LanguageButton from "../components/LanguageButton";
import { logout } from "../lib/auth";

const navigation = [
  {
    name: t("Dashboard"),
    path: "/dashboard",
    icon: LayoutDashboard,
  },
  {
    name: t("Employees"),
    path: "/employees",
    icon: Users,
  },
  {
    name: t("Departments"),
    path: "/departments",
    icon: Building2,
  },
  {
    name: t("Positions"),
    path: "/positions",
    icon: BriefcaseBusiness,
  },
  {
    name: t("Gap Analysis"),
    path: "/gap-analysis",
    icon: BarChart3,
  },
  {
    name: t("Assessments"),
    path: "/skill-assessments",
    icon: ClipboardCheck,
  },
  {
    name: t("Skills"),
    path: "/skills",
    icon: Sparkles,
  },
];

export default function AppLayout() {
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <div className="flex h-screen w-full overflow-hidden" style={{ background: "var(--background)" }}>
      {/* Sidebar */}
      <aside
        className="flex w-64 shrink-0 flex-col overflow-y-auto"
        style={{
          background: "var(--sidebar)",
          borderInlineEnd: "1px solid var(--sidebar-border)",
          boxShadow: "2px 0 8px rgba(0,0,0,0.04)",
        }}
      >
        {/* Logo */}
        <div
          className="flex h-16 items-center px-6"
          style={{ borderBottom: "1px solid var(--sidebar-border)" }}
        >
          <div className="flex items-center gap-3">
            <div
              className="flex h-9 w-9 items-center justify-center rounded-xl text-white"
              style={{ background: "linear-gradient(135deg, var(--primary), #a78bfa)" }}
            >
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <h1 className="text-sm font-bold" style={{ color: "var(--foreground)", letterSpacing: "-0.01em" }}>
                {t("HR Skill Gap")}
              </h1>
              <p className="text-[11px]" style={{ color: "var(--muted-foreground)" }}>
                {t("Analytics Platform")}
              </p>
            </div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-4 py-5 space-y-1">
          {navigation.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.path}
                to={item.path}
                className="flex items-center gap-3 rounded-xl px-4 py-2.5 text-sm font-medium transition-all duration-150 hover:bg-[var(--sidebar-accent)]"
                style={({ isActive }) =>
                  isActive
                    ? {
                        background: "linear-gradient(135deg, var(--primary), #a78bfa)",
                        color: "#ffffff",
                      }
                    : { color: "var(--sidebar-foreground)" }
                }
              >
                <Icon className="h-4.5 w-4.5 shrink-0" style={{ width: "18px", height: "18px" }} />
                {item.name}
              </NavLink>
            );
          })}
        </nav>

        {/* Bottom – Settings */}
        <div className="px-4 pb-4 space-y-1" style={{ borderTop: "1px solid var(--sidebar-border)", paddingTop: "16px" }}>
          <NavLink
            to="/settings"
            className="flex items-center gap-3 rounded-xl px-4 py-2.5 text-sm font-medium transition-all duration-150 hover:bg-[var(--sidebar-accent)]"
            style={({ isActive }) =>
              isActive
                ? { background: "linear-gradient(135deg, var(--primary), #a78bfa)", color: "#ffffff" }
                : { color: "var(--sidebar-foreground)" }
            }
          >
            <Settings style={{ width: "18px", height: "18px" }} />
            {t("Settings")}
          </NavLink>

          {/* User profile footer */}
          <div
            className="mt-4 flex items-center gap-3 rounded-xl px-3 py-3"
            style={{ background: "var(--muted)" }}
          >
            <div
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-bold text-white"
              style={{ background: "linear-gradient(135deg, var(--primary), #a78bfa)" }}
            >
              {t("HR avatar")}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold" style={{ color: "var(--foreground)" }}>
                {t("HR Manager")}
              </p>
              <p className="truncate text-xs" style={{ color: "var(--muted-foreground)" }}>
                {t("Administrator")}
              </p>
            </div>
            {/* Logout button */}
            <button
              onClick={handleLogout}
              title={t("Logout")}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors hover:bg-red-500/10"
            >
              <LogOut style={{ width: "15px", height: "15px", color: "var(--destructive)" }} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Header */}
        <header
          className="flex h-16 shrink-0 items-center justify-between px-8"
          style={{
            background: "var(--card)",
            borderBottom: "1px solid var(--border)",
            boxShadow: "0 1px 4px rgba(0,0,0,0.04)",
          }}
        >
          {/* Page title injected via context or left as branding */}
          <div className="flex items-center gap-3">
            <div
              className="flex items-center gap-2 rounded-xl px-4 py-2"
              style={{ background: "var(--muted)", border: "1px solid var(--border)" }}
            >
              <Search style={{ width: "15px", height: "15px", color: "var(--muted-foreground)" }} />
              <span className="text-sm" style={{ color: "var(--muted-foreground)" }}>
                {t("Search...")}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <LanguageButton />

            {/* Notification bell */}
            <button
              className="flex h-9 w-9 items-center justify-center rounded-xl transition-colors hover:bg-[var(--muted)]"
              style={{ border: "1px solid var(--border)" }}
            >
              <Bell style={{ width: "17px", height: "17px", color: "var(--muted-foreground)" }} />
            </button>

            {/* Avatar */}
            <div
              className="flex h-9 w-9 items-center justify-center rounded-full text-sm font-bold text-white"
              style={{ background: "linear-gradient(135deg, var(--primary), #a78bfa)" }}
            >
              {t("HR avatar")}
            </div>
          </div>
        </header>

        {/* Page content */}
        <main className="flex-1 overflow-auto p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
