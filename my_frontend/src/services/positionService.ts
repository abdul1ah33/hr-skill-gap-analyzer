import api from "./api";
import type { Position } from "../types/position";
import type { Occupation, PositionSoftSkills } from "../types/softSkills";

export async function getPositions(): Promise<Position[]> {
  const response = await api.get<Position[]>("/positions/");
  return response.data;
}

export async function getPositionById(positionId: number): Promise<Position> {
  const response = await api.get<Position>(`/positions/${positionId}`);
  return response.data;
}

export async function createPosition(data: {
  title: string;
  department_id: number | null;
}) {
  const response = await api.post("/positions/", data);
  return response.data;
}

export async function updatePosition(
  positionId: number,
  data: { title?: string; department_id?: number | null }
): Promise<Position> {
  const response = await api.put(`/positions/${positionId}`, data);
  return response.data;
}

export async function deletePosition(positionId: number): Promise<void> {
  await api.delete(`/positions/${positionId}`);
}

export async function getPositionCount(): Promise<number> {
  const response = await api.get<{ count: number }>("/positions/count");
  return response.data.count;
}

export async function getPositionSoftSkills(positionId: number): Promise<PositionSoftSkills> {
  const response = await api.get<PositionSoftSkills>(`/positions/${positionId}/soft-skills`);
  return response.data;
}

export async function getOccupations(): Promise<Occupation[]> {
  const response = await api.get<Occupation[]>("/positions/occupations");
  return response.data;
}

export async function setPositionOccupation(positionId: number, onetCode: string): Promise<PositionSoftSkills> {
  const response = await api.put<PositionSoftSkills>(`/positions/${positionId}/occupation`, { onet_code: onetCode });
  return response.data;
}
