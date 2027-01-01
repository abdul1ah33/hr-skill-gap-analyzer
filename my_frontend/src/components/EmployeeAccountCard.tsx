import { useState } from "react";
import { Check, Copy, KeyRound } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

import { locale, t } from "../lib/i18n";
import { BASE } from "../lib/site";
import { getErrorMessage } from "../lib/apiError";
import { createAccountLink } from "../services/employeeService";
import type { Employee } from "../types/employee";

/** HR: the employee's login, and one-time links to set it up or reset its password. */
export default function EmployeeAccountCard({ employee }: { employee: Employee }) {
  const [link, setLink] = useState<{ url: string; expiresAt: string } | null>(null);
  const [creating, setCreating] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");

  const { account } = employee;

  async function handleCreate() {
    setCreating(true);
    setError("");
    setCopied(false);
    try {
      const created = await createAccountLink(employee.id);
      setLink({
        // After "#", so the token never reaches server logs
        url: `${window.location.origin}${BASE}/set-password#${created.token}`,
        expiresAt: new Date(created.expires_at).toLocaleString(locale),
      });
    } catch (err) {
      setError(getErrorMessage(err, t("Failed to create the link.")));
    } finally {
      setCreating(false);
    }
  }

  async function handleCopy() {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link.url);
      setCopied(true);
    } catch {
      // Not available without HTTPS
      setError(t("Copying isn't available here. Select the link and copy it yourself."));
    }
  }

  return (
    <div
      className="rounded-2xl p-6"
      style={{
        background: "var(--card)",
        border: "1px solid var(--border)",
        boxShadow: "0 2px 12px rgba(0,0,0,0.05)",
      }}
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <KeyRound style={{ width: "18px", height: "18px", color: "var(--primary)" }} />
          <div>
            <h2 className="text-base font-semibold" style={{ color: "var(--foreground)" }}>
              {t("Login account")}
            </h2>
            <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>
              {account
                ? t("Username: {{username}} · Last login: {{date}}", {
                    username: account.username,
                    date: account.last_login ? new Date(account.last_login).toLocaleString(locale) : t("never"),
                  })
                : t("No login yet. Send the employee a link so they can choose a username and password.")}
            </p>
          </div>
        </div>

        <Button type="button" onClick={handleCreate} disabled={creating} className="rounded-xl px-4 py-2">
          {creating ? t("Creating...") : account ? t("Create password reset link") : t("Create login link")}
        </Button>
      </div>

      {link && (
        <div className="mt-4 space-y-2">
          <div className="flex gap-2">
            <Input
              readOnly
              aria-label={t("Link for the employee")}
              value={link.url}
              onFocus={(event) => event.target.select()}
              className="rounded-xl font-mono text-xs"
            />
            <Button type="button" variant="outline" onClick={handleCopy} className="rounded-xl">
              {copied ? <Check /> : <Copy />}
              {copied ? t("Copied") : t("Copy")}
            </Button>
          </div>
          <p className="text-xs" style={{ color: "var(--muted-foreground)" }}>
            {t(
              "Send this link only to {{name}}: whoever opens it can set the password. It works once, until {{date}}, and is not shown again. A new link replaces this one.",
              { name: employee.first_name, date: link.expiresAt }
            )}
          </p>
        </div>
      )}

      {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
    </div>
  );
}
