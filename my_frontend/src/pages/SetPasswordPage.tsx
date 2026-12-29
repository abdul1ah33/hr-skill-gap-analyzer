import { type FormEvent, type ReactNode, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

import { t } from "../lib/i18n";
import { loadNames } from "../lib/names";
import LanguageButton from "../components/LanguageButton";
import FormField from "../components/FormField";
import PasswordFields from "../components/PasswordFields";
import { getErrorMessage } from "../lib/apiError";
import { getRole, homePathFor, logout, setToken } from "../lib/auth";
import { acceptAccountLink, checkAccountLink, type AccountLinkInfo } from "../services/authService";

function Page({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="flex min-h-screen items-center justify-center p-4" style={{ background: "var(--background)" }}>
      <div
        className="w-full max-w-sm rounded-2xl p-8"
        style={{
          background: "var(--card)",
          border: "1px solid var(--border)",
          boxShadow: "0 8px 40px rgba(108,99,255,0.12)",
        }}
      >
        <h1 className="pb-2 text-lg font-semibold" style={{ color: "var(--foreground)" }}>{title}</h1>
        {children}
        <div className="mt-6 flex justify-center"><LanguageButton /></div>
      </div>
    </main>
  );
}

/** Opened from the one-time link HR sends: /set-password#<token> */
export default function SetPasswordPage() {
  const navigate = useNavigate();
  const [token] = useState(() => window.location.hash.slice(1));

  const [info, setInfo] = useState<AccountLinkInfo | null>(null);
  const [linkError, setLinkError] = useState("");

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    checkAccountLink(token)
      .then(setInfo)
      .catch((err) => setLinkError(getErrorMessage(err, t("This link could not be checked. Please try again."))));
  }, [token]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!info || password !== confirmation) return;

    setSaving(true);
    setError("");
    try {
      const result = await acceptAccountLink(
        token,
        password,
        info.purpose === "invite" ? username.trim() : undefined
      );
      // Someone else may be signed in on this browser
      logout();
      setToken(result.access_token);
      await loadNames();
      navigate(homePathFor(getRole()), { replace: true });
    } catch (err) {
      setError(getErrorMessage(err, t("Failed to save the password.")));
      setSaving(false);
    }
  }

  if (linkError) {
    return (
      <Page title={t("This link doesn't work")}>
        <p className="text-sm text-muted-foreground">{linkError}</p>
        <Link to="/login" className="mt-4 inline-block text-sm font-semibold text-primary">{t("Go to sign in")}</Link>
      </Page>
    );
  }

  if (!info) {
    return (
      <Page title={t("One moment")}>
        <p className="text-sm text-muted-foreground">{t("Checking your link...")}</p>
      </Page>
    );
  }

  return (
    <Page title={t("Hello {{name}}", { name: info.first_name })}>
      <p className="pb-4 text-sm text-muted-foreground">
        {info.purpose === "invite"
          ? t("Choose a username and password for your account.")
          : t("Choose a new password. Your username is {{username}}.", { username: info.username ?? "" })}
      </p>

      <form onSubmit={handleSubmit} className="space-y-4">
        {info.purpose === "invite" && (
          <FormField label={t("Username (letters, numbers, dots, dashes)")}>
            <Input
              aria-label={t("Username")}
              autoComplete="username"
              required
              minLength={3}
              maxLength={50}
              pattern="[A-Za-z0-9._\-]+"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              className="mt-1.5 rounded-xl"
              style={{ border: "1px solid var(--border)", background: "var(--muted)" }}
            />
          </FormField>
        )}
        <PasswordFields
          password={password}
          confirmation={confirmation}
          onPasswordChange={setPassword}
          onConfirmationChange={setConfirmation}
        />

        {error && <p role="alert" className="text-sm text-destructive">{error}</p>}

        <Button type="submit" disabled={saving || password !== confirmation} className="w-full rounded-xl py-2.5">
          {saving ? t("Saving...") : t("Save and sign in")}
        </Button>
      </form>
    </Page>
  );
}
