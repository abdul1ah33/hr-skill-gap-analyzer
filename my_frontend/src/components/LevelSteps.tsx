import { LEVELS, levelRank } from "../lib/assessmentLabels";
import { t } from "../lib/i18n";
import type { ProficiencyLevel } from "../types/assessment";


/** One labelled row of three steps, filled up to the level. */
export default function LevelSteps({ label, level, color }: { label: string; level: ProficiencyLevel | null; color: string }) {
  return (
    <div className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1.5 text-sm sm:grid-cols-[6.5rem_1fr_6rem]">
      <span className="text-muted-foreground">{label}</span>
      <span className="order-last col-span-2 flex gap-1 sm:order-none sm:col-span-1" aria-hidden="true">
        {LEVELS.map((step, index) => (
          <span key={step} className="h-2.5 flex-1 overflow-hidden rounded-full bg-border">
            {index < levelRank(level) && (
              <span className="demo-bar-fill block h-full" style={{ background: color, animationDelay: `${index * 180}ms` }} />
            )}
          </span>
        ))}
      </span>
      <span className="font-semibold">{t(level ?? "None")}</span>
    </div>
  );
}
