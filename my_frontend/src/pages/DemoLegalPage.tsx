import { type ReactNode, useEffect } from "react";
import { ArrowLeft } from "lucide-react";
import { Link } from "react-router-dom";

import DemoFooter from "../components/DemoFooter";
import LanguageButton from "../components/LanguageButton";
import { EMAIL, PHONE } from "../lib/contact";
import { t } from "../lib/i18n";

interface Section {
  title: string;
  points: string[];
}

// Describes what the demo really does: app/demo/router.py, app/demo/ai_limits.py. Keep them in step.
const privacy: Section[] = [
  { title: t("What this policy covers"), points: [
    t("This policy is about this public demo website. A company that uses its own copy of SmartTNA gets a separate agreement about its employees' data."),
  ] },
  { title: t("What we collect"), points: [
    t("You don't need an account, and we don't ask for your name, email or phone number to try the demo."),
    t("If you try it as an employee, we save the job you choose, your test answers and your results under a guest number."),
    t("If you try it as HR, we save the changes you make, such as a skill level."),
    t("The server uses your network address (IP address) to limit how often the demo can be used. It can also appear in technical logs with the pages that were opened."),
    t("If you call or email us, we receive the contact details and the message you send."),
  ] },
  { title: t("Who can see it"), points: [
    t("All visitors share the same sample company. Anyone who opens the HR side can see guest results and changes, so please don't enter real information about anyone."),
  ] },
  { title: t("The AI service"), points: [
    t("Some features send data to Google Gemini: job titles, skills and levels, including the test results of guests, and the text of the sample CVs. Google may use this data to improve its products."),
    t("The demo only accepts its own invented CVs, so your CV can't be uploaded."),
  ] },
  { title: t("Where the data is and how long we keep it"), points: [
    t("The demo runs on a Microsoft Azure server in Spain."),
    t("Everything visitors add to the demo is deleted every night."),
    t("Technical logs are kept only as long as we need them to run and protect the website. We keep messages you send us for as long as we need them to answer you."),
  ] },
  { title: t("Cookies and storage in your browser"), points: [
    t("The demo uses no advertising or tracking cookies. Your browser stores your language, your light or dark setting and your demo sign-in, so the website works. You can clear them in your browser at any time."),
  ] },
  { title: t("Your rights"), points: [
    t("You can ask us what we hold about you, and ask us to correct or delete it. Use the contact details below."),
  ] },
];

const terms: Section[] = [
  { title: t("Using the demo"), points: [
    t("The demo is free and lets companies try SmartTNA. By using it, you agree to these terms. If you don't agree, please don't use it."),
    t("The company, employees and results are samples. The demo can change, reset or stop at any time."),
  ] },
  { title: t("What we ask of you"), points: [
    t("Don't enter real names, personal details or confidential company information."),
    t("Don't try to break into the website, overload it or get around its limits."),
    t("Don't copy, sell or publish the test questions or other content without written permission."),
  ] },
  { title: t("Test results and AI"), points: [
    t("Results, reports and course suggestions in the demo are examples. Parts of them are written by AI and can be wrong."),
    t("Don't use them to make decisions about hiring, promotion or dismissal of a real person."),
  ] },
  { title: t("Ownership"), points: [
    t("The app, its design and its content belong to SmartTNA or to those who allowed us to use them. Trying the demo doesn't give you rights to them."),
  ] },
  { title: t("Our responsibility"), points: [
    t("The demo is offered as it is, without a promise that it is always available or free of mistakes. As far as the law allows, we aren't responsible for losses caused by using it."),
  ] },
  { title: t("Private trials and paid use"), points: [
    t("A private trial or a paid copy has its own written agreement, which applies instead of these terms."),
  ] },
  { title: t("Law and changes"), points: [
    t("These terms follow the laws of Egypt. We can update them, and the date at the top shows the latest version."),
  ] },
];

function Contact(): ReactNode {
  const link = "font-semibold text-[#4338ca] underline underline-offset-4 dark:text-[#a78bfa]";
  return (
    <section id="contact" className="rounded-2xl border bg-[#fffdf8] p-6 dark:bg-card">
      <h2 className="text-xl font-bold">{t("Contact us")}</h2>
      <p className="flex flex-col gap-2 pt-3 sm:flex-row sm:gap-6">
        <a href={`tel:${PHONE}`} dir="ltr" className={`self-start ${link}`}>{PHONE}</a>
        <a href={`mailto:${EMAIL}`} dir="ltr" className={`self-start text-sm wrap-anywhere sm:text-base ${link}`}>{EMAIL}</a>
      </p>
    </section>
  );
}

/** The demo's privacy policy and terms of use. */
export default function DemoLegalPage({ page }: { page: "privacy" | "terms" }) {
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [page]);

  return (
    <div className="flex min-h-screen flex-col bg-[#f9f5ec] dark:bg-background">
      <header className="bg-[#100c33] text-white">
        <div className="mx-auto flex h-16 max-w-3xl items-center justify-between gap-3 px-4 sm:px-8">
          <Link to="/login" className="flex items-center gap-2 rounded font-semibold outline-none focus-visible:ring-3 focus-visible:ring-[#ffc94d]">
            <ArrowLeft className="size-4.5" /> {t("Back to the home page")}
          </Link>
          <div className="[&_button]:border-white/25! [&_button]:bg-white/10 [&_button]:text-white! [&_button:hover]:bg-white/20 [&_svg]:text-white!"><LanguageButton /></div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-3xl flex-1 space-y-9 px-4 py-12 sm:px-8 sm:py-16">
        <div>
          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl rtl:leading-snug">{page === "privacy" ? t("Privacy policy") : t("Terms of use")}</h1>
          <p className="pt-3 text-muted-foreground">{t("Last updated: 31 December 2026")}</p>
        </div>
        {(page === "privacy" ? privacy : terms).map(({ title, points }) => (
          <section key={title}>
            <h2 className="text-xl font-bold sm:text-2xl">{title}</h2>
            <ul className={`grid gap-2.5 pt-3 text-lg leading-relaxed text-foreground/80 ${points.length > 1 ? "list-disc ps-5 marker:text-[#d99a2b]" : ""}`}>{points.map((text) => <li key={text}>{text}</li>)}</ul>
          </section>
        ))}
        <Contact />
      </main>
      <DemoFooter />
    </div>
  );
}
