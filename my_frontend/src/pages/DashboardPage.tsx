import { useEffect, useState } from "react";
import {
  ArrowRight, BarChart3, BriefcaseBusiness, Building2, ChevronDown, ClipboardCheck, ShieldAlert, TrendingDown, UserPlus,
  Users, type LucideIcon,
} from "lucide-react";
import { Link } from "react-router-dom";

import EmployeeSearch from "../components/EmployeeSearch";
import { useCountUp } from "../hooks/useCountUp";
import { alertText } from "../lib/criticalAlert";
import { t } from "../lib/i18n";
import { tn } from "../lib/names";
import { getCommonGaps, getCriticalAlerts } from "../services/criticalSkillService";
import { getDepartmentCount } from "../services/departmentService";
import { getEmployeeCount, getEmployees } from "../services/employeeService";
import { getPositionCount } from "../services/positionService";
import type { CommonGap, EmployeeCriticalAlerts } from "../types/criticalSkill";
import type { Employee } from "../types/employee";

const SHOWN_ALERTS = 4;

const tasks = [
  { icon: BarChart3, color: "#6c63ff", title: t("Find skill gaps"), text: t("Compare an employee with their job"), href: "/gap-analysis" },
  { icon: ClipboardCheck, color: "#047857", title: t("Test an employee"), text: t("Start a skills test or send it to them"), href: "/skill-assessments" },
  { icon: UserPlus, color: "#b45309", title: t("Add an employee"), text: t("Fill in a form or upload a CV"), href: "/employees/add" },
  { icon: BriefcaseBusiness, color: "#1d4ed8", title: t("Set up a job"), text: t("Choose which skills each job needs"), href: "/positions" },
];

function Stat({ label, value, icon: Icon, href }: { label: string; value: number | null; icon: LucideIcon; href: string }) {
  const shown = useCountUp(value ?? 0);
  return (
    <Link
      to={href}
      className="group flex flex-col gap-1 rounded-2xl bg-white/10 p-3 outline-none transition-colors hover:bg-white/18 focus-visible:ring-3 focus-visible:ring-[#a78bfa] sm:p-4"
    >
      <Icon className="size-5 text-[#c4b5fd]" />
      <span className="text-3xl font-bold leading-tight tabular-nums sm:text-4xl">{value === null ? "–" : shown}</span>
      <span className="text-xs text-white/75 sm:text-sm">{label}</span>
    </Link>
  );
}

function GapRow({ gap, employees, index }: { gap: CommonGap; employees: Map<number, Employee>; index: number }) {
  const percent = Math.round((gap.employees.length / gap.needed_by) * 100);
  return (
    <li>
      <details className="group rounded-2xl transition-colors open:bg-muted">
        <summary className="grid cursor-pointer list-none grid-cols-[1fr_auto] items-center gap-x-4 gap-y-2 rounded-2xl px-3 py-3 outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 [&::-webkit-details-marker]:hidden">
          <span className="font-semibold first-letter:uppercase">{tn(gap.skill)}</span>
          <span className="flex items-center gap-2 text-sm text-muted-foreground">
            {t("{{missing}} of {{total}} employees", { missing: gap.employees.length, total: gap.needed_by })}
            <ChevronDown className="size-4 transition-transform group-open:rotate-180" />
          </span>
          <span className="col-span-2 h-3 overflow-hidden rounded-full bg-border" aria-hidden="true">
            <span
              className="demo-bar-fill block h-full rounded-full bg-gradient-to-r from-[#6c63ff] to-[#a78bfa] rtl:bg-gradient-to-l"
              style={{ width: `${percent}%`, animationDelay: `${index * 90}ms` }}
            />
          </span>
        </summary>
        <ul className="max-h-72 overflow-y-auto px-1 pb-2">
          {gap.employees.map(({ employee_id, employee_level, required_level }) => {
            const employee = employees.get(employee_id);
            return employee && (
              <li key={employee_id}>
                <Link to={`/employees/${employee_id}`} className="grid gap-x-4 rounded-xl px-3 py-2 text-sm hover:bg-card sm:grid-cols-2">
                  <span className="min-w-0">
                    <span className="block font-semibold">{employee.first_name} {employee.last_name}</span>
                    <span className="block truncate text-xs text-muted-foreground">{tn(employee.position?.title)}</span>
                  </span>
                  <span className="self-center text-muted-foreground">
                    {t("Has: {{level}} · Needs: {{required}}", { level: t(employee_level ?? "None"), required: t(required_level) })}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </details>
    </li>
  );
}

export default function DashboardPage() {
  const [counts, setCounts] = useState<(number | null)[]>([null, null, null]);
  const [employees, setEmployees] = useState<Map<number, Employee>>(new Map());
  const [gaps, setGaps] = useState<CommonGap[] | null>(null);
  const [gapsFailed, setGapsFailed] = useState(false);
  const [critical, setCritical] = useState<EmployeeCriticalAlerts[]>([]);
  const [alertsFailed, setAlertsFailed] = useState(false);

  useEffect(() => {
    [getEmployeeCount, getDepartmentCount, getPositionCount].forEach((load, index) => {
      load().then((count) => setCounts((old) => old.map((value, i) => (i === index ? count : value)))).catch(console.error);
    });
    getEmployees().then((all) => setEmployees(new Map(all.map((employee) => [employee.id, employee])))).catch(console.error);
    getCommonGaps().then((all) => setGaps(all.slice(0, 6))).catch(() => setGapsFailed(true));
    getCriticalAlerts()
      .then((found) => setCritical(found.filter(({ alerts }) => alerts.some((alert) => alert.severity === "red"))))
      .catch(() => setAlertsFailed(true));
  }, []);

  return (
    <div className="mx-auto max-w-7xl space-y-8">
      {/* Not overflow-hidden: the search results open over the page */}
      <section className="relative z-10 rounded-3xl bg-[#1c1850] p-5 text-white sm:p-8">
        <div className="pointer-events-none absolute inset-0 overflow-hidden rounded-3xl">
          <span className="demo-glow start-[-12rem] top-[-16rem] bg-[#6c63ff]" />
          <span className="demo-glow end-[-10rem] bottom-[-22rem] bg-[#a855f7] [animation-delay:-7s]" />
        </div>
        <div className="relative grid items-center gap-8 xl:grid-cols-[1.2fr_1fr]">
          <div>
            <h1 className="text-3xl font-bold text-white! sm:text-4xl">{t("Welcome back 👋")}</h1>
            <p className="pt-2 pb-5 text-white/80 sm:text-lg">{t("Who do you want to look at today?")}</p>
            <EmployeeSearch large />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <Stat label={t("Employees")} value={counts[0]} icon={Users} href="/employees" />
            <Stat label={t("Departments")} value={counts[1]} icon={Building2} href="/departments" />
            <Stat label={t("Positions")} value={counts[2]} icon={BriefcaseBusiness} href="/positions" />
          </div>
        </div>
      </section>

      <section>
        <h2 className="pb-4 text-xl font-bold">{t("What do you want to do?")}</h2>
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {tasks.map(({ icon: Icon, color, title, text, href }, index) => (
            <li key={href} className="animate-in fade-in slide-in-from-bottom-4 fill-mode-both duration-500" style={{ animationDelay: `${index * 80}ms` }}>
              <Link
                to={href}
                className="group flex h-full items-center gap-4 rounded-2xl p-4 text-white outline-none transition-transform hover:-translate-y-1 focus-visible:ring-3 focus-visible:ring-ring focus-visible:ring-offset-2 xl:flex-col xl:items-start xl:p-5"
                style={{ background: color }}
              >
                <Icon className="size-8 shrink-0 xl:size-9" strokeWidth={1.75} />
                <span className="flex-1 xl:pt-6">
                  <span className="block text-lg font-bold leading-tight">{title}</span>
                  <span className="block pt-1 text-sm">{text}</span>
                </span>
                <ArrowRight className="size-5 shrink-0" />
              </Link>
            </li>
          ))}
        </ul>
      </section>

      {alertsFailed && (
        <p role="alert" className="rounded-2xl border bg-card p-5 text-sm text-destructive">
          {t("The critical skills could not be checked. Please reload the page.")}
        </p>
      )}

      <div className={`grid items-start gap-6 ${critical.length > 0 ? "xl:grid-cols-[1.5fr_1fr]" : ""}`}>
        <section className="rounded-3xl border bg-card p-4 sm:p-6">
          <div className="flex items-start gap-3 px-3 pb-3">
            <TrendingDown className="mt-0.5 size-6 shrink-0 text-primary" />
            <div>
              <h2 className="text-xl font-bold">{t("Biggest skill gaps")}</h2>
              <p className="text-sm text-muted-foreground">
                {t("The skills most employees are missing for their job. Click one to see who.")}
              </p>
            </div>
          </div>
          {gaps && gaps.length > 0 ? (
            <ul className={critical.length > 0 ? "" : "grid items-start gap-x-6 lg:grid-cols-2"}>
              {gaps.map((gap, index) => <GapRow key={gap.skill} gap={gap} employees={employees} index={index} />)}
            </ul>
          ) : (
            <p className={`px-3 py-4 text-sm ${gapsFailed ? "text-destructive" : "text-muted-foreground"}`}>
              {gapsFailed
                ? t("The skill gaps could not be loaded. Please reload the page.")
                : gaps ? t("Every employee has the essential skills their job needs.") : t("Loading...")}
            </p>
          )}
        </section>

        {critical.length > 0 && (
          <section className="rounded-3xl border-2 border-red-500/30 bg-red-500/5 p-4 sm:p-6">
            <div className="flex items-start gap-3 pb-4">
              <ShieldAlert className="mt-0.5 size-6 shrink-0 text-red-600 dark:text-red-400" />
              <div>
                <h2 className="text-xl font-bold">{t("Needs attention")}</h2>
                <p className="text-sm text-muted-foreground">{t("These employees don't have a critical skill their job needs.")}</p>
              </div>
            </div>
            <ul className="space-y-2">
              {critical.slice(0, SHOWN_ALERTS).map(({ employee_id, alerts }) => {
                const employee = employees.get(employee_id);
                return employee && (
                  <li key={employee_id}>
                    <Link to={`/employees/${employee_id}`} className="block rounded-2xl border bg-card px-4 py-3 text-sm transition-colors hover:border-red-500/50">
                      <span className="font-semibold">{employee.first_name} {employee.last_name}</span>
                      <span className="text-muted-foreground"> · {tn(employee.position?.title)}</span>
                      {alerts.filter((alert) => alert.severity === "red").map((alert) => (
                        <span key={alert.skill} className="block pt-0.5 text-red-700 first-letter:uppercase dark:text-red-400">{alertText(alert)}</span>
                      ))}
                    </Link>
                  </li>
                );
              })}
            </ul>
            {critical.length > SHOWN_ALERTS && (
              <Link to="/employees" className="block pt-4 text-sm font-semibold text-primary hover:underline">
                {t("Show all {{count}}", { count: critical.length })}
              </Link>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
