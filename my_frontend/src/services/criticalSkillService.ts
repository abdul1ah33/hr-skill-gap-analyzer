import api from "./api";
import type { CommonGap, EmployeeCriticalAlerts } from "../types/criticalSkill";

/** Only the employees who have an alert; calculated from their current skills. */
export async function getCriticalAlerts(employeeId?: number): Promise<EmployeeCriticalAlerts[]> {
  const response = await api.get<EmployeeCriticalAlerts[]>("/employees/critical-alerts", {
    params: employeeId === undefined ? undefined : { employee_id: employeeId },
  });
  return response.data;
}

/** The essential skills that the most employees lack; calculated from their current skills. */
export async function getCommonGaps(): Promise<CommonGap[]> {
  const response = await api.get<CommonGap[]>("/employees/common-gaps");
  return response.data;
}
