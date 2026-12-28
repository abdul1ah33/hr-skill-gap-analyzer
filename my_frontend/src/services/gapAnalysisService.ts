import api from "./api";
import type { CourseRecommendations, SkillGapResult } from "../types/gapAnalysis";

/** The saved report, or a new one if the skills changed or `refresh` is set. */
export async function getSkillGapAnalysis(
  employeeId: number,
  refresh = false
): Promise<SkillGapResult> {
  const response = await api.get<SkillGapResult>(
    `/employees/${employeeId}/skill-gap`,
    { params: refresh ? { refresh: true } : undefined }
  );
  return response.data;
}

export async function getCourseRecommendations(
  employeeId: number
): Promise<CourseRecommendations> {
  const response = await api.get<CourseRecommendations>(
    `/employees/${employeeId}/course-recommendations`
  );
  return response.data;
}
