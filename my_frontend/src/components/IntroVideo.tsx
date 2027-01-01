import { useRef, useState } from "react";
import { Play } from "lucide-react";

import { language, t } from "../lib/i18n";
import { BASE } from "../lib/site";

// Where each stage starts in public/introduction.mp4, in seconds
const stages = [
  { start: 78, title: t("Test the employee") },
  { start: 119, title: t("Measure readiness") },
  { start: 143, title: t("Find the gaps") },
  { start: 168, title: t("Choose the training") },
];

const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

/** The introduction video. Nothing is downloaded until the visitor plays it. */
export default function IntroVideo() {
  const video = useRef<HTMLVideoElement>(null);
  const [started, setStarted] = useState(false);
  const [time, setTime] = useState(0);
  const current = stages.findLastIndex(({ start }) => time >= start);

  function play(from?: number) {
    if (!video.current) return;
    if (from !== undefined) {
      video.current.currentTime = from;
      setTime(from);
    }
    setStarted(true);
    // Rejected when the visitor pauses while it is still loading
    video.current.play().catch(() => undefined);
    video.current.focus({ preventScroll: true });
  }

  return (
    <div>
      <div className="relative overflow-hidden rounded-2xl bg-[#0f0c2e] shadow-[0_30px_80px_-30px_rgb(28_24_80/0.7)] ring-1 ring-[#d99a2b]/50 sm:rounded-3xl">
        <video
          ref={video}
          src={`${BASE}/introduction.mp4`}
          poster={`${BASE}/introduction.jpg`}
          preload="none"
          playsInline
          controls={started}
          onTimeUpdate={(event) => setTime(event.currentTarget.currentTime)}
          aria-label={t("Introduction to SmartTNA")}
          className="block aspect-video w-full outline-none"
        />
        {!started && (
          <button type="button" onClick={() => play()} className="group absolute inset-0 flex items-end justify-center pb-3 sm:pb-[7%] outline-none" aria-label={t("Play the video")}>
            <span className="demo-gold flex items-center gap-2.5 rounded-full px-5 py-2 font-semibold transition-transform group-hover:scale-105 group-focus-visible:ring-4 group-focus-visible:ring-white sm:px-8 sm:py-4 sm:text-lg">
              <Play className="size-5 fill-current" /> {t("Play the video")}
              <span dir="ltr" className="font-normal tabular-nums">3:49</span>
            </span>
          </button>
        )}
      </div>
      <ol className="grid grid-cols-2 gap-2.5 pt-4 sm:gap-3 lg:grid-cols-4">
        {stages.map(({ start, title }, index) => (
          <li key={start}>
            <button
              type="button"
              onClick={() => play(start)}
              aria-current={index === current ? "step" : undefined}
              className="flex h-full w-full flex-col gap-1 rounded-2xl border bg-[#fffdf8] px-4 py-3 text-start outline-none transition-colors hover:border-[#d99a2b] focus-visible:ring-3 focus-visible:ring-[#d99a2b] aria-[current=step]:border-[#d99a2b] aria-[current=step]:bg-[#fff1d2] dark:bg-card dark:aria-[current=step]:bg-[#d99a2b]/20"
            >
              <span dir="ltr" className="self-start text-sm font-semibold text-[#94640c] tabular-nums rtl:self-start dark:text-[#ffc94d]">{clock(start)}</span>
              <span className="font-semibold">{title}</span>
            </button>
          </li>
        ))}
      </ol>
      {language === "en" && <p className="pt-4 text-center text-sm text-muted-foreground">{t("The video is in Arabic.")}</p>}
    </div>
  );
}
