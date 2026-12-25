import { GraduationCap } from "lucide-react";
import { Button } from "./ui/button";
import type { CourseRecommendations } from "../types/gapAnalysis";

interface Props {
  data: CourseRecommendations | null;
  error: string;
  onRetry: () => void;
}

/** The company's own courses for the employee's gaps; loads apart from the gap analysis. */
export default function CourseRecommendationList({ data, error, onRetry }: Props) {
  if (error) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
        <Button variant="outline" size="sm" onClick={onRetry}>Try again</Button>
      </div>
    );
  }

  if (!data) {
    return <p className="animate-pulse text-sm text-muted-foreground">Finding matching courses…</p>;
  }

  const { recommended_courses: courses, unaddressed_gaps: uncovered } = data;

  if (courses.length === 0 && uncovered.length === 0) {
    return <p className="text-sm text-muted-foreground">No skill gaps, so no courses are needed.</p>;
  }

  return (
    <div className="space-y-4">
      {courses.length === 0 && (
        <p className="text-sm text-muted-foreground">None of the company's courses match these skill gaps.</p>
      )}

      {courses.map((course) => (
        <div key={course.course_id} className="flex items-start gap-3 rounded-xl border border-border bg-muted p-4">
          <GraduationCap className="mt-0.5 size-5 shrink-0 text-primary" />
          <div className="min-w-0 flex-1 space-y-2">
            {/* Titles can be Arabic or English */}
            <p dir="auto" className="text-sm font-bold text-foreground">{course.title}</p>
            <div className="flex flex-wrap gap-2">
              {course.addressed_gaps.map((skill) => (
                <span key={skill} className="rounded-md bg-primary/10 px-2 py-0.5 text-xs font-semibold text-primary">
                  {skill}
                </span>
              ))}
            </div>
            <p className="text-sm text-muted-foreground">{course.justification}</p>
          </div>
        </div>
      ))}

      {uncovered.length > 0 && (
        <p className="text-xs text-muted-foreground">
          <span className="font-semibold">No matching course for:</span>{" "}
          {uncovered.map((gap) => gap.skill).join(", ")}
        </p>
      )}
    </div>
  );
}
