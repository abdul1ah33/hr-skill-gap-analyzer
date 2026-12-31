import { type CSSProperties, type FormEvent, type ReactNode, useEffect, useState } from "react";
import { ArrowRight, Check, CircleCheck, ClipboardCheck, FileText, Mail, Phone, Play, Plus, SearchCheck, Sparkles } from "lucide-react";

import { AppWindow, CoursePreview, CvPreview, ReportPreview, TestPreview } from "../components/DemoPreviews";
import DemoFooter from "../components/DemoFooter";
import IntroVideo from "../components/IntroVideo";
import LanguageButton from "../components/LanguageButton";
import LiveGapCheck from "../components/LiveGapCheck";
import SkillBlocks from "../components/SkillBlocks";
import { useCountUp } from "../hooks/useCountUp";
import { useScrollShow, useSeen } from "../hooks/useScrollShow";
import { getErrorMessage } from "../lib/apiError";
import { EMAIL, PHONE } from "../lib/contact";
import { language, t } from "../lib/i18n";
import { getDemoInfo, openAsEmployee, openAsHr, type DemoInfo } from "../services/demoService";

const DEFAULT_JOB = "Storekeeper";

const features = [
  { title: t("Test the skills each job needs"), text: t("Employees answer short questions about their own job, in Arabic or English, on a computer or a phone."), side: "employee", color: "#3a2fa8", preview: <TestPreview /> },
  { title: t("See every gap at a glance"), text: t("Each skill is compared with the level the job needs. Download the full report as a PDF."), side: "hr", color: "#1c1850", preview: <ReportPreview /> },
  { title: t("Send people to the right course"), text: t("Every gap is matched with a course from your own training list, so the budget goes where it helps."), side: "hr", color: "#4c3fe0", preview: <CoursePreview /> },
  { title: t("Add people from their CV"), text: t("Upload an English CV and the AI lists the skills it finds. Phone numbers, emails and other personal details are hidden first."), side: "hr", color: "#14245c", preview: <CvPreview /> },
] as const;

const steps = [
  { icon: ClipboardCheck, style: "bg-[#1c1850] text-white", title: t("Test"), text: t("Each employee takes a short test about the skills their own job needs.") },
  { icon: SearchCheck, style: "bg-[#4338ca] text-white", title: t("Compare"), text: t("The app compares the results with the job and shows what is missing.") },
  { icon: FileText, style: "demo-gold", title: t("Improve"), text: t("HR gets a clear report with next steps and matching courses.") },
];

const hrSees = [t("Who is ready for their job, and who isn't"), t("A gap report you can download as a PDF"), t("Courses that match each gap")];

const promises = [t("Free to try"), t("No sign-up needed"), t("Arabic and English")];

const questions = [
  { question: t("Can we use our own jobs and courses?"), answer: t("Yes. HR sets the skills and levels each job needs, and the suggestions come from your own list of courses.") },
  { question: t("How long does a test take?"), answer: t("The first part has 5 questions for each skill and allows one minute per question. The second part, soft skills, takes about 20 minutes.") },
  { question: t("Can employees take the test on a phone?"), answer: t("Yes. The whole website works on phones, tablets and computers.") },
  { question: t("Does it work in Arabic?"), answer: t("Yes. The website, the tests and the reports are in Arabic and English. Only CV upload needs an English CV for now.") },
  { question: t("Who decides what happens after a test?"), answer: t("HR does. The app shows the gaps and suggests next steps, and people make the decision.") },
];

const button =
  "inline-flex min-h-12 items-center justify-center gap-2 rounded-full px-6 py-2 text-base font-semibold outline-none transition-transform hover:-translate-y-0.5 active:translate-y-0 focus-visible:ring-3 focus-visible:ring-[#a78bfa] disabled:pointer-events-none disabled:opacity-60";
const container = "mx-auto max-w-7xl px-4 sm:px-8";

function BigHeading({ children }: { children: ReactNode }) {
  return (
    <h2 data-show="up" className="max-w-4xl justify-self-center text-center text-3xl leading-tight font-bold tracking-tight sm:text-5xl sm:leading-tight rtl:leading-snug">
      {children}
    </h2>
  );
}

/** A number that counts up when it is scrolled into view. */
function Fact({ value, label }: { value: number; label: string }) {
  const [ref, seen] = useSeen<HTMLDivElement>();
  const shown = useCountUp(seen ? value : 0, 1400);
  return (
    <div ref={ref} className="flex flex-col-reverse px-4 text-center sm:not-first:border-s">
      <dt className="pt-1.5 text-muted-foreground">{label}</dt>
      <dd className="text-4xl leading-none font-bold text-[#94640c] tabular-nums sm:text-5xl dark:text-[#ffc94d]">{shown}</dd>
    </div>
  );
}

/** The first page of the demo, in place of the login page. */
export default function DemoPage() {
  const page = useScrollShow<HTMLDivElement>();
  const [info, setInfo] = useState<DemoInfo | null>(null);
  const [job, setJob] = useState("");
  const [opening, setOpening] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getDemoInfo()
      .then((data) => {
        setInfo(data);
        setJob(String((data.jobs.find((j) => j.title === DEFAULT_JOB) ?? data.jobs[0]).id));
      })
      .catch((err) => setError(getErrorMessage(err, t("The demo could not be opened. Please try again."))));
  }, []);

  async function open(start: () => Promise<void>) {
    setOpening(true);
    setError("");
    try {
      await start();
    } catch (err) {
      setError(getErrorMessage(err, t("The demo could not be opened. Please try again.")));
      setOpening(false);
    }
  }

  const arrow = <ArrowRight className="size-4.5 shrink-0" />;
  const ready = info !== null && !opening;
  const openHr = () => open(openAsHr);
  const startTest = () => open(() => openAsEmployee(Number(job)));

  return (
    // index.css gives headings the page's text color and paragraphs no margin
    <div ref={page} className="min-h-screen overflow-x-clip bg-[#f9f5ec] dark:bg-background">
      <header className="sticky top-0 z-30 border-b border-white/10 bg-[#100c33] text-white">
        <span className="demo-progress absolute inset-x-0 bottom-0 h-0.5 bg-[#ffc94d]" />
        <div className={`${container} flex h-16 items-center gap-3`}>
          <span className="hidden size-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#6c63ff] to-[#d6257a] text-white min-[400px]:flex"><Sparkles className="size-5" /></span>
          <span dir="ltr" className="font-bold sm:text-lg">SmartTNA</span>
          <nav className="ms-8 hidden gap-1 text-sm font-medium lg:flex">
            {[["#start", t("Start here")], ["#features", t("Features")], ["#how", t("How it works")], ["#questions", t("Questions")], ["#contact", t("Contact us")]].map(([href, label]) => (
              <a key={href} href={href} className="rounded-lg px-3 py-2 text-white/75 transition-colors hover:bg-white/10 hover:text-white">{label}</a>
            ))}
          </nav>
          <div className="ms-auto flex items-center gap-2">
            <div className="[&_button]:border-white/25! [&_button]:bg-white/10 [&_button]:text-white! [&_button:hover]:bg-white/20 [&_svg]:text-white!"><LanguageButton /></div>
            <button type="button" disabled={!ready} onClick={openHr} className={`${button} demo-gold min-h-10! px-4! text-sm! whitespace-nowrap sm:px-5!`}>
              <span className="sm:hidden">{t("Try it")}</span><span className="hidden sm:inline">{t("Open the demo")}</span>
            </button>
          </div>
        </div>
      </header>

      {error && <p role="alert" className="sticky top-16 z-20 bg-[#b91c1c] px-4 py-3 text-center text-sm font-medium text-white">{error}</p>}

      <main>
        <section className="demo-hero relative overflow-hidden pb-56 text-white sm:pb-72">
          <span className="demo-cubes absolute inset-0" />
          <span className="demo-glow end-[-6rem] top-[-8rem] bg-[#6c63ff]" />
          <span className="demo-glow start-[-16rem] bottom-[-14rem] bg-[#b9791a] opacity-35! [animation-delay:-7s]" />
          <div className={`${container} relative grid items-center gap-x-6 gap-y-4 pt-12 lg:min-h-[38rem] lg:grid-cols-[1fr_1.05fr] lg:pt-6`}>
            <div className="animate-in fade-in slide-in-from-bottom-6 duration-700">
              <h1 className="text-[2.6rem] leading-[1.08] font-bold tracking-tight text-white! sm:text-6xl xl:text-7xl rtl:leading-[1.35] rtl:xl:text-6xl">
                {t("Know which skills")} <span className="demo-gold-text">{t("your team is missing")}</span>
              </h1>
              <p className="max-w-xl pt-5 text-lg leading-relaxed text-white/80 xl:text-xl">
                {t("Test your employees, see every gap in seconds, and know which course fixes it.")}
              </p>
              <div className="flex flex-col gap-3 pt-8 whitespace-nowrap sm:flex-row sm:flex-wrap">
                <button type="button" disabled={!ready} onClick={openHr} className={`${button} demo-gold`}>{opening ? t("Opening…") : t("Open the demo")} {arrow}</button>
                <a href="#start" className={`${button} border border-white/35 text-white hover:bg-white/10`}>{t("Take a sample test")}</a>
                <a href="#video" className={`${button} px-4! text-white hover:bg-white/10`}><Play className="size-4.5 fill-current text-[#ffc94d]" /> {t("Watch the video")}</a>
              </div>
              <ul className="flex flex-wrap gap-x-6 gap-y-2 pt-6 text-sm text-white/80">
                {promises.map((text) => <li key={text} className="flex items-center gap-2"><Check className="size-4 text-[#ffc94d]" /> {text}</li>)}
              </ul>
            </div>
            <SkillBlocks className="demo-drift-up h-80 sm:h-[28rem] lg:h-[35rem]" />
          </div>
        </section>
        <div className={`${container} animate-in fade-in slide-in-from-bottom-12 fill-mode-both relative -mt-44 delay-200 duration-700 sm:-mt-56`}><div className="demo-lean"><AppWindow /></div></div>

        <section className={`${container} pt-6`}>
          <h2 className="sr-only">{t("What's in this demo")}</h2>
          <dl data-show="up" className="grid grid-cols-2 gap-y-6 rounded-3xl border bg-[#fffdf8] py-7 shadow-[0_24px_60px_-40px_rgb(28_24_80/0.6)] sm:grid-cols-4 dark:bg-card">
            {[
              { value: info?.jobs.length ?? 0, label: t("jobs to try") },
              { value: 20, label: t("sample employees") },
              { value: 8, label: t("soft skills") },
              { value: 2, label: t("languages") },
            ].map(({ value, label }) => <Fact key={label} value={value} label={label} />)}
          </dl>
        </section>

        <section id="video" className="mx-auto grid max-w-5xl scroll-mt-16 px-4 pt-16 sm:px-8 sm:pt-24">
          <BigHeading>{t("See how it works in 4 minutes")}</BigHeading>
          <div data-show="grow" className="pt-8 sm:pt-12"><IntroVideo /></div>
        </section>

        <section id="start" className="mt-20 grid scroll-mt-16 bg-[#15113f] text-white lg:grid-cols-2">
          <form
            onSubmit={(event: FormEvent) => { event.preventDefault(); void startTest(); }}
            data-show="start"
            className="flex flex-col px-4 py-14 sm:px-8 lg:ms-auto lg:w-full lg:max-w-[40rem] lg:pe-14"
          >
            <h2 className="text-3xl font-bold text-white!">{t("I'm an employee")}</h2>
            <p className="pt-3 leading-relaxed text-white/80">{t("Take a short test for a job you know, then see your result the way HR sees it.")}</p>
            <label className="flex-1 pt-6 pb-6 text-sm font-semibold text-[#ffc94d]">
              {t("Choose a job")}
              <select
                value={job} onChange={(event) => setJob(event.target.value)} disabled={!info}
                className="mt-2 h-12 w-full rounded-xl border bg-white px-3 text-base font-medium text-[#14245c] outline-none focus-visible:ring-3 focus-visible:ring-[#ffc94d]"
              >
                {info?.jobs.map((j) => <option key={j.id} value={j.id}>{language === "ar" ? j.title_ar : j.title}</option>)}
              </select>
            </label>
            <button type="submit" disabled={!ready} className={`${button} demo-gold`}>{t("Start the test")} {arrow}</button>
          </form>
          <div className="bg-gradient-to-br from-[#4c3fe0] to-[#2b2182]">
            <div data-show="end" className="flex h-full flex-col px-4 py-14 sm:px-8 lg:max-w-[40rem] lg:ps-14">
              <h2 className="text-3xl font-bold text-white!">{t("I'm in HR")}</h2>
              <p className="pt-3 leading-relaxed text-white/85">{t("Look around a sample company with 20 invented employees.")}</p>
              <ul className="flex-1 space-y-2.5 pt-6 pb-6">
                {hrSees.map((text) => <li key={text} className="flex items-center gap-2.5 font-medium"><CircleCheck className="size-5 shrink-0 text-[#ffc94d]" /> {text}</li>)}
              </ul>
              <button type="button" disabled={!ready} onClick={openHr} className={`${button} bg-white text-[#14245c]`}>{t("Open the HR side")} {arrow}</button>
            </div>
          </div>
        </section>

        <section id="features" className={`${container} scroll-mt-16 pt-20 sm:pt-28`}>
          <div className="grid"><BigHeading>{t("Everything you need to close skill gaps")}</BigHeading></div>
          <div className="pt-6 sm:pt-12">
            {features.map(({ title, text, side, color, preview }, index) => (
              <div key={title} style={{ "--place": index } as CSSProperties} className="demo-stack mb-6 grid items-stretch overflow-hidden rounded-[2rem] bg-card shadow-[0_24px_60px_-36px_rgb(28_24_80/0.5)] lg:grid-cols-2">
                <div data-show={index % 2 ? "end" : "start"} className={`self-center p-6 sm:p-12 ${index % 2 ? "lg:order-last" : ""}`}>
                  <h3 className="text-2xl leading-tight font-bold sm:text-4xl sm:leading-tight">{title}</h3>
                  <p className="pt-4 pb-6 text-lg leading-relaxed text-muted-foreground">{text}</p>
                  <button type="button" disabled={!ready} onClick={side === "hr" ? openHr : startTest} className={`${button} border bg-muted`}>
                    {side === "hr" ? t("See it as HR") : t("Start the test")} {arrow}
                  </button>
                </div>
                <div className="relative flex items-center overflow-hidden px-4 py-10 sm:px-12 sm:py-16" style={{ background: color }}>
                  <span className="demo-cubes absolute inset-0" />
                  <div data-show="pop" className="relative w-full text-foreground"><div className="demo-tilt">{preview}</div></div>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className={`${container} pt-8`}>
          <div data-show="grow" className="relative overflow-hidden rounded-3xl bg-[#0f0c2e] px-3 py-7 text-white sm:p-10">
            <span className="demo-glow end-[-6rem] top-[-14rem] bg-[#b9791a] opacity-45!" />
            <span className="demo-glow end-[-14rem] bottom-[-20rem] bg-[#6c63ff] [animation-delay:-7s]" />
            <div className="relative grid items-center gap-8 lg:grid-cols-[1fr_1.15fr] lg:gap-14">
              <div className="px-2 sm:px-0">
                <h2 className="text-3xl leading-tight font-bold text-white! sm:text-4xl">{t("Watch a skill gap close")}</h2>
                <p className="pt-4 pb-6 text-lg leading-relaxed text-white/80">{t("Pick a job and see how one employee goes from missing skills to ready for the job.")}</p>
                <button type="button" disabled={!ready} onClick={openHr} className={`${button} bg-white text-[#14245c]`}>{t("Open the demo")} {arrow}</button>
              </div>
              <LiveGapCheck />
            </div>
          </div>
        </section>

        <section id="how" className={`${container} scroll-mt-16 py-20 sm:py-28`}>
          <div className="grid"><BigHeading>{t("From test to training plan in three steps")}</BigHeading></div>
          <ol data-show="list" className="mt-8 grid overflow-hidden rounded-3xl md:mt-12 md:grid-cols-3">
            {steps.map(({ icon: Icon, style, title, text }, index) => (
              <li key={title} className={`p-7 sm:p-9 ${style}`}>
                <div className="flex items-start justify-between">
                  <Icon className="size-10" strokeWidth={1.75} />
                  <span className="text-5xl leading-none font-bold opacity-50" aria-hidden="true">{index + 1}</span>
                </div>
                <h3 className="pt-8 text-2xl font-bold text-inherit! md:pt-16">{title}</h3>
                <p className="pt-2 leading-relaxed">{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="questions" className={`${container} grid scroll-mt-16 gap-8 pb-20 sm:pb-28 lg:grid-cols-[1fr_1.5fr] lg:gap-14`}>
          <h2 data-show="start" className="text-3xl leading-tight font-bold tracking-tight sm:text-5xl sm:leading-tight rtl:leading-snug">{t("Common questions")}</h2>
          <ul data-show="list" className="space-y-3">
            {questions.map(({ question, answer }, index) => (
              <li key={question}>
                <details name="question" open={index === 0} className="group rounded-2xl border bg-[#fffdf8] open:border-[#d99a2b] dark:bg-card">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 rounded-2xl px-5 py-4 text-lg font-semibold outline-none focus-visible:ring-3 focus-visible:ring-[#d99a2b] [&::-webkit-details-marker]:hidden">
                    {question}
                    <span className="demo-gold flex size-8 shrink-0 items-center justify-center rounded-full"><Plus className="size-4.5 transition-transform group-open:rotate-45" /></span>
                  </summary>
                  <p className="px-5 pb-5 leading-relaxed text-muted-foreground">{answer}</p>
                </details>
              </li>
            ))}
          </ul>
        </section>

        <section className="p-3 sm:p-5">
          <div data-show="grow" className="demo-end relative overflow-hidden rounded-[2rem] px-4 py-20 text-center text-white sm:py-28">
            <span className="demo-cubes absolute inset-0" />
            <span className="demo-glow start-1/2 top-[-22rem] -ms-[17rem] bg-[#d99a2b] opacity-50!" />
            <h2 className="relative text-3xl leading-tight font-bold text-white! sm:text-5xl sm:leading-tight rtl:leading-snug">{t("Find your first skill gap today")}</h2>
            <div className="relative flex flex-col justify-center gap-3 pt-8 sm:flex-row">
              <button type="button" disabled={!ready} onClick={openHr} className={`${button} demo-gold`}>{t("Open the demo")} {arrow}</button>
              <a href="#contact" className={`${button} border border-white/60 text-white hover:bg-white/10`}>{t("Ask for a private trial")}</a>
            </div>
            <p className="relative pt-4 text-sm text-white/75">{t("Free to try. No sign-up needed.")}</p>
          </div>
        </section>

        <section id="contact" className={`${container} grid scroll-mt-16 items-center gap-8 py-16 sm:py-24 lg:grid-cols-[1fr_1.5fr] lg:gap-14`}>
          <div data-show="start">
            <h2 className="text-3xl leading-tight font-bold tracking-tight sm:text-5xl sm:leading-tight rtl:leading-snug">{t("Contact us")}</h2>
            <p className="pt-4 text-lg leading-relaxed text-muted-foreground">{t("Ask a question, or ask for a private trial for your company.")}</p>
          </div>
          <ul data-show="list" className="space-y-3">
            {[
              { icon: Phone, label: t("Call us"), value: PHONE, href: `tel:${PHONE}` },
              { icon: Mail, label: t("Email us"), value: EMAIL, href: `mailto:${EMAIL}` },
            ].map(({ icon: Icon, label, value, href }) => (
              <li key={href}>
                <a href={href} className="flex items-center gap-4 rounded-2xl border bg-[#fffdf8] p-5 outline-none transition-colors hover:border-[#d99a2b] focus-visible:ring-3 focus-visible:ring-[#d99a2b] sm:p-6 dark:bg-card">
                  <span className="demo-gold flex size-12 shrink-0 items-center justify-center rounded-full"><Icon className="size-5.5" /></span>
                  <span className="min-w-0">
                    <span className="block text-sm text-muted-foreground">{label}</span>
                    <bdi dir="ltr" className="block text-base font-semibold wrap-anywhere sm:text-xl">{value}</bdi>
                  </span>
                </a>
              </li>
            ))}
          </ul>
        </section>
      </main>

      <DemoFooter />
    </div>
  );
}
