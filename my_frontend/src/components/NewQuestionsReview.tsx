import { useEffect, useState } from "react";
import { Check, Trash2 } from "lucide-react";

import { getErrorMessage } from "../lib/apiError";
import { levelClasses } from "../lib/assessmentLabels";
import { language, t } from "../lib/i18n";
import {
  approveQuestions, deleteNewQuestion, getNewQuestions, writeQuestions,
} from "../services/questionBankService";
import type { NewQuestion } from "../types/questionBank";
import { Button } from "./ui/button";

/** The new questions of a skill with their answers; HR approves them or removes the bad ones. */
export default function NewQuestionsReview({ skillId, onChange }: { skillId: number; onChange: () => void }) {
  const [questions, setQuestions] = useState<NewQuestion[] | null>(null);
  const [arabic, setArabic] = useState(language === "ar");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getNewQuestions(skillId)
      .then(setQuestions)
      .catch((err) => setError(getErrorMessage(err, t("Could not load the questions."))));
  }, [skillId]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(getErrorMessage(err, t("The change could not be saved.")));
    } finally {
      setBusy(false);
    }
  }

  const remove = (id: number) => run(async () => {
    await deleteNewQuestion(id);
    setQuestions((current) => current?.filter((q) => q.id !== id) ?? null);
  });

  if (!questions) {
    return <p className="text-sm text-muted-foreground">{error ?? t("Loading...")}</p>;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button" size="sm" disabled={busy || questions.length === 0}
          onClick={() => run(async () => { await approveQuestions(skillId); onChange(); })}
        >
          {t("Approve all")}
        </Button>
        <Button
          type="button" size="sm" variant="outline" disabled={busy}
          onClick={() => run(async () => { await writeQuestions(skillId); onChange(); })}
        >
          {t("Write more")}
        </Button>
        <Button
          type="button" size="sm" variant="outline" disabled={busy}
          onClick={() => {
            if (window.confirm(t("Delete these questions and write new ones?"))) {
              void run(async () => { await writeQuestions(skillId, true); onChange(); });
            }
          }}
        >
          {t("Start over")}
        </Button>
        {questions.some((q) => q.arabic) && (
          <Button type="button" size="sm" variant="ghost" onClick={() => setArabic(!arabic)}>
            {arabic ? t("Show in English") : t("Show in Arabic")}
          </Button>
        )}
      </div>
      <p className="text-xs text-muted-foreground">
        {t("Delete the questions that are wrong or don't fit your work, then approve the rest. The right answer is marked. \"Write more\" fills up the deleted ones.")}
      </p>
      {error && <p className="text-sm text-destructive">{error}</p>}

      {questions.map((question) => {
        const translated = arabic && question.arabic !== null;
        return (
          <div key={question.id} dir={translated ? "rtl" : "ltr"} className="rounded-xl border bg-card p-4">
            <div className="flex items-start justify-between gap-3">
              <div className="space-y-2">
                <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${levelClasses[question.level]}`}>
                  {t(question.level)}
                </span>
                <p className="text-sm font-semibold">{translated ? question.arabic : question.text}</p>
              </div>
              <button
                type="button" disabled={busy} onClick={() => remove(question.id)}
                title={t("Delete question")} aria-label={t("Delete question")}
                className="rounded-lg p-2 text-destructive hover:bg-destructive/10"
              >
                <Trash2 className="size-4" />
              </button>
            </div>
            <ul className="mt-3 space-y-1 text-sm">
              {question.options.map((option) => (
                <li key={option.text} className={`flex gap-2 ${option.is_correct ? "font-semibold text-emerald-700 dark:text-emerald-400" : "text-muted-foreground"}`}>
                  <span className="w-4 shrink-0 pt-0.5">
                    {option.is_correct && <Check className="size-4" aria-label={t("Right answer")} />}
                  </span>
                  <span>{translated ? option.arabic ?? option.text : option.text}</span>
                </li>
              ))}
            </ul>
          </div>
        );
      })}
    </div>
  );
}
