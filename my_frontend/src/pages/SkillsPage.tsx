import { useCallback, useEffect, useState, type FormEvent } from "react";

import NewQuestionsReview from "../components/NewQuestionsReview";
import { Button } from "../components/ui/button";
import { getErrorMessage } from "../lib/apiError";
import { t } from "../lib/i18n";
import { loadNames, tn } from "../lib/names";
import { statusLabel, statusReason } from "../lib/questionStatus";
import { getMissingQuestions, writeQuestions } from "../services/questionBankService";
import { createSkill, getSkills } from "../services/skillService";
import type { MissingQuestions } from "../types/questionBank";
import type { Skill } from "../types/skill";

const REFRESH_MS = 15_000;

const statusClasses: Record<MissingQuestions["status"], string> = {
  waiting: "bg-muted text-muted-foreground",
  writing: "bg-blue-100 text-blue-700 dark:bg-blue-500/15 dark:text-blue-400",
  ready: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400",
  failed: "bg-red-100 text-red-700 dark:bg-red-500/15 dark:text-red-400",
  skipped: "bg-muted text-muted-foreground",
};

function SkillsPage() {
  const [missing, setMissing] = useState<MissingQuestions[] | null>(null);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [open, setOpen] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [search, setSearch] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [items, all] = await Promise.all([getMissingQuestions(), getSkills(), loadNames()]);
      setMissing(items);
      setSkills(all);
    } catch (err) {
      setError(getErrorMessage(err, t("Could not load the skills.")));
    }
  }, []);

  useEffect(() => {
    const first = setTimeout(load, 0);
    const timer = setInterval(load, REFRESH_MS);
    return () => { clearTimeout(first); clearInterval(timer); };
  }, [load]);

  async function write(skillId: number) {
    setError(null);
    try {
      await writeQuestions(skillId);
      await load();
    } catch (err) {
      setError(getErrorMessage(err, t("The change could not be saved.")));
    }
  }

  async function add(event: FormEvent) {
    event.preventDefault();
    if (!/^[\x20-\x7E]*[A-Za-z][\x20-\x7E]*$/.test(name.trim())) {
      setError(t("Write the skill name in English. The Arabic name is added automatically."));
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const skill = await createSkill(name);
      setName("");
      await writeQuestions(skill.id);
      await load();
    } catch (err) {
      setError(getErrorMessage(err, t("Failed to add skill.")));
    } finally {
      setSaving(false);
    }
  }

  const query = search.trim().toLowerCase();
  const found = skills
    .filter((s) => s.name.includes(query) || tn(s.name).includes(query))
    .sort((a, b) => tn(a.name).localeCompare(tn(b.name)));
  const missingIds = new Set(missing?.map((item) => item.skill_id));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">{t("Skills")}</h1>
        <p className="mt-0.5 text-sm text-muted-foreground">
          {t("Add skills, and check the test questions AI writes for new ones.")}
        </p>
      </div>

      {error && <p role="alert" className="rounded-xl bg-destructive/10 px-4 py-3 text-sm text-destructive">{error}</p>}

      <section data-demo-off className="rounded-2xl border bg-card p-6 shadow-sm">
        <h2 className="text-base font-semibold">{t("Add a skill")}</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {t("Use a specific name in English, like \"forklift operation\". Then add it to a position on the position page.")}
        </p>
        <form onSubmit={add} className="mt-3 flex flex-wrap gap-2">
          <input
            value={name} onChange={(event) => setName(event.target.value)} maxLength={100} required
            aria-label={t("Skill name in English")} placeholder={t("Skill name in English")}
            className="min-w-0 flex-1 rounded-xl border bg-background px-3 py-2 text-sm"
          />
          <Button type="submit" disabled={saving || !name.trim()}>{saving ? t("Adding...") : t("Add Skill")}</Button>
        </form>
      </section>

      <section className="rounded-2xl border bg-card p-6 shadow-sm">
        <h2 className="text-base font-semibold">{t("Skills that can't be tested yet")}</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {t("Tests leave these skills out until they have questions that you approved.")}
        </p>
        {!missing && !error && <p className="mt-4 text-sm text-muted-foreground">{t("Loading...")}</p>}
        {missing?.length === 0 && <p className="mt-4 text-sm">{t("Every skill your positions need has test questions.")}</p>}
        <ul className="mt-4 space-y-3">
          {missing?.map((item) => (
            <li key={item.skill_id} className="rounded-xl bg-muted/50 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="flex flex-wrap items-center gap-2 text-sm font-semibold">
                    {tn(item.skill_name)}
                    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${statusClasses[item.status]}`}>
                      {statusLabel(item)}
                    </span>
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {t("Positions: {{positions}} · New questions: {{questions}}", {
                      positions: item.positions, questions: item.new_questions,
                    })}
                  </p>
                  {statusReason(item) && <p className="mt-1 text-xs text-muted-foreground">{statusReason(item)}</p>}
                </div>
                {(item.status === "failed" || item.status === "skipped" || item.reason === "quota" || item.reason === "busy" || item.reason === "error") && (
                  <Button type="button" size="sm" variant="outline" onClick={() => write(item.skill_id)}>
                    {item.status === "skipped" ? t("Write anyway") : t("Try again")}
                  </Button>
                )}
                {item.status === "ready" && (
                  <Button type="button" size="sm" onClick={() => setOpen(open === item.skill_id ? null : item.skill_id)}>
                    {open === item.skill_id ? t("Close") : t("Check questions")}
                  </Button>
                )}
              </div>
              {open === item.skill_id && item.status === "ready" && (
                <div className="mt-4 border-t pt-4">
                  <NewQuestionsReview skillId={item.skill_id} onChange={() => { setOpen(null); void load(); }} />
                </div>
              )}
            </li>
          ))}
        </ul>
      </section>

      <section className="rounded-2xl border bg-card p-6 shadow-sm">
        <h2 className="text-base font-semibold">{t("All skills ({{total}})", { total: skills.length })}</h2>
        <input
          value={search} onChange={(event) => setSearch(event.target.value)}
          aria-label={t("Search skills")} placeholder={t("Search skills")}
          className="mt-3 w-full rounded-xl border bg-background px-3 py-2 text-sm"
        />
        <ul className="mt-3 flex max-h-96 flex-wrap gap-2 overflow-y-auto">
          {found.map((skill) => (
            <li key={skill.id} className="rounded-full bg-muted px-3 py-1 text-xs">
              {tn(skill.name)}{missingIds.has(skill.id) && " ⏳"}
            </li>
          ))}
        </ul>
        {skills.length > 0 && found.length === 0 && <p className="mt-3 text-sm text-muted-foreground">{t("No skills found.")}</p>}
      </section>
    </div>
  );
}

export default SkillsPage;
