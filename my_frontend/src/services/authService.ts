import api from "./api";

interface LoginRequest {
  login: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface AccountLinkInfo {
  purpose: "invite" | "reset";
  first_name: string;
  username: string | null;
}

export async function login(credentials: LoginRequest): Promise<TokenResponse> {
  const response = await api.post<TokenResponse>("/auth/login", credentials);
  return response.data;
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<TokenResponse> {
  const response = await api.post<TokenResponse>("/auth/change-password", {
    current_password: currentPassword,
    new_password: newPassword,
  });
  return response.data;
}

// ─── One-time links from HR ──────────────────────────────────────────────────

export async function checkAccountLink(token: string): Promise<AccountLinkInfo> {
  const response = await api.post<AccountLinkInfo>("/auth/account-link/check", { token });
  return response.data;
}

export async function acceptAccountLink(
  token: string,
  password: string,
  username?: string
): Promise<TokenResponse> {
  const response = await api.post<TokenResponse>("/auth/account-link/accept", { token, password, username });
  return response.data;
}
