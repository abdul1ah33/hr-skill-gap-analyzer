import { useState } from "react";
import { isAxiosError } from "axios";
import { FileDown } from "lucide-react";

import { getErrorCode, getErrorMessage } from "../lib/apiError";
import { t } from "../lib/i18n";
import { getReportPdf } from "../services/gapAnalysisService";
import type { Employee } from "../types/employee";
import { Button } from "./ui/button";

interface Props {
  employee: Employee;
  disabled: boolean;
  onRunAnalysis: () => void;
}

/** Downloads the last saved analysis as a PDF; asks first when it is out of date. */
export default function PdfReportButton({ employee, disabled, onRunAnalysis }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [outdated, setOutdated] = useState(false);

  async function download(allowOutdated: boolean) {
    setBusy(true);
    setError(null);
    setOutdated(false);
    try {
      const url = URL.createObjectURL(await getReportPdf(employee.id, allowOutdated));
      const link = document.createElement("a");
      link.href = url;
      link.download = `skill-gap-report-${employee.employee_number}.pdf`;
      link.click();
      // Later, because some browsers read the file after the click
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (err) {
      // An error to a file request arrives as a file too
      if (isAxiosError(err) && err.response?.data instanceof Blob) {
        err.response.data = await err.response.data.text().then(JSON.parse).catch(() => null);
      }
      if (getErrorCode(err) === "REPORT_OUTDATED") setOutdated(true);
      else setError(getErrorMessage(err, t("Could not create the PDF. Please try again.")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex max-w-sm flex-col items-end gap-2">
      <Button type="button" variant="outline" disabled={disabled || busy} onClick={() => download(false)}>
        <FileDown className="size-4" />
        {busy ? t("Creating the PDF...") : t("Download PDF report")}
      </Button>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      {outdated && (
        <div role="alert" className="space-y-2 rounded-xl border bg-muted p-3 text-sm">
          <p>{t("The employee's skills or the position changed after the last analysis.")}</p>
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" onClick={() => { setOutdated(false); onRunAnalysis(); }}>
              {t("Run the analysis again")}
            </Button>
            <Button type="button" size="sm" variant="outline" onClick={() => download(true)}>
              {t("Download the old one")}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
