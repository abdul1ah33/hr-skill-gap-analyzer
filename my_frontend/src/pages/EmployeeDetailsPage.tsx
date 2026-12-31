import { useEffect, useState } from "react";
import { locale, t } from "../lib/i18n";
import { tn } from "../lib/names";
import { getErrorMessage } from "../lib/apiError";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { getEmployeeById, deleteEmployee } from "../services/employeeService";
import type { Employee } from "../types/employee";
import { Button } from "../components/ui/button";

import {
  addEmployeeSkill,
  updateEmployeeSkill,
  deleteEmployeeSkill,
} from "../services/employeeSkillService";

import { getSkills } from "../services/skillService";
import type { Skill } from "../types/employee";
import type { SkillLevel } from "../types/employeeSkills";

import EmployeeAccountCard from "../components/EmployeeAccountCard";
import NotConfirmedBadge from "../components/NotConfirmedBadge";
import EmployeeAssessmentsCard from "../components/assessment/EmployeeAssessmentsCard";

import {
  ArrowLeft,
  BadgeCheck,
  BarChart3,
  Pencil,
  Plus,
  Trash2,
  GraduationCap,
  Award,
  Sparkles,
  Mail,
  Phone,
  Building2,
  BriefcaseBusiness,
} from "lucide-react";

const levelBadgeClasses: Record<string, string> = {
  Beginner: "bg-sky-100 text-sky-700 dark:bg-sky-500/15 dark:text-sky-400",
  Intermediate: "bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-400",
  Advanced: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400",
};

function EmployeeDetailsPage() {
  const { id } = useParams();
  // Set after a resume import whose comparison with the position failed
  const skillsNotChecked = Boolean(useLocation().state?.skillsNotChecked);
  const navigate = useNavigate();

  const [employee, setEmployee] = useState<Employee | null>(null);

  // for add skill to employee form
  const [skills, setSkills] = useState<Skill[]>([]);
  const [showAddSkill, setShowAddSkill] = useState(false);
  const [selectedSkillId, setSelectedSkillId] = useState("");
  const [selectedLevel, setSelectedLevel] = useState<SkillLevel>("Beginner");
  const [addingSkill, setAddingSkill] = useState(false);

  // for editing skill
  const [editingSkillId, setEditingSkillId] = useState<number | null>(null);
  const [editingLevel, setEditingLevel] = useState<SkillLevel>("Beginner");

  useEffect(() => {
    if (!id) {
      return;
    }

    getEmployeeById(Number(id))
      .then(setEmployee)
      .catch((error) => {
        console.error(error);
      });
  }, [id]);

  useEffect(() => {
    getSkills()
      .then(setSkills)
      .catch((error) => {
        console.error("Failed to load skills:", error);
      });
  }, []);

  async function handleDeleteEmployee() {
    if (!employee) return;

    const confirmed = window.confirm(
      t(
        "Are you sure you want to delete {{name}}? Their login, skills and test results are deleted too. This action cannot be undone.",
        { name: `${employee.first_name} ${employee.last_name}` }
      )
    );
    if (!confirmed) return;

    try {
      await deleteEmployee(employee.id);
      navigate("/employees");
    } catch (error) {
      alert(getErrorMessage(error, t("Failed to delete employee.")));
    }
  }

  async function handleAddSkill() {
    if (!employee || !selectedSkillId) {
      return;
    }

    try {
      setAddingSkill(true);

      const newEmployeeSkill = await addEmployeeSkill(employee.id, {
        skill_id: Number(selectedSkillId),
        level: selectedLevel,
      });

      setEmployee({
        ...employee,
        employee_skills: [...employee.employee_skills, newEmployeeSkill],
      });

      setSelectedSkillId("");
      setSelectedLevel("Beginner");
      setShowAddSkill(false);
    } catch (error) {
      console.error("Failed to add employee skill:", error);
    } finally {
      setAddingSkill(false);
    }
  }

  async function handleUpdateSkill(skillId: number, level: SkillLevel = editingLevel) {
    if (!employee) {
      return;
    }

    try {
      const updatedSkill = await updateEmployeeSkill(employee.id, skillId, {
        level,
      });

      setEmployee({
        ...employee,
        employee_skills: employee.employee_skills.map((employeeSkill) =>
          employeeSkill.skill.id === skillId ? updatedSkill : employeeSkill
        ),
      });

      setEditingSkillId(null);
    } catch (error) {
      console.error("Failed to update employee skill:", error);
    }
  }

  async function handleDeleteSkill(skillId: number) {
    if (!employee) {
      return;
    }

    try {
      await deleteEmployeeSkill(employee.id, skillId);

      setEmployee({
        ...employee,
        employee_skills: employee.employee_skills.filter(
          (employeeSkill) => employeeSkill.skill.id !== skillId
        ),
      });
    } catch (error) {
      console.error("Failed to delete employee skill:", error);
    }
  }

  if (!employee) {
    return (
      <div className="flex items-center justify-center py-24">
        <div className="text-sm" style={{ color: "var(--muted-foreground)" }}>{t("Loading...")}</div>
      </div>
    );
  }

  const initials = `${employee.first_name[0]}${employee.last_name[0]}`;

  return (
    <div className="space-y-6">
      {skillsNotChecked && (
        <p role="alert" className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-foreground">
          {t("The employee was imported, but the resume could not be compared with the position's required skills. Please check the skills below and add any that are missing before running a gap analysis.")}
        </p>
      )}
      {/* Back button */}
      <Link
        to="/employees"
        className="inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition-all hover:opacity-80"
        style={{
          background: "var(--accent)",
          color: "var(--primary)",
          border: "1px solid var(--accent)",
        }}
      >
        <ArrowLeft style={{ width: "15px", height: "15px" }} />
        {t("Back to Employees")}
      </Link>

      {/* Profile header card */}
      <div
        className="rounded-2xl p-6"
        style={{
          background: "var(--card)",
          border: "1px solid var(--border)",
          boxShadow: "0 2px 12px rgba(0,0,0,0.05)",
        }}
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-center gap-4">
            <div
              className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl text-xl font-bold text-white"
              style={{ background: "linear-gradient(135deg, #6c63ff, #a78bfa)" }}
            >
              {initials}
            </div>
            <div>
              <h1 className="text-xl font-bold" style={{ color: "var(--foreground)" }}>
                {employee.first_name} {employee.last_name}
              </h1>
              <p className="mt-0.5 text-sm font-mono" style={{ color: "var(--muted-foreground)" }}>
                {employee.employee_number}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link to={`/gap-analysis/${employee.id}`}>
              <Button
                className="flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold text-white shadow-md hover:opacity-90"
                style={{ background: "linear-gradient(135deg, #f59e0b, #fbbf24)", border: "none" }}
              >
                <BarChart3 style={{ width: "14px", height: "14px" }} />
                {t("Gap Analysis")}
              </Button>
            </Link>

            <Link to={`/employees/${employee.id}/edit`} data-demo-off>
              <Button
                className="flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold text-white shadow-md hover:opacity-90"
                style={{ background: "linear-gradient(135deg, #6c63ff, #a78bfa)", border: "none" }}
              >
                <Pencil style={{ width: "14px", height: "14px" }} />
                {t("Edit Employee")}
              </Button>
            </Link>

            <Button
              type="button"
              onClick={handleDeleteEmployee}
              data-demo-off
              className="flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold text-white shadow-md hover:opacity-90"
              style={{ background: "linear-gradient(135deg, #ef4444, #f87171)", border: "none" }}
            >
              <Trash2 style={{ width: "14px", height: "14px" }} />
              {t("Delete")}
            </Button>
          </div>
        </div>

        {/* Info grid */}
        <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
          {[
            { icon: Mail, label: t("Email"), value: employee.email },
            { icon: Phone, label: t("Phone"), value: employee.phone || "—" },
            { icon: Building2, label: t("Department"), value: tn(employee.department?.name ?? employee.position?.department?.name ?? "—") },
            { icon: BriefcaseBusiness, label: t("Position"), value: employee.position ? tn(employee.position.title) : "—" },
          ].map(({ icon: Icon, label, value }) => (
            <div
              key={label}
              className="rounded-xl p-3"
              style={{ background: "var(--muted)" }}
            >
              <div className="flex items-center gap-2 mb-1">
                <Icon style={{ width: "14px", height: "14px", color: "var(--primary)" }} />
                <span className="text-xs font-medium" style={{ color: "var(--muted-foreground)" }}>
                  {label}
                </span>
              </div>
              <p className="truncate text-sm font-semibold" style={{ color: "var(--foreground)" }}>
                {value}
              </p>
            </div>
          ))}
        </div>
      </div>

      <div data-demo-off><EmployeeAccountCard key={employee.id} employee={employee} /></div>

      {/* Education */}
      <div
        className="rounded-2xl overflow-hidden"
        style={{
          background: "var(--card)",
          border: "1px solid var(--border)",
          boxShadow: "0 2px 12px rgba(0,0,0,0.05)",
        }}
      >
        <div
          className="flex items-center gap-3 px-6 py-4"
          style={{ borderBottom: "1px solid var(--border)" }}
        >
          <GraduationCap style={{ width: "18px", height: "18px", color: "var(--primary)" }} />
          <h2 className="text-base font-semibold" style={{ color: "var(--foreground)" }}>
            {t("Education")}
          </h2>
        </div>

        <div className="px-6 py-4">
          {employee.education.length === 0 ? (
            <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>{t("No education records found.")}</p>
          ) : (
            <div className="space-y-2">
              {employee.education.map((education) => (
                <div
                  key={education.id}
                  className="rounded-xl p-3"
                  style={{ background: "var(--muted)" }}
                >
                  <p className="text-sm" style={{ color: "var(--foreground)" }}>{education.description}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Certifications */}
      <div
        className="rounded-2xl overflow-hidden"
        style={{
          background: "var(--card)",
          border: "1px solid var(--border)",
          boxShadow: "0 2px 12px rgba(0,0,0,0.05)",
        }}
      >
        <div
          className="flex items-center gap-3 px-6 py-4"
          style={{ borderBottom: "1px solid var(--border)" }}
        >
          <Award style={{ width: "18px", height: "18px", color: "var(--primary)" }} />
          <h2 className="text-base font-semibold" style={{ color: "var(--foreground)" }}>
            {t("Certifications")}
          </h2>
        </div>

        <div className="px-6 py-4">
          {employee.certifications.length === 0 ? (
            <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>{t("No certifications found.")}</p>
          ) : (
            <div className="space-y-2">
              {employee.certifications.map((certification) => (
                <div
                  key={certification.id}
                  className="flex items-center gap-2 rounded-xl p-3"
                  style={{ background: "var(--muted)" }}
                >
                  <Award style={{ width: "14px", height: "14px", color: "var(--primary)", flexShrink: 0 }} />
                  <p className="text-sm font-medium" style={{ color: "var(--foreground)" }}>
                    {certification.name}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Skills */}
      <div
        className="rounded-2xl overflow-hidden"
        style={{
          background: "var(--card)",
          border: "1px solid var(--border)",
          boxShadow: "0 2px 12px rgba(0,0,0,0.05)",
        }}
      >
        <div
          className="flex flex-wrap items-center justify-between gap-3 px-6 py-4"
          style={{ borderBottom: "1px solid var(--border)" }}
        >
          <div className="flex items-center gap-3">
            <Sparkles style={{ width: "18px", height: "18px", color: "var(--primary)" }} />
            <h2 className="text-base font-semibold" style={{ color: "var(--foreground)" }}>
              {t("Skills")}
            </h2>
          </div>

          <Button
            type="button"
            onClick={() => setShowAddSkill(!showAddSkill)}
            className="flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold text-white hover:opacity-90"
            style={{ background: "linear-gradient(135deg, #6c63ff, #a78bfa)", border: "none" }}
          >
            <Plus style={{ width: "14px", height: "14px" }} />
            {showAddSkill ? t("Cancel") : t("Add Skill")}
          </Button>
        </div>

        <div className="px-6 py-4 space-y-4">
          {/* Add skill form */}
          {showAddSkill && (
            <div
              className="rounded-xl p-4 space-y-3"
              style={{ background: "var(--muted)", border: "1px solid var(--border)" }}
            >
              <h3 className="text-sm font-semibold" style={{ color: "var(--foreground)" }}>{t("Add New Skill")}</h3>
              <div className="flex flex-wrap gap-3">
                <div className="flex flex-col gap-1">
                  <label className="text-xs font-medium" style={{ color: "var(--muted-foreground)" }}>{t("Skill")}</label>
                  <select
                    value={selectedSkillId}
                    onChange={(event) => setSelectedSkillId(event.target.value)}
                    className="rounded-xl px-3 py-2 text-sm"
                    style={{ border: "1px solid var(--border)", background: "var(--card)", color: "var(--foreground)", outline: "none" }}
                  >
                    <option value="">{t("Select Skill")}</option>
                    {skills.map((skill) => (
                      <option key={skill.id} value={skill.id}>
                        {tn(skill.name)}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex flex-col gap-1">
                  <label className="text-xs font-medium" style={{ color: "var(--muted-foreground)" }}>{t("Level")}</label>
                  <select
                    value={selectedLevel}
                    onChange={(event) =>
                      setSelectedLevel(event.target.value as SkillLevel)
                    }
                    className="rounded-xl px-3 py-2 text-sm"
                    style={{ border: "1px solid var(--border)", background: "var(--card)", color: "var(--foreground)", outline: "none" }}
                  >
                    <option value="Beginner">{t("Beginner")}</option>
                    <option value="Intermediate">{t("Intermediate")}</option>
                    <option value="Advanced">{t("Advanced")}</option>
                  </select>
                </div>

                <div className="flex items-end">
                  <Button
                    type="button"
                    onClick={handleAddSkill}
                    disabled={!selectedSkillId || addingSkill}
                    className="rounded-xl px-4 py-2 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-50"
                    style={{ background: "linear-gradient(135deg, #6c63ff, #a78bfa)", border: "none" }}
                  >
                    {addingSkill ? t("Adding...") : t("Add Skill")}
                  </Button>
                </div>
              </div>
            </div>
          )}

          {/* Skills list */}
          {employee.employee_skills.length === 0 ? (
            <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>{t("No skills found.")}</p>
          ) : (
            <div className="space-y-2">
              {employee.employee_skills.map((employeeSkill) => {
                const levelClass = levelBadgeClasses[employeeSkill.level] ?? levelBadgeClasses["Beginner"];
                return (
                  <div
                    key={employeeSkill.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl px-4 py-3"
                    style={{ background: "var(--muted)" }}
                  >
                    <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
                      <p className="text-sm font-semibold" style={{ color: "var(--foreground)" }}>
                        {tn(employeeSkill.skill.name)}
                      </p>

                      {editingSkillId !== employeeSkill.id && (
                        <span
                          className={`rounded-lg px-2 py-0.5 text-xs font-medium ${levelClass}`}
                        >
                          {t(employeeSkill.level)}
                        </span>
                      )}

                      {employeeSkill.verified && (
                        <span
                          className="flex items-center gap-1 rounded-lg bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400"
                          title={employeeSkill.last_assessed_at
                          ? t("Verified by a skill test on {{date}}", { date: new Date(employeeSkill.last_assessed_at).toLocaleDateString(locale) })
                          : t("Verified by a skill test")}
                        >
                          <BadgeCheck style={{ width: "12px", height: "12px" }} />
                          {t("Verified")}
                        </span>
                      )}

                      {employeeSkill.not_confirmed && <NotConfirmedBadge />}
                    </div>

                    {editingSkillId === employeeSkill.id ? (
                      <div className="flex flex-wrap items-center gap-2">
                        <select
                          value={editingLevel}
                          onChange={(event) =>
                            setEditingLevel(event.target.value as SkillLevel)
                          }
                          className="rounded-xl px-3 py-1.5 text-sm"
                          style={{ border: "1px solid var(--border)", background: "var(--card)", color: "var(--foreground)", outline: "none" }}
                        >
                          <option value="Beginner">{t("Beginner")}</option>
                          <option value="Intermediate">{t("Intermediate")}</option>
                          <option value="Advanced">{t("Advanced")}</option>
                        </select>

                        <Button
                          type="button"
                          onClick={() => handleUpdateSkill(employeeSkill.skill.id)}
                          className="rounded-xl px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90"
                          style={{ background: "linear-gradient(135deg, #6c63ff, #a78bfa)", border: "none" }}
                        >
                          {t("Save")}
                        </Button>

                        <Button
                          type="button"
                          variant="outline"
                          onClick={() => setEditingSkillId(null)}
                          className="rounded-xl px-3 py-1.5 text-xs"
                        >
                          {t("Cancel")}
                        </Button>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2">
                        {employeeSkill.not_confirmed && (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => handleUpdateSkill(employeeSkill.skill.id, employeeSkill.level as SkillLevel)}
                            title={t("Keep the skill at this level despite the test")}
                          >
                            {t("Keep")}
                          </Button>
                        )}

                        <button
                          type="button"
                          onClick={() => {
                            setEditingSkillId(employeeSkill.id);
                            setEditingLevel(employeeSkill.level as SkillLevel);
                          }}
                          className="flex h-7 w-7 items-center justify-center rounded-lg transition-colors hover:bg-white"
                          title={t("Edit skill")}
                        >
                          <Pencil style={{ width: "13px", height: "13px", color: "var(--primary)" }} />
                        </button>

                        <button
                          type="button"
                          onClick={() => handleDeleteSkill(employeeSkill.skill.id)}
                          className="flex h-7 w-7 items-center justify-center rounded-lg transition-colors hover:bg-red-50"
                          title={t("Remove skill")}
                        >
                          <Trash2 style={{ width: "13px", height: "13px", color: "var(--destructive)" }} />
                        </button>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Skill assessments (HR) */}
      <EmployeeAssessmentsCard employeeId={employee.id} />
    </div>
  );
}

export default EmployeeDetailsPage;
