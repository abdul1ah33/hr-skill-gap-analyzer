import { useEffect, useState } from "react";
import { HeartHandshake } from "lucide-react";

import { t } from "../lib/i18n";
import { getErrorMessage } from "../lib/apiError";
import { levelClasses } from "../lib/assessmentLabels";
import { getOccupations, getPositionSoftSkills, setPositionOccupation } from "../services/positionService";
import type { Occupation, PositionSoftSkills } from "../types/softSkills";
import { Button } from "./ui/button";

const sourceText = {
  template: t("from the industry template"),
  manual: t("chosen by HR"),
  ai: t("matched by AI, please check it"),
};

/** The soft skill levels this position needs, and the O*NET occupation they come from. */
export default function PositionSoftSkillsCard({ positionId }: { positionId: number }) {
  const [data, setData] = useState<PositionSoftSkills | null>(null);
  const [occupations, setOccupations] = useState<Occupation[] | null>(null);
  const [choice, setChoice] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getPositionSoftSkills(positionId)
      .then(setData)
      .catch((err) => setError(getErrorMessage(err, t("Could not load the soft skills."))));
  }, [positionId]);

  async function startEditing() {
    setError(null);
    try {
      setOccupations(await getOccupations());
      setChoice(data?.occupation?.title ?? "");
    } catch (err) {
      setError(getErrorMessage(err, t("Could not load the occupations.")));
    }
  }

  async function save() {
    const occupation = occupations?.find((o) => o.title === choice);
    if (!occupation) {
      setError(t("Choose an occupation from the list."));
      return;
    }
    try {
      setData(await setPositionOccupation(positionId, occupation.code));
      setOccupations(null);
      setError(null);
    } catch (err) {
      setError(getErrorMessage(err, t("Could not save the occupation.")));
    }
  }

  return (
    <div className="overflow-hidden rounded-2xl border bg-card shadow-sm">
      <div className="flex items-center gap-3 border-b px-6 py-4">
        <HeartHandshake className="size-[18px] text-primary" />
        <h2 className="text-base font-semibold">{t("Soft Skills This Job Needs")}</h2>
      </div>

      <div className="space-y-4 px-6 py-4">
        {!data && !error && <p className="text-sm text-muted-foreground">{t("Loading...")}</p>}

        {data && !occupations && (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm">
              {data.occupation ? (
                <>
                  {t("O*NET occupation:")} <span className="font-semibold">{data.occupation.title}</span>
                  {data.source && <span className="text-muted-foreground"> ({sourceText[data.source]})</span>}
                </>
              ) : (
                t("No O*NET occupation yet. Choose one so soft skills can be compared with this job.")
              )}
            </p>
            <Button type="button" variant="outline" size="sm" onClick={startEditing} data-demo-off>
              {data.occupation ? t("Change") : t("Choose")}
            </Button>
          </div>
        )}

        {occupations && (
          <div className="flex flex-wrap items-center gap-2">
            <input
              list="onet-occupations"
              value={choice}
              onChange={(event) => setChoice(event.target.value)}
              onFocus={(event) => event.target.select()}
              aria-label={t("O*NET occupation")}
              placeholder={t("Search occupations")}
              className="min-w-0 flex-1 rounded-xl border bg-background px-3 py-2 text-sm"
            />
            <datalist id="onet-occupations">
              {occupations.map((o) => <option key={o.code} value={o.title} />)}
            </datalist>
            <Button type="button" size="sm" onClick={save}>{t("Save")}</Button>
            <Button type="button" variant="outline" size="sm" onClick={() => { setOccupations(null); setError(null); }}>
              {t("Cancel")}
            </Button>
          </div>
        )}

        {error && <p className="text-sm text-destructive">{error}</p>}

        {data && data.skills.length > 0 && (
          <>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {data.skills.map((skill) => (
                <div key={skill.name} className="flex items-center justify-between gap-3 rounded-xl bg-muted px-4 py-2">
                  <span className="text-sm font-medium">{skill.name}</span>
                  <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${levelClasses[skill.required_level]}`}>
                    {t(skill.required_level)}
                  </span>
                </div>
              ))}
            </div>
            <p className="text-xs text-muted-foreground">
              {t("Most needed first, compared with other jobs. The first test covers the top four. Levels come from the O*NET database (U.S. Department of Labor, CC BY 4.0).")}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
