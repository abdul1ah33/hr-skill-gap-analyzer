import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { CheckCircle2, Clock, ShieldAlert } from "lucide-react";

import { t } from "../lib/i18n";
import { Button } from "../components/ui/button";
import { Card, CardContent, CardHeader } from "../components/ui/card";
import { useAssessmentSecurity } from "../hooks/assessment/useAssessmentSecurity";
import { useAssessmentTimer } from "../hooks/assessment/useAssessmentTimer";
import { clearAssessmentSession, getAssessmentSession, setAssessmentSession } from "../lib/auth";
import { formatClock } from "../lib/assessmentLabels";
import {
  getResult,
  openSoftSession,
  reportSoftViolation,
  saveSoftAnswer,
  sendSoftHeartbeat,
  submitSoftTest,
  toAssessmentError,
} from "../services/assessmentService";
import type { ViolationReason } from "../types/assessment";
import type { SoftStatus, SoftTest } from "../types/softSkills";

const HEARTBEAT_MS = 20_000;
const PLACES = [t("Most effective"), t("2nd"), t("3rd"), t("Least effective")];
const PROMPTS = [
  t("Tap the most effective action."),
  t("Tap the 2nd most effective action."),
  t("Tap the 3rd most effective action."),
  t("Tap the least effective action."),
];

/** Part 2 of an assessment: rank four actions for each of eight work situations. */
export default function SoftSkillsTestPage() {
  const assessmentId = Number(useParams().id);
  const navigate = useNavigate();

  const [status, setStatus] = useState<SoftStatus | null>(null);
  const [test, setTest] = useState<SoftTest | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [index, setIndex] = useState(0);
  const [order, setOrder] = useState<number[]>([]);
  const [overallDeadline, setOverallDeadline] = useState<number | null>(null);
  const [questionDeadline, setQuestionDeadline] = useState<number | null>(null);
  const [violations, setViolations] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const finished = useRef(false);

  const goToResult = useCallback(() => {
    finished.current = true;
    clearAssessmentSession(assessmentId);
    if (document.fullscreenElement) document.exitFullscreen().catch(() => undefined);
    navigate(`/assessments/${assessmentId}/result`, { replace: true });
  }, [assessmentId, navigate]);

  const handleError = useCallback(
    (err: unknown) => {
      const apiError = toAssessmentError(err);
      if (apiError.code === "ASSESSMENT_EXPIRED" || apiError.code === "ASSESSMENT_NOT_IN_PROGRESS") {
        goToResult();
      } else if (apiError.code === "ASSESSMENT_OPEN_ELSEWHERE") {
        // Back to the first screen: "Continue" works once the other device is inactive
        setTest(null);
        setError(t("This test is open on another device. Try again in {{seconds}} seconds.", { seconds: apiError.retryAfterSeconds ?? 0 }));
      } else {
        setError(apiError.message);
      }
    },
    [goToResult]
  );

  // Is part 2 waiting or running? Otherwise there is only a result to show
  useEffect(() => {
    getResult(assessmentId)
      .then((result) => {
        if (result.soft_status === "pending" || result.soft_status === "in_progress") setStatus(result.soft_status);
        else goToResult();
      })
      .catch((err) => setError(toAssessmentError(err).message));
  }, [assessmentId, goToResult]);

  const showQuestion = useCallback((data: SoftTest, next: number, overall: number) => {
    setIndex(next);
    setOrder(data.questions[next].ranking ?? []);
    setQuestionDeadline(Math.min(Date.now() + data.seconds_per_question * 1000, overall));
  }, []);

  async function start() {
    setBusy(true);
    setError(null);
    // Must be called from the click, before any await
    document.documentElement.requestFullscreen?.().catch(() => undefined);
    try {
      const session = await openSoftSession(assessmentId, getAssessmentSession(assessmentId));
      setAssessmentSession(assessmentId, session.session_token);
      const overall = Date.now() + session.test.remaining_seconds * 1000;
      const firstOpen = session.test.questions.findIndex((q) => q.ranking === null);
      setToken(session.session_token);
      setViolations(session.test.violation_count);
      setOverallDeadline(overall);
      showQuestion(session.test, firstOpen === -1 ? session.test.questions.length - 1 : firstOpen, overall);
      setStatus("in_progress");
      setTest(session.test);
    } catch (err) {
      if (document.fullscreenElement) document.exitFullscreen().catch(() => undefined);
      handleError(err);
    } finally {
      setBusy(false);
    }
  }

  const running = test !== null && token !== null;

  useEffect(() => {
    if (!running) return;
    const interval = window.setInterval(() => {
      sendSoftHeartbeat(assessmentId, token).catch(handleError);
    }, HEARTBEAT_MS);
    return () => window.clearInterval(interval);
  }, [assessmentId, running, token, handleError]);

  const submit = useCallback(async () => {
    if (!token || finished.current) return;
    setBusy(true);
    try {
      await submitSoftTest(assessmentId, token);
      goToResult();
    } catch (err) {
      setBusy(false);
      handleError(err);
    }
  }, [assessmentId, token, goToResult, handleError]);

  const goNext = useCallback(() => {
    if (!test || overallDeadline === null) return;
    if (index >= test.questions.length - 1) submit();
    else showQuestion(test, index + 1, overallDeadline);
  }, [test, overallDeadline, index, submit, showQuestion]);

  /** Save the complete ranking, then move on; a failed save keeps the question open. */
  async function next() {
    if (!test || !token) return;
    setBusy(true);
    setError(null);
    try {
      await saveSoftAnswer(assessmentId, test.questions[index].question_id, order, token);
      goNext();
    } catch (err) {
      handleError(err);
    } finally {
      setBusy(false);
    }
  }

  const { timeRemaining } = useAssessmentTimer({
    deadline: running ? questionDeadline : null,
    // A complete ranking still counts when the time runs out
    onExpire: () => (order.length === 4 ? next() : goNext()),
  });
  const { timeRemaining: overallRemaining } = useAssessmentTimer({
    deadline: running ? overallDeadline : null,
    onExpire: submit,
  });

  const handleViolation = useCallback(
    (reason: ViolationReason) => {
      if (!token || finished.current) return;
      reportSoftViolation(assessmentId, reason, token)
        .then((result) => {
          setViolations(result.violation_count);
          if (result.terminated) goToResult();
        })
        .catch(handleError);
    },
    [assessmentId, token, goToResult, handleError]
  );
  useAssessmentSecurity({ enabled: running, onViolation: handleViolation });

  function toggle(optionId: number) {
    setOrder((current) =>
      current.includes(optionId) ? current.filter((id) => id !== optionId) : [...current, optionId]
    );
  }

  // ─── Before it starts ─────────────────────────────────────────────────────
  if (!test) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background px-4 py-10">
        <Card className="w-full max-w-xl">
          <CardContent className="space-y-5 p-8">
            {status ? (
              <>
                <div className="flex items-center gap-2 text-sm font-medium text-emerald-700 dark:text-emerald-400">
                  <CheckCircle2 className="size-4" /> {t("Part 1 is finished and saved")}
                </div>
                <div>
                  <h1 className="text-2xl font-bold tracking-tight">{t("Part 2: Soft skills")}</h1>
                  <p className="mt-2 text-sm text-muted-foreground">
                    {t("8 short work situations, about 20 minutes. Each has four possible actions. Put them in order, from the most effective to the least effective.")}
                  </p>
                </div>
                <ul className="list-disc space-y-2 ps-5 text-sm text-muted-foreground">
                  <li>{t("Judge what works best in the situation, not what you would usually do.")}</li>
                  <li>{t("Tap the actions in order. Tap one again to take it out.")}</li>
                  <li>{t("You have 2.5 minutes for each situation and can't go back.")}</li>
                  <li>{t("The rules are the same as in part 1: stay in fullscreen and on this tab.")}</li>
                </ul>
                {error && <p className="text-sm text-destructive">{error}</p>}
                <div className="flex flex-wrap justify-end gap-2">
                  {status === "pending" && (
                    <Button variant="outline" size="lg" onClick={goToResult}>{t("Do it later")}</Button>
                  )}
                  <Button size="lg" disabled={busy} onClick={start}>
                    {busy ? t("Opening...") : status === "pending" ? t("Start part 2") : t("Continue part 2")}
                  </Button>
                </div>
              </>
            ) : (
              <p className="text-sm text-muted-foreground">{error ?? t("Loading...")}</p>
            )}
          </CardContent>
        </Card>
      </div>
    );
  }

  // ─── A situation ──────────────────────────────────────────────────────────
  const question = test.questions[index];
  const isLast = index === test.questions.length - 1;
  const shownTime = Math.min(timeRemaining, test.seconds_per_question);

  return (
    <div className="min-h-screen select-none bg-background px-4 py-6 sm:px-6 sm:py-8">
      <div className="mx-auto max-w-3xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm text-muted-foreground">
              {t("Part 2: Soft skills")}{test.administered_by === "hr_on_behalf" ? ` · ${t("run by HR")}` : ""}
            </p>
            <h1 className="text-xl font-bold tracking-tight">{t("Situation {{number}} of {{total}}", { number: index + 1, total: test.questions.length })}</h1>
          </div>
          <div className="flex items-center gap-5 text-sm text-muted-foreground">
            <span className={`flex items-center gap-2 text-lg font-bold tabular-nums ${shownTime <= 20 ? "text-destructive" : "text-foreground"}`}>
              <Clock className="size-5" /> {formatClock(shownTime)}
            </span>
            <span className="tabular-nums">{t("Total {{time}}", { time: formatClock(overallRemaining) })}</span>
          </div>
        </div>

        <div className="h-2 overflow-hidden rounded-full bg-muted">
          <div className="h-full bg-primary transition-all" style={{ width: `${((index + 1) / test.questions.length) * 100}%` }} />
        </div>

        {violations > 0 && (
          <div className="flex items-center gap-3 rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm">
            <ShieldAlert className="size-5 shrink-0 text-destructive" />
            {t("Violation {{number}} of {{limit}}. Leaving the test again may end it.", { number: violations, limit: test.max_violations })}
          </div>
        )}

        <Card>
          <CardHeader>
            <p dir="auto" className="text-base leading-relaxed">{question.scenario}</p>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm font-semibold">
              {order.length === 4
                ? t("Check your order, then continue.")
                : PROMPTS[order.length]}
            </p>

            <div className="space-y-3">
              {question.options.map((option) => {
                const place = order.indexOf(option.id);
                const ranked = place !== -1;
                return (
                  <button
                    key={option.id}
                    type="button"
                    aria-pressed={ranked}
                    disabled={busy}
                    onClick={() => toggle(option.id)}
                    className={`flex w-full items-center gap-4 rounded-xl border p-4 text-start transition hover:bg-muted/50 ${ranked ? "border-primary bg-primary/5" : ""}`}
                  >
                    <span className={`flex size-8 shrink-0 items-center justify-center rounded-full border text-sm font-bold ${ranked ? "border-primary bg-primary text-primary-foreground" : "text-muted-foreground"}`}>
                      {ranked ? place + 1 : ""}
                    </span>
                    <span className="flex-1 text-sm leading-relaxed">
                      <span dir="auto" className="block text-start">{option.text}</span>
                      {ranked && <span className="mt-1 block text-xs font-semibold text-primary">{PLACES[place]}</span>}
                    </span>
                  </button>
                );
              })}
            </div>

            {error && <p className="text-sm text-destructive">{error}</p>}

            <div className="flex items-center justify-between gap-3 pt-2">
              <Button variant="ghost" disabled={order.length === 0 || busy} onClick={() => setOrder([])}>{t("Clear order")}</Button>
              <Button size="lg" disabled={order.length < 4 || busy} onClick={next}>
                {busy ? t("Saving...") : isLast ? t("Finish") : t("Next situation")}
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
