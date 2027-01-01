import { logout, setToken } from "../lib/auth";
import { BASE, storageKey } from "../lib/site";
import api from "./api";

export interface DemoInfo {
  jobs: { id: number; title: string; title_ar: string }[];
}

export interface SampleCV {
  file: string;
  name: string;
  job: string;
}

// The employee this visitor took the test as, so HR's side can show the result
const GUEST_KEY = storageKey("demo-guest");

export async function getDemoInfo(): Promise<DemoInfo> {
  return (await api.get<DemoInfo>("/demo")).data;
}

/** Both open the app with a full page load, which also loads the Arabic names. */
export async function openAsHr(): Promise<void> {
  const { data } = await api.post<{ access_token: string }>("/demo/hr");
  const guest = localStorage.getItem(GUEST_KEY);
  logout();
  setToken(data.access_token);

  // The guest is gone after some hours or the nightly reset
  const exists = guest !== null && await api.get(`/employees/${guest}`).then(
    ({ data: employee }) => employee.first_name === "Guest", () => false,
  );
  if (!exists) localStorage.removeItem(GUEST_KEY);
  window.location.assign(`${BASE}${exists ? `/employees/${guest}` : "/dashboard"}`);
}

export async function openAsEmployee(positionId: number): Promise<void> {
  const { data } = await api.post<{ access_token: string; employee_id: number }>("/demo/employee", {
    position_id: positionId,
  });
  logout();
  setToken(data.access_token);
  localStorage.setItem(GUEST_KEY, String(data.employee_id));
  window.location.assign(`${BASE}/my/assessments`);
}

export async function getSampleCVs(): Promise<SampleCV[]> {
  return (await api.get<SampleCV[]>("/demo/cvs")).data;
}

export async function getSampleCV(file: string): Promise<File> {
  const { data } = await api.get<Blob>(`/demo/cvs/${file}`, { responseType: "blob" });
  return new File([data], file, { type: "application/pdf" });
}
