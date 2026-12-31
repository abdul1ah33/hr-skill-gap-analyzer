import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { alertText } from "../lib/criticalAlert";
import { t } from "../lib/i18n";
import { tn } from "../lib/names";
import type { Employee } from "../types/employee";
import { getCriticalAlerts } from "../services/criticalSkillService";
import { getEmployees } from "../services/employeeService";
import type { CriticalAlert } from "../types/criticalSkill";

import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "../components/ui/table";

import { Plus, Search, ShieldAlert, UserCircle2 } from "lucide-react";

function EmployeesPage() {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [alerts, setAlerts] = useState<Map<number, CriticalAlert[]>>(new Map());
  const [alertsFailed, setAlertsFailed] = useState(false);

  const filteredEmployees = employees.filter((employee) => {
    const searchTerm = search.toLowerCase();
    const fullName =
      `${employee.first_name} ${employee.last_name}`.toLowerCase();
    return (
      fullName.includes(searchTerm) ||
      employee.email.toLowerCase().includes(searchTerm) ||
      employee.employee_number.toLowerCase().includes(searchTerm)
    );
  });

  useEffect(() => {
    async function loadEmployees() {
      try {
        const data = await getEmployees();
        setEmployees(data);
      } catch (error) {
        console.error("Failed to load employees:", error);
      } finally {
        setLoading(false);
      }
    }
    loadEmployees();
    getCriticalAlerts()
      .then((found) => setAlerts(new Map(found.map((row) => [row.employee_id, row.alerts]))))
      .catch(() => setAlertsFailed(true));
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <div className="text-sm" style={{ color: "var(--muted-foreground)" }}>{t("Loading employees...")}</div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: "var(--foreground)" }}>
            {t("Employees")}
          </h1>
          <p className="mt-0.5 text-sm" style={{ color: "var(--muted-foreground)" }}>
            {t("{{count}} employees in total", { count: employees.length })}
          </p>
        </div>

        <Link to="/employees/add">
          <Button
            className="flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold text-white shadow-md transition-all hover:opacity-90"
            style={{ background: "linear-gradient(135deg, #6c63ff, #a78bfa)", border: "none" }}
          >
            <Plus style={{ width: "16px", height: "16px" }} />
            {t("Add Employee")}
          </Button>
        </Link>
      </div>

      {alertsFailed && (
        <p role="alert" className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-800 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-300">
          {t("The critical skills could not be checked. Please reload the page.")}
        </p>
      )}

      {/* Table card */}
      <div
        className="overflow-hidden rounded-2xl"
        style={{
          background: "var(--card)",
          border: "1px solid var(--border)",
          boxShadow: "0 2px 12px rgba(0,0,0,0.05)",
        }}
      >
        {/* Card toolbar */}
        <div
          className="flex items-center gap-3 px-6 py-4"
          style={{ borderBottom: "1px solid var(--border)" }}
        >
          <div
            className="flex flex-1 items-center gap-2 rounded-xl px-4 py-2"
            style={{ background: "var(--muted)", border: "1px solid var(--border)", maxWidth: "320px" }}
          >
            <Search style={{ width: "15px", height: "15px", color: "var(--muted-foreground)", flexShrink: 0 }} />
            <Input
              placeholder={t("Search employees...")}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              className="border-0 bg-transparent p-0 text-sm shadow-none outline-none focus-visible:ring-0"
              style={{ color: "var(--foreground)" }}
            />
          </div>
        </div>

        <Table>
          <TableHeader>
            <TableRow style={{ borderBottom: "1px solid var(--border)", background: "var(--muted)" }}>
              <TableHead className="hidden px-6 py-3 text-xs font-semibold uppercase tracking-wide md:table-cell" style={{ color: "var(--muted-foreground)" }}>
                {t("Employee #")}
              </TableHead>
              <TableHead className="px-6 py-3 text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--muted-foreground)" }}>
                {t("Name")}
              </TableHead>
              <TableHead className="hidden px-6 py-3 text-xs font-semibold uppercase tracking-wide xl:table-cell" style={{ color: "var(--muted-foreground)" }}>
                {t("Email")}
              </TableHead>
              <TableHead className="hidden px-6 py-3 text-xs font-semibold uppercase tracking-wide lg:table-cell" style={{ color: "var(--muted-foreground)" }}>
                {t("Department")}
              </TableHead>
              <TableHead className="hidden px-6 py-3 text-xs font-semibold uppercase tracking-wide md:table-cell" style={{ color: "var(--muted-foreground)" }}>
                {t("Position")}
              </TableHead>
            </TableRow>
          </TableHeader>

          <TableBody>
            {filteredEmployees.length === 0 ? (
              <TableRow>
                <TableCell colSpan={5} className="py-16 text-center">
                  <div className="flex flex-col items-center gap-2">
                    <UserCircle2 style={{ width: "40px", height: "40px", color: "var(--border)" }} />
                    <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>{t("No employees found.")}</p>
                  </div>
                </TableCell>
              </TableRow>
            ) : (
              filteredEmployees.map((employee) => (
                <TableRow
                  key={employee.id}
                  className="transition-colors hover:bg-[var(--muted)]"
                  style={{ borderBottom: "1px solid var(--border)" }}
                >
                  <TableCell className="hidden px-6 py-4 text-sm font-mono md:table-cell" style={{ color: "var(--muted-foreground)" }}>
                    {employee.employee_number}
                  </TableCell>

                  <TableCell className="whitespace-normal px-6 py-4">
                    <div className="flex items-center gap-2">
                    <Link
                      to={`/employees/${employee.id}`}
                      className="flex items-center gap-3 group"
                    >
                      <div
                        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold text-white"
                        style={{ background: "linear-gradient(135deg, #6c63ff, #a78bfa)" }}
                      >
                        {employee.first_name[0]}{employee.last_name[0]}
                      </div>
                      <span>
                        <span
                          className="block text-sm font-semibold group-hover:underline"
                          style={{ color: "var(--foreground)" }}
                        >
                          {employee.first_name} {employee.last_name}
                        </span>
                        {/* The other columns don't fit on a phone */}
                        <span className="block text-xs text-muted-foreground md:hidden">
                          {employee.position ? tn(employee.position.title) : "—"} · {employee.employee_number}
                        </span>
                      </span>
                    </Link>
                    <CriticalMark employeeId={employee.id} alerts={alerts.get(employee.id)} />
                    </div>
                  </TableCell>

                  <TableCell className="hidden px-6 py-4 text-sm xl:table-cell" style={{ color: "var(--muted-foreground)" }}>
                    {employee.email}
                  </TableCell>

                  <TableCell className="hidden whitespace-normal px-6 py-4 lg:table-cell">
                    {(employee.department?.name || employee.position?.department?.name) ? (
                      <span
                        className="inline-flex items-center rounded-lg px-2.5 py-1 text-xs font-medium"
                        style={{ background: "var(--accent)", color: "var(--primary)" }}
                      >
                        {tn(employee.department?.name || employee.position?.department?.name || "")}
                      </span>
                    ) : (
                      <span className="text-sm" style={{ color: "var(--muted-foreground)" }}>—</span>
                    )}
                  </TableCell>

                  <TableCell className="hidden whitespace-normal px-6 py-4 text-sm md:table-cell" style={{ color: "var(--muted-foreground)" }}>
                    {employee.position ? tn(employee.position.title) : "—"}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}

/** Leads to the full alert on the gap analysis page. */
function CriticalMark({ employeeId, alerts }: { employeeId: number; alerts?: CriticalAlert[] }) {
  if (!alerts) return null;
  const label = alerts.map(alertText).join("\n");
  return (
    <Link
      to={`/gap-analysis/${employeeId}`}
      title={label}
      aria-label={`${t("Critical skills alert")}: ${label}`}
      className={alerts.some((alert) => alert.severity === "red") ? "text-red-600 dark:text-red-400" : "text-amber-500"}
    >
      <ShieldAlert className="size-4" />
    </Link>
  );
}

export default EmployeesPage;