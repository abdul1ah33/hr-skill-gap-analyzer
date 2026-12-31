import { type FormEvent, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { t } from "../lib/i18n";
import { loadNames } from "../lib/names";
import LanguageButton from "../components/LanguageButton";
import { login } from "../services/authService";
import { getErrorMessage } from "../lib/apiError";
import { getRole, getToken, homePathFor, setToken } from "../lib/auth";
import { Sparkles } from "lucide-react";

function LoginPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const sessionEnded = searchParams.has("expired");

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (getToken() && getRole()) {
      navigate(homePathFor(getRole()), { replace: true });
    }
  }, [navigate]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setLoading(true);
    setError("");

    try {
      const data = await login({
        login: username,
        password: password,
      });

      if (data.access_token) {
        setToken(data.access_token);
        await loadNames();
        // Back to where the session ended; only paths inside this app
        const next = searchParams.get("next") ?? "";
        navigate(/^\/(?![/\\])/.test(next) ? next : homePathFor(getRole()), { replace: true });
      }
    } catch (error) {
      console.error("Login failed:", error);
      setError(getErrorMessage(error, t("Sign in failed. Please try again.")));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div
      className="flex min-h-screen items-center justify-center p-4"
      style={{ background: "var(--background)" }}
    >
      <div
        className="w-full max-w-sm overflow-hidden rounded-2xl"
        style={{
          background: "var(--card)",
          border: "1px solid var(--border)",
          boxShadow: "0 8px 40px rgba(108,99,255,0.12)",
        }}
      >
        {/* Header */}
        <div
          className="flex flex-col items-center gap-3 px-8 py-8"
          style={{ background: "linear-gradient(135deg, #6c63ff, #a78bfa)" }}
        >
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/20">
            <Sparkles className="h-6 w-6 text-white" />
          </div>
          <div className="text-center">
            <h1 className="text-xl font-bold" style={{ color: "white" }}>SmartTNA</h1>
            <p className="text-sm text-white/70">{t("Analytics Platform")}</p>
          </div>
        </div>

        {/* Form */}
        <div className="px-8 py-8">
          <h2 className="mb-6 text-lg font-semibold" style={{ color: "var(--foreground)" }}>
            {t("Sign in to your account")}
          </h2>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-medium" style={{ color: "var(--muted-foreground)" }}>
                {t("Username or Email")}
              </label>
              <input
                type="text"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                placeholder={t("Enter your username")}
                required
                className="w-full rounded-xl px-4 py-2.5 text-sm outline-none transition-all"
                style={{
                  border: "1px solid var(--border)",
                  background: "var(--muted)",
                  color: "var(--foreground)",
                }}
                onFocus={(e) => (e.target.style.borderColor = "var(--primary)")}
                onBlur={(e) => (e.target.style.borderColor = "var(--border)")}
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-medium" style={{ color: "var(--muted-foreground)" }}>
                {t("Password")}
              </label>
              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder={t("Enter your password")}
                required
                className="w-full rounded-xl px-4 py-2.5 text-sm outline-none transition-all"
                style={{
                  border: "1px solid var(--border)",
                  background: "var(--muted)",
                  color: "var(--foreground)",
                }}
                onFocus={(e) => (e.target.style.borderColor = "var(--primary)")}
                onBlur={(e) => (e.target.style.borderColor = "var(--border)")}
              />
            </div>

            {sessionEnded && !error && (
              <p role="status" className="text-sm" style={{ color: "var(--muted-foreground)" }}>
                {t("Your session has ended. Please sign in again.")}
              </p>
            )}

            {error && (
              <div
                className="rounded-xl px-4 py-2.5 text-sm bg-red-50 text-red-600 border border-red-200 dark:bg-red-500/10 dark:text-red-400 dark:border-red-500/30"
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="mt-2 w-full rounded-xl px-4 py-3 text-sm font-semibold text-white shadow-md transition-all hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-60"
              style={{ background: "linear-gradient(135deg, #6c63ff, #a78bfa)" }}
            >
              {loading ? t("Signing in...") : t("Sign In")}
            </button>
          </form>
          <div className="mt-6 flex justify-center"><LanguageButton /></div>
        </div>
      </div>
    </div>
  );
}

export default LoginPage;
