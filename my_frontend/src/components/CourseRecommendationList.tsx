import { GraduationCap } from "lucide-react";
import { locale, t } from "../lib/i18n";
import { tn } from "../lib/names";
import { Button } from "./ui/button";
import type { CourseRecommendations } from "../types/gapAnalysis";

interface Props {
  data: CourseRecommendations | null;
  error: string;
  onRetry: () => void;
}

const formatDate = (date: string) =>
  new Date(`${date}T00:00`).toLocaleDateString(locale ?? "en-GB", { day: "numeric", month: "short", year: "numeric" });

/** When the course runs; ended courses are suggested because the catalog repeats. */
function CourseDates({ start, end }: { start: string | null; end: string | null }) {
  if (end && new Date(`${end}T23:59:59`) < new Date()) {
    return (
      <span className="rounded-md bg-amber-500/15 px-2 py-0.5 text-xs font-semibold text-amber-700 dark:text-amber-400">
        {t("Ended {{date}}: ask about the next run", { date: formatDate(end) })}
      </span>
    );
  }
  if (!start) return null;
  return (
    <span className="text-xs text-muted-foreground">
      {end ? t("{{start}} to {{end}}", { start: formatDate(start), end: formatDate(end) }) : formatDate(start)}
    </span>
  );
}

/** The company's own courses for the employee's gaps; loads after the gap analysis. */
export default function CourseRecommendationList({ data, error, onRetry }: Props) {
  if (error) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
        <Button variant="outline" size="sm" onClick={onRetry}>{t("Try again")}</Button>
      </div>
    );
  }

  if (!data) {
    return <p className="animate-pulse text-sm text-muted-foreground">{t("Finding matching courses…")}</p>;
  }

  const { recommended_courses: courses, unaddressed_gaps: uncovered } = data;

  if (courses.length === 0 && uncovered.length === 0) {
    return <p className="text-sm text-muted-foreground">{t("No skill gaps, so no courses are needed.")}</p>;
  }

  return (
    <div className="space-y-4">
      {courses.length === 0 && (
        <p className="text-sm text-muted-foreground">{t("None of the company's courses match these skill gaps.")}</p>
      )}

      {courses.map((course) => (
        <div key={course.course_id} className="flex items-start gap-3 rounded-xl border border-border bg-muted p-4">
          <GraduationCap className="mt-0.5 size-5 shrink-0 text-primary" />
          <div className="min-w-0 flex-1 space-y-2">
            {/* Titles can be Arabic or English */}
            <p dir="auto" className="text-sm font-bold text-foreground">{course.title}</p>
            <CourseDates start={course.start_date} end={course.end_date} />
            <div className="flex flex-wrap gap-2">
              {course.addressed_gaps.map((skill) => (
                <span key={skill} className="rounded-md bg-primary/10 px-2 py-0.5 text-xs font-semibold text-primary">
                  {tn(skill)}
                </span>
              ))}
            </div>
            <p className="text-sm text-muted-foreground">{course.justification}</p>
          </div>
        </div>
      ))}

      {uncovered.length > 0 && (
        <p className="text-xs text-muted-foreground">
          <span className="font-semibold">{t("No matching course for:")}</span>{" "}
          {uncovered.map((gap) => tn(gap.skill)).join(t(", "))}
        </p>
      )}
    </div>
  );
}
