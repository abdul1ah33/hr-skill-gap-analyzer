import { type FormEvent, useRef, useState } from "react";
import { Search } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";

import { t } from "../lib/i18n";
import { tn } from "../lib/names";
import { getEmployees } from "../services/employeeService";
import type { Employee } from "../types/employee";

const SHOWN = 6;

function search(employees: Employee[], query: string) {
  const text = query.trim().toLowerCase();
  return !text ? [] : employees.filter((employee) =>
    [
      `${employee.first_name} ${employee.last_name}`,
      employee.employee_number,
      employee.position?.title ?? "",
      tn(employee.position?.title),
    ].some((value) => value.toLowerCase().includes(text)),
  ).slice(0, SHOWN);
}

/** Finds an employee by name, number or job and opens their page. */
export default function EmployeeSearch({ large = false }: { large?: boolean }) {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [employees, setEmployees] = useState<Employee[] | null>(null);
  const [failed, setFailed] = useState(false);
  // What was typed when Enter was pressed before the list had loaded
  const waiting = useRef("");

  // Again each time, so a new employee is found too
  function load() {
    setOpen(true);
    setFailed(false);
    getEmployees().then((list) => {
      setEmployees(list);
      const first = search(list, waiting.current)[0];
      waiting.current = "";
      if (first) choose(first.id);
    }).catch(() => {
      waiting.current = "";
      setFailed(true);
    });
  }

  const text = query.trim();
  const found = search(employees ?? [], query);

  function go(event: FormEvent) {
    event.preventDefault();
    if (found[0]) choose(found[0].id);
    else if (!employees) {
      waiting.current = query;
      if (failed) load();
    }
  }

  function close() {
    waiting.current = "";
    setOpen(false);
  }

  function choose(id: number) {
    close();
    setQuery("");
    navigate(`/employees/${id}`);
  }

  return (
    <form
      role="search"
      onSubmit={go}
      onBlur={(event) => !event.currentTarget.contains(event.relatedTarget) && close()}
      onKeyDown={(event) => event.key === "Escape" && close()}
      className={`relative w-full ${large ? "max-w-lg" : "max-w-xs"}`}
    >
      <Search className={`pointer-events-none absolute start-3.5 top-1/2 -translate-y-1/2 text-muted-foreground ${large ? "size-5" : "size-4"}`} />
      <input
        type="search"
        value={query}
        onFocus={load}
        onChange={(event) => { waiting.current = ""; setQuery(event.target.value); setOpen(true); }}
        placeholder={t("Find an employee by name or job")}
        aria-label={t("Find an employee by name or job")}
        className={`w-full rounded-xl border bg-card text-foreground outline-none placeholder:text-muted-foreground focus-visible:ring-3 focus-visible:ring-[#a78bfa]/60 ${large ? "h-13 ps-11 pe-4 text-base placeholder:text-sm sm:placeholder:text-base" : "h-9 ps-10 pe-3 text-sm"}`}
      />
      {open && text && (
        <div className="absolute inset-x-0 top-full z-40 mt-2 overflow-hidden rounded-xl border bg-popover text-popover-foreground shadow-xl">
          {found.length === 0 ? (
            <p className="px-4 py-3 text-sm text-muted-foreground">
              {failed ? t("The employees could not be loaded.") : employees ? t("No employees found.") : t("Loading...")}
            </p>
          ) : found.map((employee) => (
            <Link
              key={employee.id}
              to={`/employees/${employee.id}`}
              onClick={(event) => { event.preventDefault(); choose(employee.id); }}
              className="block px-4 py-2.5 outline-none hover:bg-accent focus:bg-accent"
            >
              <span className="block text-sm font-semibold">{employee.first_name} {employee.last_name}</span>
              <span className="block truncate text-xs text-muted-foreground">
                {employee.position ? tn(employee.position.title) : t("No position")}
              </span>
            </Link>
          ))}
        </div>
      )}
    </form>
  );
}
