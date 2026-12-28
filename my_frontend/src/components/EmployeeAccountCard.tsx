import { useState } from "react";
import { Check, Copy, KeyRound } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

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
        url: `${window.location.origin}/set-password#${created.token}`,
        expiresAt: new Date(created.expires_at).toLocaleString(),
      });
    } catch (err) {
      setError(getErrorMessage(err, "Failed to create the link."));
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
      setError("Copying isn't available here. Select the link and copy it yourself.");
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
              Login account
            </h2>
            <p className="text-sm" style={{ color: "var(--muted-foreground)" }}>
              {account
                ? `Username: ${account.username} · Last login: ${
                    account.last_login ? new Date(account.last_login).toLocaleString() : "never"
                  }`
                : "No login yet. Send the employee a link so they can choose a username and password."}
            </p>
          </div>
        </div>

        <Button type="button" onClick={handleCreate} disabled={creating} className="rounded-xl px-4 py-2">
          {creating ? "Creating..." : account ? "Create password reset link" : "Create login link"}
        </Button>
      </div>

      {link && (
        <div className="mt-4 space-y-2">
          <div className="flex gap-2">
            <Input
              readOnly
              aria-label="Link for the employee"
              value={link.url}
              onFocus={(event) => event.target.select()}
              className="rounded-xl font-mono text-xs"
            />
            <Button type="button" variant="outline" onClick={handleCopy} className="rounded-xl">
              {copied ? <Check /> : <Copy />}
              {copied ? "Copied" : "Copy"}
            </Button>
          </div>
          <p className="text-xs" style={{ color: "var(--muted-foreground)" }}>
            Send this link only to {employee.first_name}: whoever opens it can set the password. It works once, until{" "}
            {link.expiresAt}, and is not shown again. A new link replaces this one.
          </p>
        </div>
      )}

      {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
    </div>
  );
}
