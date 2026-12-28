import api from "./api";

/** `email` is for resumes without one (error code RESUME_EMAIL_REQUIRED). */
export async function extractResume(file: File, email?: string) {
  const formData = new FormData();

  formData.append("file", file);
  if (email) formData.append("email", email);

  const response = await api.post<{ employee_id: number }>("/resume/extract", formData);

  return response.data;
}
