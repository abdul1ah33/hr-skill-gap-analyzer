import { type ReactNode, useEffect, useState } from "react";
import { ArrowDown, ArrowRight, Check, Clock, EyeOff, FileText, GraduationCap, ShieldAlert, Sparkles, TrendingDown, Users } from "lucide-react";

import { reducedMotion } from "../hooks/useCountUp";
import { t } from "../lib/i18n";

// Small pictures of the app for the demo's first page. The people and numbers are examples.

const GREEN = "#10b981", AMBER = "#f59e0b", RED = "#f43f5e", PURPLE = "#6c63ff";

function Bar({ percent, color, delay = 0 }: { percent: number; color: string; delay?: number }) {
  return (
    <span className="block h-2.5 w-full overflow-hidden rounded-full bg-border">
      <span className="demo-bar-fill block h-full rounded-full" style={{ width: `${percent}%`, background: color, animationDelay: `${delay}ms` }} />
    </span>
  );
}

const team = [
  { name: t("Mona"), job: t("Storekeeper"), score: 92, color: GREEN, status: t("Ready") },
  { name: t("Karim"), job: t("Electrician"), score: 71, color: AMBER, status: t("Some gaps") },
  { name: t("Heba"), job: t("Driver"), score: 48, color: RED, status: t("Needs training") },
  { name: t("Omar"), job: t("Electrician"), score: 85, color: GREEN, status: t("Ready") },
];

function TeamTab() {
  return (
    <ul className="divide-y">
      {team.map(({ name, job, score, color, status }, index) => (
        <li key={name} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-2 py-3.5 sm:grid-cols-[1fr_1.4fr_8rem]">
          <span className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-full text-sm font-bold text-white" style={{ background: PURPLE }}>{name[0]}</span>
            <span><span className="block font-semibold">{name}</span><span className="block text-xs text-muted-foreground">{job}</span></span>
          </span>
          <span className="order-last col-span-2 flex items-center gap-3 sm:order-none sm:col-span-1">
            <Bar percent={score} color={color} delay={index * 120} />
            <span className="w-7 text-sm font-bold tabular-nums">{score}</span>
          </span>
          <span className="justify-self-end rounded-full px-2.5 py-1 text-xs font-semibold" style={{ background: `${color}22` }}>{status}</span>
        </li>
      ))}
    </ul>
  );
}

const commonGaps = [
  { skill: t("Office software"), missing: 8, total: 14 },
  { skill: t("Safety procedures"), missing: 6, total: 11 },
  { skill: t("First aid"), missing: 5, total: 12 },
  { skill: t("Stock control"), missing: 2, total: 6 },
];

function GapsTab() {
  return (
    <ul className="space-y-5 py-4">
      {commonGaps.map(({ skill, missing, total }, index) => (
        <li key={skill} className="space-y-2">
          <span className="flex justify-between gap-3 text-sm">
            <span className="font-semibold">{skill}</span>
            <span className="text-muted-foreground">{t("{{missing}} of {{total}} employees", { missing, total })}</span>
          </span>
          <Bar percent={(missing / total) * 100} color={PURPLE} delay={index * 120} />
        </li>
      ))}
    </ul>
  );
}

const alerts = [
  { name: t("Heba"), job: t("Driver"), skill: t("Defensive driving") },
  { name: t("Karim"), job: t("Electrician"), skill: t("Safety procedures") },
];

function CriticalTab() {
  return (
    <ul className="space-y-3 py-4">
      {alerts.map(({ name, job, skill }) => (
        <li key={name} className="flex items-center gap-3 rounded-xl border-2 border-red-500/30 bg-red-500/5 p-4">
          <ShieldAlert className="size-6 shrink-0 text-red-600 dark:text-red-400" />
          <span>
            <span className="block font-semibold">{skill}</span>
            <span className="block text-sm text-muted-foreground">{t("{{name}}, {{job}}, doesn't have this critical skill yet.", { name, job })}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

const tabs = [
  { icon: Users, color: PURPLE, label: t("Employees"), content: <TeamTab /> },
  { icon: TrendingDown, color: "#d6257a", label: t("Skill gaps"), content: <GapsTab /> },
  { icon: ShieldAlert, color: "#e2572b", label: t("Critical skills"), content: <CriticalTab /> },
];

/** The large app window under the headline. Its tabs change by themselves until the visitor picks one. */
export function AppWindow() {
  const [tab, setTab] = useState(0);
  const [auto, setAuto] = useState(() => !reducedMotion());

  useEffect(() => {
    if (!auto) return;
    const timer = setTimeout(() => setTab((tab + 1) % tabs.length), 4500);
    return () => clearTimeout(timer);
  }, [auto, tab]);

  return (
    <div className="relative rounded-[1.75rem] border border-white/20 bg-[#8b80f5]/40 p-3 pb-16 sm:p-8 sm:pb-0">
      <div className="overflow-hidden rounded-2xl border bg-card shadow-2xl sm:rounded-b-none sm:border-b-0">
        <div className="flex items-center gap-2 border-b px-4 py-3 sm:px-6">
          <span className="flex size-7 items-center justify-center rounded-lg text-white" style={{ background: PURPLE }}><Sparkles className="size-4" /></span>
          <span className="font-semibold">{t("Your company")}</span>
          <span className="ms-auto text-xs text-muted-foreground">{t("Example")}</span>
        </div>
        <div className="flex gap-1 overflow-x-auto border-b px-2 sm:px-4">
          {tabs.map(({ icon: Icon, color, label }, index) => (
            <button
              key={label}
              type="button"
              aria-pressed={index === tab}
              onClick={() => { setTab(index); setAuto(false); }}
              className={`flex shrink-0 items-center gap-1.5 border-b-2 px-2 py-3 text-xs font-semibold transition-colors sm:px-3 sm:text-sm ${index === tab ? "" : "border-transparent text-muted-foreground hover:text-foreground"}`}
              style={index === tab ? { borderColor: color } : undefined}
            >
              <Icon className="hidden size-4 sm:block" style={{ color }} /> {label}
            </button>
          ))}
        </div>
        <div key={tab} className="min-h-[23rem] animate-in fade-in slide-in-from-bottom-3 px-4 duration-500 sm:min-h-[19.5rem] sm:px-6">{tabs[tab].content}</div>
      </div>
      <div className="demo-float absolute end-2 -bottom-6 flex max-w-72 items-start gap-3 rounded-2xl bg-[#4c3fe0] p-4 text-sm text-white shadow-xl sm:end-[-1rem] sm:bottom-8">
        <GraduationCap className="size-6 shrink-0" />
        <span>{t("Karim has 2 gaps. The right course is ready.")}</span>
      </div>
    </div>
  );
}

function Frame({ children }: { children: ReactNode }) {
  return <div className="rounded-2xl border bg-card p-5 shadow-[0_20px_50px_-24px_rgb(28_24_80/0.45)] sm:p-6">{children}</div>;
}

export function TestPreview() {
  const answers = [t("Start the machine"), t("Switch off the power"), t("Call a colleague")];
  return (
    <Frame>
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span>{t("Question {{number}} of {{total}}", { number: 3, total: 15 })}</span>
        <span className="flex items-center gap-1.5 rounded-full bg-accent px-3 py-1 font-semibold text-accent-foreground"><Clock className="size-4" /> <span dir="ltr">12:40</span></span>
      </div>
      <p className="py-4 text-lg font-semibold">{t("What do you do first before repairing a machine?")}</p>
      <ul className="space-y-2">
        {answers.map((answer, index) => (
          <li key={answer} className={`rounded-xl border px-4 py-3 font-medium ${index === 1 ? "demo-answer" : ""}`}>{answer}</li>
        ))}
      </ul>
    </Frame>
  );
}

export function ReportPreview() {
  const skills = [
    { name: t("Reading wiring plans"), has: 1, needs: 3 },
    { name: t("Safety procedures"), has: 0, needs: 2 },
    { name: t("Electrical maintenance"), has: 2, needs: 2 },
  ];
  return (
    <Frame>
      <div className="flex items-center justify-between gap-3 pb-3">
        <span><span className="block font-semibold">{t("Karim")}</span><span className="text-sm text-muted-foreground">{t("Electrician")}</span></span>
        <span className="flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-sm font-semibold"><FileText className="size-4" /> PDF</span>
      </div>
      <ul className="space-y-2.5">
        {skills.map(({ name, has, needs }) => (
          <li key={name} className={`flex items-center justify-between gap-3 rounded-xl px-4 py-3 text-sm font-medium ${has < needs ? "bg-amber-500/12" : "bg-emerald-500/12"}`}>
            {name}
            <span className="flex gap-1" aria-hidden="true">
              {[1, 2, 3].map((level) => (
                <span key={level} className={`h-3 w-7 rounded-[4px] ${level > needs ? "" : level <= has ? "bg-[#6c63ff]" : "gap-pulse border border-dashed border-amber-500"}`} />
              ))}
            </span>
          </li>
        ))}
      </ul>
    </Frame>
  );
}

export function CoursePreview() {
  const matches = [
    { gap: t("Safety procedures"), course: t("Workplace safety course") },
    { gap: t("Reading wiring plans"), course: t("Electrical drawings course") },
  ];
  return (
    <Frame>
      <ul className="space-y-4">
        {matches.map(({ gap, course }) => (
          <li key={gap} className="grid items-center gap-2 sm:grid-cols-[1fr_auto_1.2fr]">
            <span className="rounded-xl bg-amber-500/12 px-4 py-3 text-sm font-medium">{gap}</span>
            <span className="justify-self-center text-muted-foreground"><ArrowDown className="size-5 sm:hidden" /><ArrowRight className="hidden size-5 sm:block" /></span>
            <span className="flex items-center gap-2.5 rounded-xl bg-emerald-500/12 px-4 py-3 text-sm font-semibold"><GraduationCap className="size-5 shrink-0 text-[#059669]" /> {course}</span>
          </li>
        ))}
      </ul>
    </Frame>
  );
}

export function CvPreview() {
  return (
    <Frame>
      <div className="flex items-center gap-3 rounded-xl border border-dashed px-4 py-3">
        <FileText className="size-6 text-[#d6257a]" /> <span dir="ltr" className="text-sm font-semibold">cv.pdf</span>
        <span className="ms-auto flex items-center gap-1.5 text-xs text-muted-foreground"><EyeOff className="size-4" /> {t("Personal details hidden")}</span>
      </div>
      <p className="pt-4 pb-3 text-sm text-muted-foreground">{t("Skills found")}</p>
      <ul className="flex flex-wrap gap-2">
        {[t("Stock control"), t("Warehouse work"), t("Office software"), t("Safe storage")].map((skill, index) => (
          <li key={skill} className="demo-pop flex items-center gap-1.5 rounded-full bg-accent px-3 py-1.5 text-sm font-semibold text-accent-foreground" style={{ animationDelay: `${index * 250}ms` }}>
            <Check className="size-4" /> {skill}
          </li>
        ))}
      </ul>
    </Frame>
  );
}
