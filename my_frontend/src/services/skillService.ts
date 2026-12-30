import api from "./api";
import type { Skill } from "../types/skill";


export async function getSkills(): Promise<Skill[]> {
  const response = await api.get("/skills/");
  return response.data;
}

export async function createSkill(name: string): Promise<Skill> {
  const response = await api.post("/skills/", { name });
  return response.data;
}
