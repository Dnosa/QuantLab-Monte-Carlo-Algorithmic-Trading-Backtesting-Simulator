'use client';

import React, { useState } from "react";
import { LogIn } from "lucide-react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import { Field, inputClass } from "@/components/ui/Field";
import { login, logout, register, useAuthEmail, useAuthToken } from "@/lib/auth";

/** Renders children only for a signed-in user; otherwise shows a sign-in / register form. */
export function AuthGate({ children }: { children: React.ReactNode }) {
  const token = useAuthToken();
  const email = useAuthEmail();

  if (!token) return <AuthForm />;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-end gap-3 text-xs text-[#9ca3af]">
        <span data-testid="signed-in-as">Signed in as {email}</span>
        <button
          type="button"
          onClick={logout}
          className="px-2.5 py-1 rounded-md border border-[#2a2d3a] hover:text-white hover:bg-[#1a1d27] transition-colors"
        >
          Sign out
        </button>
      </div>
      {children}
    </div>
  );
}

function AuthForm() {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "login") await login(email, password);
      else await register(email, password, name);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-md mx-auto">
      <Card
        title={mode === "login" ? "Sign in to QuantLab" : "Create your account"}
        subtitle="Your datasets, backtests and simulations are private to your account."
        icon={<LogIn className="w-4 h-4" />}
      >
        <form onSubmit={submit} className="space-y-4" data-testid="auth-form">
          {mode === "register" && (
            <Field label="Display name">
              <input className={inputClass} value={name} onChange={(e) => setName(e.target.value)} maxLength={100} />
            </Field>
          )}
          <Field label="Email">
            <input
              className={inputClass}
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </Field>
          <Field label="Password" hint={mode === "register" ? "At least 8 characters" : undefined}>
            <input
              className={inputClass}
              type="password"
              required
              minLength={mode === "register" ? 8 : undefined}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </Field>
          {error && (
            <p role="alert" className="text-xs text-[#ef4444]">
              {error}
            </p>
          )}
          <Button type="submit" className="w-full" isLoading={busy}>
            {mode === "login" ? "Sign in" : "Create account"}
          </Button>
          <button
            type="button"
            className="w-full text-xs text-[#9ca3af] hover:text-white"
            onClick={() => {
              setMode(mode === "login" ? "register" : "login");
              setError(null);
            }}
          >
            {mode === "login" ? "No account yet? Create one" : "Already registered? Sign in"}
          </button>
        </form>
      </Card>
    </div>
  );
}

export default AuthGate;
