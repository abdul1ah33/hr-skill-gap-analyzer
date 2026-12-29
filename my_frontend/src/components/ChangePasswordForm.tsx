import { type FormEvent, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

import { t } from "../lib/i18n";
import FormField from "./FormField";
import PasswordFields from "./PasswordFields";
import { getErrorMessage } from "../lib/apiError";
import { setToken } from "../lib/auth";
import { changePassword } from "../services/authService";

export default function ChangePasswordForm() {
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (password !== confirmation) return;

    setSaving(true);
    setError("");
    setDone(false);
    try {
      // The old token stops working, so keep the new one
      setToken((await changePassword(current, password)).access_token);
      setCurrent("");
      setPassword("");
      setConfirmation("");
      setDone(true);
    } catch (err) {
      setError(getErrorMessage(err, t("Failed to change the password.")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section
      className="rounded-2xl p-5"
      style={{
        background: "var(--card)",
        border: "1px solid var(--border)",
        boxShadow: "0 2px 16px rgba(0,0,0,0.05)",
      }}
    >
      <h2 className="text-sm font-semibold" style={{ color: "var(--foreground)" }}>
        {t("Change password")}
      </h2>
      <p className="mt-1 text-xs" style={{ color: "var(--muted-foreground)" }}>
        {t("You stay signed in here and are signed out on every other device.")}
      </p>

      <form onSubmit={handleSubmit} className="mt-4 max-w-sm space-y-4">
        <FormField label={t("Current password")}>
          <Input
            type="password"
            aria-label={t("Current password")}
            autoComplete="current-password"
            required
            value={current}
            onChange={(event) => setCurrent(event.target.value)}
            className="mt-1.5 rounded-xl"
            style={{ border: "1px solid var(--border)", background: "var(--muted)" }}
          />
        </FormField>
        <PasswordFields
          password={password}
          confirmation={confirmation}
          onPasswordChange={setPassword}
          onConfirmationChange={setConfirmation}
        />

        {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
        {done && <p role="status" className="text-sm text-emerald-600 dark:text-emerald-400">{t("Password changed.")}</p>}

        <Button type="submit" disabled={saving || password !== confirmation} className="rounded-xl px-4 py-2">
          {saving ? t("Saving...") : t("Change password")}
        </Button>
      </form>
    </section>
  );
}
