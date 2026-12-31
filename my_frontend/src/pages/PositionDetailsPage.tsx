import { useEffect, useState } from "react";
import { t } from "../lib/i18n";
import { tn } from "../lib/names";
import { getErrorMessage } from "../lib/apiError";
import type { CSSProperties } from "react";
import { Link, useParams } from "react-router-dom";
import { getPositionById } from "../services/positionService";
import {
  getPositionSkills,
  generatePositionSkills,
  addPositionSkill,
  updatePositionSkill,
  deletePositionSkill,
} from "../services/positionSkillService";
import { getSkills } from "../services/skillService";

import type { Position } from "../types/position";
import type { Skill } from "../types/employee";
import type { PositionSkill, SkillLevel } from "../types/positionSkill";

import { getMissingQuestions } from "../services/questionBankService";
import type { MissingQuestions } from "../types/questionBank";
import PositionSoftSkillsCard from "../components/PositionSoftSkillsCard";
import { Button } from "../components/ui/button";
import {
  ArrowLeft,
  BriefcaseBusiness,
  Building2,
  Pencil,
  Plus,
  ShieldAlert,
  Sparkles,
  Trash2,
  Wand2,
} from "lucide-react";

const levelColors: Record<string, { className?: string; style?: CSSProperties }> = {
  Beginner: { className: "bg-sky-100 text-sky-700 dark:bg-sky-500/15 dark:text-sky-400" },
  Intermediate: { className: "bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-400" },
  Advanced: { className: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400" },
};

const priorityColors: Record<"essential" | "optional", { className?: string; style?: CSSProperties }> = {
  essential: { className: "bg-pink-100 text-pink-700 dark:bg-pink-500/15 dark:text-pink-400" },
  optional: { className: "bg-muted text-muted-foreground" },
};

function PositionDetailsPage() {
  const { id } = useParams();

  const [position, setPosition] = useState<Position | null>(null);
  const [positionSkills, setPositionSkills] = useState<PositionSkill[]>([]);
  const [allSkills, setAllSkills] = useState<Skill[]>([]);
  const [missing, setMissing] = useState<MissingQuestions[]>([]);
  const [loading, setLoading] = useState(true);

  // Add skill form
  const [showAddSkill, setShowAddSkill] = useState(false);
  const [selectedSkillId, setSelectedSkillId] = useState("");
  const [selectedLevel, setSelectedLevel] = useState<SkillLevel>("Beginner");
  const [selectedEssential, setSelectedEssential] = useState(true);
  const [addingSkill, setAddingSkill] = useState(false);

  // Inline edit
  const [editingPsId, setEditingPsId] = useState<number | null>(null);
  const [editingLevel, setEditingLevel] = useState<SkillLevel>("Beginner");
  const [editingEssential, setEditingEssential] = useState(true);

  // AI generate
  const [generating, setGenerating] = useState(false);
  const [generateError, setGenerateError] = useState<string | null>(null);

  async function loadSkills() {
    if (!id) return;
    const skills = await getPositionSkills(Number(id));
    setPositionSkills(skills);
  }

  // After every change of the skills: which of them can't be tested yet
  useEffect(() => {
    getMissingQuestions().then(setMissing).catch(() => setMissing([]));
  }, [positionSkills]);

  useEffect(() => {
    if (!id) return;

    Promise.all([
      getPositionById(Number(id)),
      getPositionSkills(Number(id)),
      getSkills(),
    ])
      .then(([pos, skills, allSk]) => {
        setPosition(pos);
        setPositionSkills(skills);
        setAllSkills(allSk);
      })
      .catch((err) => console.error("Failed to load:", err))
      .finally(() => setLoading(false));
  }, [id]);

  async function handleGenerate() {
    if (!id) return;
    try {
      setGenerating(true);
      setGenerateError(null);
      await generatePositionSkills(Number(id));
      await loadSkills();
    } catch (error) {
      const msg = getErrorMessage(error, t("Failed to generate skills."));
      setGenerateError(msg);
    } finally {
      setGenerating(false);
    }
  }

  async function handleAddSkill() {
    if (!id || !selectedSkillId) return;

    try {
      setAddingSkill(true);
      const newSkill = await addPositionSkill(Number(id), {
        skill_id: Number(selectedSkillId),
        required_skill_level: selectedLevel,
        is_essential: selectedEssential,
      });
      setPositionSkills((prev) => [...prev, newSkill]);
      setSelectedSkillId("");
      setSelectedLevel("Beginner");
      setSelectedEssential(true);
      setShowAddSkill(false);
    } catch (error) {
      const msg = getErrorMessage(error, t("Failed to add skill."));
      alert(msg);
    } finally {
      setAddingSkill(false);
    }
  }

  async function handleToggleCritical(ps: PositionSkill) {
    if (!id) return;
    try {
      const updated = await updatePositionSkill(Number(id), ps.id, { is_critical: !ps.is_critical });
      setPositionSkills((prev) => prev.map((row) => (row.id === ps.id ? updated : row)));
    } catch (error) {
      alert(getErrorMessage(error, t("Failed to update skill.")));
    }
  }

  async function handleUpdateSkill(psId: number) {
    if (!id) return;
    try {
      const updated = await updatePositionSkill(Number(id), psId, {
        required_skill_level: editingLevel,
        is_essential: editingEssential,
      });
      setPositionSkills((prev) =>
        prev.map((ps) => (ps.id === psId ? updated : ps))
      );
      setEditingPsId(null);
    } catch (error) {
      alert(getErrorMessage(error, t("Failed to update skill.")));
    }
  }

  async function handleDeleteSkill(psId: number) {
    if (!id) return;
    try {
      await deletePositionSkill(Number(id), psId);
      setPositionSkills((prev) => prev.filter((ps) => ps.id !== psId));
    } catch (error) {
      console.error("Failed to delete skill:", error);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <div className="text-sm" style={{ color: "var(--muted-foreground)" }}>
          {t("Loading...")}
        </div>
      </div>
    );
  }

  if (!position) {
    return (
      <div className="flex items-center justify-center py-24">
        <div className="text-sm" style={{ color: "var(--muted-foreground)" }}>
          {t("Position not found.")}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Back button */}
      <Link
        to="/positions"
        className="inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition-all hover:opacity-80"
        style={{
          background: "var(--accent)",
          color: "var(--primary)",
          border: "1px solid var(--accent)",
        }}
      >
        <ArrowLeft style={{ width: "15px", height: "15px" }} />
        {t("Back to Positions")}
      </Link>

      {/* Position header card */}
      <div
        className="rounded-2xl p-6"
        style={{
          background: "var(--card)",
          border: "1px solid var(--border)",
          boxShadow: "0 2px 12px rgba(0,0,0,0.05)",
        }}
      >
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-4">
            <div
              className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl text-white"
              style={{ background: "linear-gradient(135deg, #6c63ff, #a78bfa)" }}
            >
              <BriefcaseBusiness style={{ width: "28px", height: "28px" }} />
            </div>
            <div>
              <h1 className="text-xl font-bold" style={{ color: "var(--foreground)" }}>
                {tn(position.title)}
              </h1>
              <p className="mt-0.5 text-sm" style={{ color: "var(--muted-foreground)" }}>
                {t("Position #{{id}}", { id: position.id })}
              </p>
            </div>
          </div>
        </div>

        {/* Info grid */}
        <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3">
          {[
            {
              icon: Building2,
              label: t("Department"),
              value: position.department ? tn(position.department.name) : "—",
            },
            {
              icon: BriefcaseBusiness,
              label: t("Position ID"),
              value: `#${position.id}`,
            },
            {
              icon: Sparkles,
              label: t("Required Skills"),
              value: t("{{count}} skills", { count: positionSkills.length }),
            },
          ].map(({ icon: Icon, label, value }) => (
            <div
              key={label}
              className="rounded-xl p-3"
              style={{ background: "var(--muted)" }}
            >
              <div className="flex items-center gap-2 mb-1">
                <Icon
                  style={{ width: "14px", height: "14px", color: "var(--primary)" }}
                />
                <span
                  className="text-xs font-medium"
                  style={{ color: "var(--muted-foreground)" }}
                >
                  {label}
                </span>
              </div>
              <p
                className="truncate text-sm font-semibold"
                style={{ color: "var(--foreground)" }}
              >
                {value}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Position Skills */}
      <div
        className="rounded-2xl overflow-hidden"
        style={{
          background: "var(--card)",
          border: "1px solid var(--border)",
          boxShadow: "0 2px 12px rgba(0,0,0,0.05)",
        }}
      >
        {/* Section header */}
        <div
          className="flex flex-wrap items-center justify-between gap-3 px-6 py-4"
          style={{ borderBottom: "1px solid var(--border)" }}
        >
          <div className="flex items-center gap-3">
            <Sparkles
              style={{ width: "18px", height: "18px", color: "var(--primary)" }}
            />
            <h2
              className="text-base font-semibold"
              style={{ color: "var(--foreground)" }}
            >
              {t("Required Skills")}
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* AI Generate button */}
            <Button
              type="button"
              onClick={handleGenerate}
              data-demo-off
              disabled={generating}
              className="flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-50"
              style={{
                background: "linear-gradient(135deg, #f59e0b, #fbbf24)",
                border: "none",
              }}
            >
              <Wand2 style={{ width: "14px", height: "14px" }} />
              {generating ? t("Generating...") : t("Generate (AI)")}
            </Button>

            {/* Add Skill button */}
            <Button
              type="button"
              onClick={() => setShowAddSkill(!showAddSkill)}
              data-demo-off
              className="flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold text-white hover:opacity-90"
              style={{
                background: "linear-gradient(135deg, #6c63ff, #a78bfa)",
                border: "none",
              }}
            >
              <Plus style={{ width: "14px", height: "14px" }} />
              {showAddSkill ? t("Cancel") : t("Add Skill")}
            </Button>
          </div>
        </div>

        <div className="px-6 py-4 space-y-4">
          {/* Generate error */}
          {generateError && (
            <div className="rounded-xl px-4 py-3 text-sm bg-red-50 text-red-700 border border-red-200 dark:bg-red-500/10 dark:text-red-400 dark:border-red-500/30">
              {generateError}
            </div>
          )}

          {/* Add skill form */}
          {showAddSkill && (
            <div
              className="rounded-xl p-4 space-y-3"
              style={{ background: "var(--muted)", border: "1px solid var(--border)" }}
            >
              <h3
                className="text-sm font-semibold"
                style={{ color: "var(--foreground)" }}
              >
                {t("Add New Skill Requirement")}
              </h3>
              <div className="flex flex-wrap gap-3">
                {/* Skill select */}
                <div className="flex flex-col gap-1">
                  <label
                    className="text-xs font-medium"
                    style={{ color: "var(--muted-foreground)" }}
                  >
                    {t("Skill")}
                  </label>
                  <select
                    value={selectedSkillId}
                    onChange={(e) => setSelectedSkillId(e.target.value)}
                    className="rounded-xl px-3 py-2 text-sm"
                    style={{
                      border: "1px solid var(--border)",
                      background: "var(--card)",
                      color: "var(--foreground)",
                      outline: "none",
                    }}
                  >
                    <option value="">{t("Select Skill")}</option>
                    {allSkills
                      .filter(
                        (s) =>
                          !positionSkills.some((ps) => ps.skill_id === s.id)
                      )
                      .map((skill) => (
                        <option key={skill.id} value={skill.id}>
                          {tn(skill.name)}
                        </option>
                      ))}
                  </select>
                </div>

                {/* Level select */}
                <div className="flex flex-col gap-1">
                  <label
                    className="text-xs font-medium"
                    style={{ color: "var(--muted-foreground)" }}
                  >
                    {t("Required Level")}
                  </label>
                  <select
                    value={selectedLevel}
                    onChange={(e) =>
                      setSelectedLevel(e.target.value as SkillLevel)
                    }
                    className="rounded-xl px-3 py-2 text-sm"
                    style={{
                      border: "1px solid var(--border)",
                      background: "var(--card)",
                      color: "var(--foreground)",
                      outline: "none",
                    }}
                  >
                    <option value="Beginner">{t("Beginner")}</option>
                    <option value="Intermediate">{t("Intermediate")}</option>
                    <option value="Advanced">{t("Advanced")}</option>
                  </select>
                </div>

                {/* Priority select */}
                <div className="flex flex-col gap-1">
                  <label
                    className="text-xs font-medium"
                    style={{ color: "var(--muted-foreground)" }}
                  >
                    {t("Priority")}
                  </label>
                  <select
                    value={selectedEssential ? "essential" : "optional"}
                    onChange={(e) =>
                      setSelectedEssential(e.target.value === "essential")
                    }
                    className="rounded-xl px-3 py-2 text-sm"
                    style={{
                      border: "1px solid var(--border)",
                      background: "var(--card)",
                      color: "var(--foreground)",
                      outline: "none",
                    }}
                  >
                    <option value="essential">{t("Essential")}</option>
                    <option value="optional">{t("Optional")}</option>
                  </select>
                </div>

                <div className="flex items-end">
                  <Button
                    type="button"
                    onClick={handleAddSkill}
                    disabled={!selectedSkillId || addingSkill}
                    className="rounded-xl px-4 py-2 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-50"
                    style={{
                      background:
                        "linear-gradient(135deg, #6c63ff, #a78bfa)",
                      border: "none",
                    }}
                  >
                    {addingSkill ? t("Adding...") : t("Add Skill")}
                  </Button>
                </div>
              </div>
            </div>
          )}

          {/* Skills list */}
          {positionSkills.length > 0 && (
            <p className="text-sm text-muted-foreground">
              {t("Mark a skill as Critical if someone without it should not do this job unsupervised, for example safety procedures. Employees who don't have it at the required level get a red alert. The score doesn't change.")}
            </p>
          )}
          {positionSkills.length === 0 ? (
            <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>
              {t("No skills defined yet. Use \"Generate (AI)\" to generate them or \"Add Skill\" to add them yourself.")}
            </p>
          ) : (
            <div className="space-y-2">
              {positionSkills.map((ps) => {
                const levelStyle =
                  levelColors[ps.required_skill_level] ??
                  levelColors["Beginner"];
                const priorityStyle = ps.is_essential
                  ? priorityColors.essential
                  : priorityColors.optional;

                return (
                  <div
                    key={ps.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl px-4 py-3"
                    style={{ background: "var(--muted)" }}
                  >
                    <div className="flex items-center gap-3 flex-wrap">
                      <p
                        className="text-sm font-semibold"
                        style={{ color: "var(--foreground)" }}
                      >
                        {tn(ps.skill.name)}
                      </p>

                      {editingPsId !== ps.id && (
                        <>
                          <span
                            className={`rounded-lg px-2 py-0.5 text-xs font-medium ${levelStyle.className ?? ""}`}
                            style={levelStyle.style}
                          >
                            {t(ps.required_skill_level)}
                          </span>
                          <span
                            className={`rounded-lg px-2 py-0.5 text-xs font-medium ${priorityStyle.className ?? ""}`}
                            style={priorityStyle.style}
                          >
                            {ps.is_essential ? t("Essential") : t("Optional")}
                          </span>
                          {missing.some((item) => item.skill_id === ps.skill_id) && (
                            <Link
                              to="/skills"
                              className="rounded-lg bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800 underline dark:bg-amber-500/15 dark:text-amber-400"
                            >
                              {t("No test questions yet")}
                            </Link>
                          )}
                        </>
                      )}
                    </div>

                    {editingPsId === ps.id ? (
                      <div className="flex items-center gap-2 flex-wrap">
                        {/* Level */}
                        <select
                          value={editingLevel}
                          onChange={(e) =>
                            setEditingLevel(e.target.value as SkillLevel)
                          }
                          className="rounded-xl px-3 py-1.5 text-sm"
                          style={{
                            border: "1px solid var(--border)",
                            background: "var(--card)",
                            color: "var(--foreground)",
                            outline: "none",
                          }}
                        >
                          <option value="Beginner">{t("Beginner")}</option>
                          <option value="Intermediate">{t("Intermediate")}</option>
                          <option value="Advanced">{t("Advanced")}</option>
                        </select>

                        {/* Priority */}
                        <select
                          value={editingEssential ? "essential" : "optional"}
                          onChange={(e) =>
                            setEditingEssential(
                              e.target.value === "essential"
                            )
                          }
                          className="rounded-xl px-3 py-1.5 text-sm"
                          style={{
                            border: "1px solid var(--border)",
                            background: "var(--card)",
                            color: "var(--foreground)",
                            outline: "none",
                          }}
                        >
                          <option value="essential">{t("Essential")}</option>
                          <option value="optional" disabled={ps.is_critical}>{t("Optional")}</option>
                        </select>

                        <Button
                          type="button"
                          onClick={() => handleUpdateSkill(ps.id)}
                          className="rounded-xl px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90"
                          style={{
                            background:
                              "linear-gradient(135deg, #6c63ff, #a78bfa)",
                            border: "none",
                          }}
                        >
                          {t("Save")}
                        </Button>

                        <Button
                          type="button"
                          variant="outline"
                          onClick={() => setEditingPsId(null)}
                          className="rounded-xl px-3 py-1.5 text-xs"
                        >
                          {t("Cancel")}
                        </Button>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          role="switch"
                          aria-checked={ps.is_critical}
                          aria-label={`${t("Critical")}: ${tn(ps.skill.name)}`}
                          disabled={!ps.is_essential}
                          title={ps.is_essential ? undefined : t("Only an essential skill can be critical.")}
                          onClick={() => handleToggleCritical(ps)}
                          className={`flex items-center gap-1.5 rounded-lg border px-2 py-1 text-xs font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${
                            ps.is_critical
                              ? "border-red-600 bg-red-600 text-white hover:bg-red-700"
                              : "bg-card text-muted-foreground hover:text-foreground"
                          }`}
                        >
                          <ShieldAlert className="size-3.5" />
                          {t("Critical")}
                        </button>

                        <button
                          type="button"
                          onClick={() => {
                            setEditingPsId(ps.id);
                            setEditingLevel(ps.required_skill_level);
                            setEditingEssential(ps.is_essential);
                          }}
                          className="flex h-7 w-7 items-center justify-center rounded-lg transition-colors hover:bg-card"
                          title={t("Edit skill")}
                        >
                          <Pencil
                            style={{
                              width: "13px",
                              height: "13px",
                              color: "var(--primary)",
                            }}
                          />
                        </button>

                        <button
                          type="button"
                          onClick={() => handleDeleteSkill(ps.id)}
                          data-demo-off
                          className="flex h-7 w-7 items-center justify-center rounded-lg transition-colors hover:bg-red-50"
                          title={t("Remove skill")}
                        >
                          <Trash2
                            style={{
                              width: "13px",
                              height: "13px",
                              color: "var(--destructive)",
                            }}
                          />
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

      <PositionSoftSkillsCard positionId={position.id} />
    </div>
  );
}

export default PositionDetailsPage;
