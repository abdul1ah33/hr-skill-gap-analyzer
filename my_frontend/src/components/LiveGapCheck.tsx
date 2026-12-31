import { useEffect, useState } from "react";
import { Check, Pause, Play } from "lucide-react";

import { reducedMotion, useCountUp } from "../hooks/useCountUp";
import { useSeen } from "../hooks/useScrollShow";
import { t } from "../lib/i18n";
import ScoreRing from "./ScoreRing";

// Examples to look at, not from the demo's database. Levels are 0 to 3.
const examples = [
  {
    job: t("Electrician"),
    skills: [
      { name: t("Electrical maintenance"), has: 2, needs: 2 },
      { name: t("Reading wiring plans"), has: 1, needs: 3 },
      { name: t("Safety procedures"), has: 0, needs: 2 },
      { name: t("Measuring instruments"), has: 2, needs: 2 },
    ],
    before: 54,
  },
  {
    job: t("Storekeeper"),
    skills: [
      { name: t("Stock control"), has: 1, needs: 2 },
      { name: t("Warehouse work"), has: 3, needs: 3 },
      { name: t("Office software"), has: 0, needs: 1 },
      { name: t("Safe storage"), has: 2, needs: 2 },
    ],
    before: 68,
  },
  {
    job: t("Driver"),
    skills: [
      { name: t("Defensive driving"), has: 1, needs: 3 },
      { name: t("Traffic laws"), has: 2, needs: 2 },
      { name: t("Vehicle checks"), has: 2, needs: 2 },
      { name: t("First aid"), has: 0, needs: 1 },
    ],
    before: 61,
  },
];

// What is on screen: the empty job, the employee's skills, the gaps, after a course
const STEP_MS = [500, 1900, 2800, 3600];
const captions = [
  t("Checking the skills…"),
  t("Checking the skills…"),
  t("2 skill gaps found"),
  t("Gaps closed after the right courses"),
];

/** The product in ten seconds: an employee is compared with their job, again and again. */
export default function LiveGapCheck() {
  const [still] = useState(reducedMotion);
  const [ref, seen] = useSeen<HTMLDivElement>();
  const [example, setExample] = useState(0);
  const [step, setStep] = useState(still ? 2 : 0);
  const [playing, setPlaying] = useState(!still);
  const { skills, before } = examples[example];
  const score = useCountUp(step === 0 ? 0 : step === 3 ? 100 : before, 1100);

  useEffect(() => {
    if (!playing || !seen) return;
    const timer = setTimeout(() => {
      if (step < 3) return setStep(step + 1);
      setExample((example + 1) % examples.length);
      setStep(0);
    }, STEP_MS[step]);
    return () => clearTimeout(timer);
  }, [playing, seen, step, example]);

  function choose(index: number) {
    setExample(index);
    setStep(still ? 2 : 0);
    setPlaying(!still);
  }

  const color = step === 3 ? "#34d399" : step === 2 ? "#fbbf24" : "#a78bfa";

  return (
    <div ref={ref} className="w-full rounded-3xl border border-white/15 bg-white/8 p-3 text-white sm:p-6">
      <div className="flex items-center gap-2">
        <div className="flex min-w-0 flex-1 flex-wrap gap-0.5 sm:gap-1.5">
          {examples.map(({ job }, index) => (
            <button
              key={job}
              type="button"
              aria-pressed={index === example}
              onClick={() => choose(index)}
              className={`rounded-full px-2 py-1.5 text-[13px] font-medium transition-colors sm:px-3 sm:text-sm ${
                index === example ? "bg-white text-[#2b2670]" : "text-white/75 hover:bg-white/15 hover:text-white"
              }`}
            >
              {job}
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={() => setPlaying(!playing)}
          aria-label={playing ? t("Pause") : t("Play")}
          title={playing ? t("Pause") : t("Play")}
          className="flex size-9 shrink-0 items-center justify-center rounded-full text-white/75 transition-colors hover:bg-white/15 hover:text-white"
        >
          {playing ? <Pause className="size-4" /> : <Play className="size-4" />}
        </button>
      </div>

      <div className="flex items-center gap-5 py-5">
        <ScoreRing percent={score} color={color} size={112}>
          <span className="text-4xl font-bold leading-none tabular-nums">{score}</span>
          <span dir="ltr" className="pt-1 text-xs text-white/65">/ 100</span>
        </ScoreRing>
        <div className="min-w-0">
          <p className="text-sm text-white/65">{t("Ready for the job")}</p>
          <p key={step} className="animate-in fade-in slide-in-from-bottom-2 text-lg font-semibold leading-snug duration-500 sm:text-xl" style={{ color: step < 2 ? "#fff" : color }}>
            {captions[step]}
          </p>
        </div>
      </div>

      <ul key={example} className="space-y-2">
        {skills.map((skill, index) => {
          const gap = skill.has < skill.needs;
          const closed = gap && step === 3;
          return (
            <li
              key={skill.name}
              className={`flex items-center justify-between gap-3 rounded-xl px-3 py-2.5 transition-colors duration-500 ${
                gap && step === 2 ? "bg-[#fbbf24]/18" : closed ? "bg-[#34d399]/18" : "bg-white/6"
              }`}
            >
              <span className="min-w-0 text-sm font-medium">{skill.name}</span>
              <span className="flex shrink-0 items-center gap-1.5" aria-hidden="true">
                {[1, 2, 3].map((level) => {
                  const needed = level <= skill.needs;
                  const filled = step > 0 && level <= skill.has;
                  const missing = needed && level > skill.has;
                  return (
                    <span
                      key={level}
                      className={`h-3 w-7 overflow-hidden rounded-[4px] border sm:w-9 ${
                        !needed ? "border-transparent"
                        : missing && step === 2 ? "gap-pulse border-dashed border-[#fbbf24]"
                        : missing && step === 3 ? "border-[#34d399]" : "border-white/35"
                      }`}
                    >
                      <span
                        className="block h-full origin-left rtl:origin-right"
                        style={{
                          background: missing ? "#34d399" : "#a78bfa",
                          transform: `scaleX(${needed && (filled || (missing && step === 3)) ? 1 : 0})`,
                          transition: `transform .5s cubic-bezier(.2,.8,.2,1) ${step === 0 ? 0 : index * 180 + level * 110}ms`,
                        }}
                      />
                    </span>
                  );
                })}
                <Check className={`size-4 transition-opacity duration-500 ${step === 3 || (!gap && step > 0) ? "opacity-100" : "opacity-0"} ${closed ? "text-[#34d399]" : "text-white/70"}`} />
              </span>
            </li>
          );
        })}
      </ul>
      <p className="pt-3 text-xs text-white/60">{t("Example. Each outlined box is a level the job needs.")}</p>
    </div>
  );
}
