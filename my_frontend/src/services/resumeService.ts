import api from "./api";

interface ResumeOptions {
  /** For resumes without one (error code RESUME_EMAIL_REQUIRED). */
  email?: string;
  /** Taken from the resume when left out. */
  positionId?: number;
}

export async function extractResume(file: File, { email, positionId }: ResumeOptions = {}) {
  const formData = new FormData();

  formData.append("file", file);
  if (email) formData.append("email", email);
  if (positionId) formData.append("position_id", String(positionId));

  const response = await api.post<{ employee_id: number; skills_checked: boolean }>("/resume/extract", formData);

  return response.data;
}
