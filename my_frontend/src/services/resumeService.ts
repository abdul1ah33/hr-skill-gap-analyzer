import api from "./api";

/** What HR confirms before anything goes to the AI. */
export interface ContactDetails {
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
}

function confirmed(file: File, contact: ContactDetails, alsoHide: string): FormData {
  const formData = new FormData();
  formData.append("file", file);
  for (const [field, value] of Object.entries(contact)) formData.append(field, value.trim());
  if (alsoHide.trim()) formData.append("also_hide", alsoHide);
  return formData;
}

/** Found on our own server, without AI; empty when not found. */
export async function findContactDetails(file: File): Promise<ContactDetails> {
  const formData = new FormData();
  formData.append("file", file);
  return (await api.post<ContactDetails>("/resume/details", formData)).data;
}

/** The exact text the AI would get. */
export async function previewResume(file: File, contact: ContactDetails, alsoHide: string): Promise<string> {
  return (await api.post<{ text: string }>("/resume/preview", confirmed(file, contact, alsoHide))).data.text;
}

/** Creates the employee. Without a position, the job title in the resume is used. */
export async function importResume(file: File, contact: ContactDetails, alsoHide: string, positionId?: number) {
  const formData = confirmed(file, contact, alsoHide);
  if (positionId) formData.append("position_id", String(positionId));
  return (await api.post<{ employee_id: number; skills_checked: boolean }>("/resume/extract", formData)).data;
}
