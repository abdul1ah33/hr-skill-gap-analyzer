import api from "./api";
import type { MissingQuestions, NewQuestion } from "../types/questionBank";

export async function getMissingQuestions(): Promise<MissingQuestions[]> {
  return (await api.get("/question-bank/missing")).data;
}

export async function getNewQuestions(skillId: number): Promise<NewQuestion[]> {
  return (await api.get(`/question-bank/skills/${skillId}/new-questions`)).data;
}

/** Written in the background; `replace` also throws away the ones waiting for approval. */
export async function writeQuestions(skillId: number, replace = false): Promise<void> {
  await api.post(`/question-bank/skills/${skillId}/write`, { replace });
}

export async function approveQuestions(skillId: number): Promise<void> {
  await api.post(`/question-bank/skills/${skillId}/approve`);
}

export async function deleteNewQuestion(questionId: number): Promise<void> {
  await api.delete(`/question-bank/new-questions/${questionId}`);
}
