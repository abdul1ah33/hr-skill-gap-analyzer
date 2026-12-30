export interface CriticalAlert {
  skill: string;
  reason: "missing" | "below_level" | "not_confirmed" | "other_name";
  severity: "red" | "amber";
  employee_level: string | null;
  required_level: string;
  /** The employee's own skill name, for "other_name". */
  employee_skill: string | null;
}

export interface EmployeeCriticalAlerts {
  employee_id: number;
  alerts: CriticalAlert[];
}
