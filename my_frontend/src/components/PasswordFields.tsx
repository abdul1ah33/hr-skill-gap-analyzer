import { Input } from "@/components/ui/input";

import { t } from "../lib/i18n";
import FormField from "./FormField";

const inputStyle = { border: "1px solid var(--border)", background: "var(--muted)" };

interface PasswordFieldsProps {
  password: string;
  confirmation: string;
  onPasswordChange: (value: string) => void;
  onConfirmationChange: (value: string) => void;
}

/** New password, typed twice. The backend enforces the same length. */
export default function PasswordFields({
  password,
  confirmation,
  onPasswordChange,
  onConfirmationChange,
}: PasswordFieldsProps) {
  return (
    <>
      <FormField label={t("New password (at least 8 characters)")}>
        <Input
          type="password"
          aria-label={t("New password")}
          autoComplete="new-password"
          required
          minLength={8}
          value={password}
          onChange={(event) => onPasswordChange(event.target.value)}
          className="mt-1.5 rounded-xl"
          style={inputStyle}
        />
      </FormField>
      <FormField
        label={t("Repeat the new password")}
        error={confirmation && confirmation !== password ? t("The passwords don't match.") : undefined}
      >
        <Input
          type="password"
          aria-label={t("Repeat the new password")}
          autoComplete="new-password"
          required
          value={confirmation}
          onChange={(event) => onConfirmationChange(event.target.value)}
          className="mt-1.5 rounded-xl"
          style={inputStyle}
        />
      </FormField>
    </>
  );
}
