import { GraduationCap } from "lucide-react";
import { t } from "../lib/i18n";
import type { SoftSkillCourse } from "../types/softSkills";
import CourseDates from "./CourseDates";
import { Button } from "./ui/button";

interface Props {
  /** null while loading */
  courses: SoftSkillCourse[] | null;
  error: string;
  onRetry: () => void;
}

/** The company's own courses for one soft skill that needs work. */
export default function SoftSkillCourses({ courses, error, onRetry }: Props) {
  return (
    <div>
      <p className="pb-2.5 font-semibold">{t("Courses that help")}</p>
      {error ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
          <Button variant="outline" size="sm" onClick={onRetry}>{t("Try again")}</Button>
        </div>
      ) : !courses ? (
        <p className="animate-pulse text-sm text-muted-foreground">{t("Finding matching courses…")}</p>
      ) : courses.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("None of the company's courses teach this skill. Use the steps above.")}</p>
      ) : (
        <ul className="grid gap-3 lg:grid-cols-2">
          {courses.map((course) => (
            <li key={course.course_id} className="flex gap-3 rounded-xl bg-[#6c63ff]/10 p-4">
              <GraduationCap className="mt-0.5 size-5 shrink-0 text-primary" />
              <div className="min-w-0 flex-1 space-y-1.5">
                {/* Titles can be Arabic or English */}
                <p dir="auto" className="font-semibold">{course.title}</p>
                <CourseDates start={course.start_date} end={course.end_date} />
                <p className="text-sm leading-relaxed text-muted-foreground">{course.justification}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
