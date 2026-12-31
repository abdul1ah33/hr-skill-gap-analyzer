import { useEffect, useState } from "react";
import { FileText } from "lucide-react";

import { t } from "../lib/i18n";
import { tn } from "../lib/names";
import { getSampleCV, getSampleCVs, type SampleCV } from "../services/demoService";
import { Button } from "./ui/button";

/** In the demo, instead of uploading a file: nobody's real CV belongs here. */
export default function SampleCVPicker({ disabled, onPick }: { disabled: boolean; onPick: (file: File) => void }) {
  const [samples, setSamples] = useState<SampleCV[]>([]);
  const [error, setError] = useState(false);

  useEffect(() => {
    getSampleCVs().then(setSamples).catch(() => setError(true));
  }, []);

  return (
    <div className="flex flex-col gap-2">
      <p className="text-xs text-muted-foreground">{t("Choose an invented CV. The demo doesn't accept other files.")}</p>
      <div className="flex flex-wrap gap-2">
        {samples.map((sample) => (
          <Button
            key={sample.file}
            type="button"
            variant="outline"
            size="lg"
            disabled={disabled}
            onClick={() => {
              setError(false);
              getSampleCV(sample.file).then(onPick, () => setError(true));
            }}
          >
            <FileText /> {sample.name} · {tn(sample.job)}
          </Button>
        ))}
      </div>
      {error && <p role="alert" className="text-sm text-destructive">{t("Could not load the sample CVs.")}</p>}
    </div>
  );
}
