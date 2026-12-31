import { useState } from "react";
import { ShieldCheck } from "lucide-react";

import { getErrorMessage } from "../lib/apiError";
import { DEMO } from "../lib/demo";
import { t } from "../lib/i18n";
import { previewResume, type ContactDetails } from "../services/resumeService";
import { Button } from "./ui/button";
import { Input } from "./ui/input";

interface Props {
  file: File;
  found: ContactDetails;
  importing: boolean;
  onImport: (contact: ContactDetails, alsoHide: string) => void;
  onCancel: () => void;
}

/** HR checks the contact details, which are hidden from the AI. */
export default function ResumeReview({ file, found, importing, onImport, onCancel }: Props) {
  const [contact, setContact] = useState(found);
  const [alsoHide, setAlsoHide] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const [error, setError] = useState("");

  const fields = [
    { key: "first_name", label: t("First Name"), type: "text", required: true, maxLength: 100 },
    { key: "last_name", label: t("Last Name"), type: "text", required: true, maxLength: 100 },
    { key: "email", label: t("Email Address"), type: "email", required: true, maxLength: 255 },
    { key: "phone", label: t("Phone Number"), type: "text", required: false, maxLength: 20 },
  ] as const;

  async function showPreview() {
    setError("");
    try {
      setPreview(await previewResume(file, contact, alsoHide));
    } catch (err) {
      setError(getErrorMessage(err, t("Failed to process the resume.")));
    }
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        // The preview button is also a submit button, so the fields are checked first
        const button = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
        if (button?.value === "preview") showPreview();
        else onImport(contact, alsoHide);
      }}
      className="space-y-4 rounded-2xl border bg-card p-6"
    >
      <div className="flex items-start gap-3">
        <ShieldCheck className="mt-0.5 size-5 shrink-0 text-primary" />
        <div>
          <h2 className="text-base font-semibold">{t("Check the contact details")}</h2>
          <p className="text-sm text-muted-foreground">
            {t("These were found in {{file}} on your own server. They are removed from the text before the AI reads it, so make sure the name is right.", { file: file.name })}
          </p>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        {fields.map(({ key, label, ...input }) => (
          <label key={key} className="space-y-1.5 text-xs font-medium text-muted-foreground">
            {label}
            <Input
              {...input}
              // The demo always uses what is in the sample CV
              readOnly={DEMO}
              // Emails and phone numbers are always read from left to right
              dir={key === "email" || key === "phone" ? "ltr" : undefined}
              value={contact[key]}
              onChange={(event) => {
                setContact({ ...contact, [key]: event.target.value });
                setPreview(null);
              }}
              className="rounded-xl text-foreground"
            />
          </label>
        ))}
      </div>

      <label className="block space-y-1.5 text-xs font-medium text-muted-foreground">
        {t("Also hide these words (optional, separated by commas)")}
        <Input
          value={alsoHide}
          onChange={(event) => {
            setAlsoHide(event.target.value);
            setPreview(null);
          }}
          placeholder={t("e.g. a home address or a manager's name")}
          className="rounded-xl text-foreground"
        />
      </label>

      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}

      {preview !== null && (
        <div className="space-y-1.5">
          <p className="text-sm font-medium">{t("The AI only gets this text:")}</p>
          <pre dir="ltr" className="max-h-80 overflow-auto whitespace-pre-wrap rounded-xl border bg-muted p-4 text-start text-xs">
            {preview}
          </pre>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={importing}>{importing ? t("Processing...") : t("Import")}</Button>
        <Button type="submit" value="preview" variant="outline" disabled={importing}>
          {t("Show what the AI gets")}
        </Button>
        <Button type="button" variant="ghost" disabled={importing} onClick={onCancel}>{t("Cancel")}</Button>
      </div>
    </form>
  );
}
