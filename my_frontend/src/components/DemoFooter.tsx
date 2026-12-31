import { Link } from "react-router-dom";

import { t } from "../lib/i18n";

const link = "rounded outline-none hover:text-white hover:underline focus-visible:ring-3 focus-visible:ring-[#ffc94d]";

/** Under the demo's first page, the privacy policy and the terms. */
export default function DemoFooter() {
  return (
    <footer className="bg-[#0d0a2b] text-sm text-white/75">
      <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-10 sm:px-8 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p dir="ltr" className="text-lg font-bold text-white rtl:text-right">SmartTNA</p>
          <p className="max-w-xl pt-2 leading-relaxed">
            {t("All people here are invented. Visitors share this demo and it resets every night, so please don't enter real information.")}
          </p>
        </div>
        <nav aria-label={t("Legal")} className="flex flex-wrap gap-x-6 gap-y-2 font-medium">
          <Link to="/privacy" className={link}>{t("Privacy policy")}</Link>
          <Link to="/terms" className={link}>{t("Terms of use")}</Link>
          <a href="#contact" className={link}>{t("Contact us")}</a>
        </nav>
      </div>
    </footer>
  );
}
