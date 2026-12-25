import api from "./api";
import type { CourseRecommendations, SkillGapResult } from "../types/gapAnalysis";

export async function getSkillGapAnalysis(
  employeeId: number
): Promise<SkillGapResult> {
  const response = await api.get<SkillGapResult>(
    `/employees/${employeeId}/skill-gap`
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
