import { useSyncExternalStore } from "react";
import api from "./api";
import type { TokenResponse } from "./types";

export const TOKEN_KEY = "quantlab_auth_token";
const EMAIL_KEY = "quantlab_user_email";
const EVENT = "quantlab-auth-changed";

function emit(): void {
  window.dispatchEvent(new Event(EVENT));
}

function subscribe(callback: () => void): () => void {
  window.addEventListener(EVENT, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(EVENT, callback);
    window.removeEventListener("storage", callback);
  };
}

const getToken = (): string | null => localStorage.getItem(TOKEN_KEY);
const getEmail = (): string | null => localStorage.getItem(EMAIL_KEY);

/** Current access token (null when signed out or during server render). */
export function useAuthToken(): string | null {
  return useSyncExternalStore(subscribe, getToken, () => null);
}

export function useAuthEmail(): string | null {
  return useSyncExternalStore(subscribe, getEmail, () => null);
}

function startSession(res: TokenResponse, email: string): void {
  localStorage.setItem(TOKEN_KEY, res.access_token);
  localStorage.setItem(EMAIL_KEY, res.user?.email ?? email);
  emit();
}

export async function login(email: string, password: string): Promise<void> {
  const { data } = await api.post<TokenResponse>("/auth/login", { email, password });
  startSession(data, email);
}

export async function register(email: string, password: string, displayName: string): Promise<void> {
  const { data } = await api.post<TokenResponse>("/auth/register", {
    email,
    password,
    display_name: displayName || null,
  });
  startSession(data, email);
}

export function logout(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(EMAIL_KEY);
  emit();
}
