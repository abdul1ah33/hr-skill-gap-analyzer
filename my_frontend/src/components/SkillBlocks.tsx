import { useEffect, useRef, useState } from "react";

import { reducedMotion } from "../hooks/useCountUp";
import { t } from "../lib/i18n";

const SIZE = 8; // blocks along each side
const GAPS = ["1,5", "5,1", "3,3", "6,4", "3,7", "6,7"]; // in the order they are closed

// One round, in seconds: the blocks fall in one by one, stay, then sink again
const FIRST = 2, EVERY = 1.1, FALL = 0.65, STAY = 3.5, SINK = 0.9;
const FULL = FIRST + GAPS.length * EVERY + STAY;
const ROUND = FULL + SINK;

type Faces = [top: string, left: string, right: string];
const LEVELS: Faces[] = [
  ["#5b50d6", "#3a319c", "#2b2478"],
  ["#7c70f5", "#4d42c4", "#393096"],
  ["#a79dff", "#6a5eea", "#4f44c0"],
];
const GOLD: Faces = ["#ffd876", "#eda52a", "#c67d12"];

const clamp = (value: number) => Math.min(Math.max(value, 0), 1);

/** Blocks in front of a gap stay low, so the gap can be seen. */
function levelAt(i: number, j: number) {
  const hidesGap = [[1, 0], [0, 1], [1, 1], [2, 1], [1, 2], [2, 2]].some(([di, dj]) => GAPS.includes(`${i - di},${j - dj}`));
  return hidesGap ? 0 : (i * i + j * 5 + ((i * j) % 4)) % 3;
}

/** A field of skill blocks with holes in it. Gold blocks drop in and close the gaps. */
export default function SkillBlocks({ className = "" }: { className?: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [closed, setClosed] = useState(0);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const still = reducedMotion();
    let width = 0, height = 0, frame = 0, start = 0;
    let pointer: { x: number; y: number } | null = null;
    const lifts = new Map<string, number>();

    function face(points: number[][], color: string) {
      ctx!.beginPath();
      points.forEach(([x, y], index) => (index ? ctx!.lineTo(x, y) : ctx!.moveTo(x, y)));
      ctx!.closePath();
      ctx!.fillStyle = color;
      ctx!.fill();
    }

    function draw(seconds: number) {
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      ctx!.setTransform(ratio, 0, 0, ratio, 0, 0);
      ctx!.clearRect(0, 0, width, height);
      const half = Math.min(width / (SIZE * 2 + 0.5), height / (SIZE + 4.2)); // half a block's width
      const quarter = half / 2, unit = half * 0.72;
      const left = width / 2, top = height / 2 - (SIZE * half) / 2 + unit * 1.3;
      const round = seconds % ROUND;

      for (let sum = 0; sum <= 2 * (SIZE - 1); sum++) {
        for (let i = Math.max(0, sum - SIZE + 1); i <= Math.min(sum, SIZE - 1); i++) {
          const j = sum - i, key = `${i},${j}`;
          const x = left + (i - j) * half, ground = top + (i + j) * quarter;
          const level = levelAt(i, j), gap = GAPS.indexOf(key);

          // Blocks rise at the start, breathe a little, and lift under the pointer
          const near = pointer ? clamp(1 - Math.hypot(pointer.x - x, (pointer.y - ground) * 1.6) / (half * 3)) : 0;
          const lift = (lifts.get(key) ?? 0) + (near - (lifts.get(key) ?? 0)) * 0.12;
          lifts.set(key, lift);
          const rise = 1 - (1 - clamp((seconds - sum * 0.06) / 0.8)) ** 3;
          let tall = (level + 1 + Math.sin(seconds * 1.1 + (i - j) * 0.7) * 0.12) * unit * rise + lift * unit;
          let raised = 0, faces = LEVELS[level], glow = 0;

          if (gap >= 0) {
            const need = 2 * unit;
            // The hole: a gold outline on the ground
            const pulse = 0.55 + Math.sin(seconds * 3 + gap) * 0.25;
            ctx!.beginPath();
            ctx!.moveTo(x, ground - quarter * 0.9); ctx!.lineTo(x + half * 0.9, ground);
            ctx!.lineTo(x, ground + quarter * 0.9); ctx!.lineTo(x - half * 0.9, ground);
            ctx!.closePath();
            ctx!.fillStyle = `rgb(255 201 77 / ${0.16 * rise})`;
            ctx!.fill();
            ctx!.setLineDash([4, 4]);
            ctx!.strokeStyle = `rgb(255 201 77 / ${pulse * rise})`;
            ctx!.lineWidth = 1.5;
            ctx!.stroke();
            ctx!.setLineDash([]);

            const since = round - (FIRST + gap * EVERY);
            if (since < 0) continue;
            const fall = clamp(since / FALL);
            raised = (1 - fall ** 2) * unit * 7;
            tall = need * (1 - clamp((round - FULL) / SINK)) + lift * unit;
            if (tall < 1) continue;
            faces = GOLD;
            ctx!.globalAlpha = clamp(since / 0.25);
            glow = fall === 1 ? 1 - clamp((since - FALL) / 0.7) : 0;
          }

          const w = half * 0.94, q = quarter * 0.94, base = ground - raised, roof = base - tall;
          face([[x - w, roof], [x, roof + q], [x, base + q], [x - w, base]], faces[1]);
          face([[x + w, roof], [x, roof + q], [x, base + q], [x + w, base]], faces[2]);
          face([[x, roof - q], [x + w, roof], [x, roof + q], [x - w, roof]], faces[0]);
          if (glow > 0) {
            // A ring runs out from a block that has just landed
            ctx!.beginPath();
            const size = 1 + (1 - glow) * 1.6;
            ctx!.ellipse(x, roof, w * size, q * size, 0, 0, Math.PI * 2);
            ctx!.strokeStyle = `rgb(255 224 140 / ${glow})`;
            ctx!.lineWidth = 2;
            ctx!.stroke();
          }
          ctx!.globalAlpha = 1;
        }
      }
      setClosed(round > FULL ? 0 : GAPS.filter((_, gap) => round >= FIRST + gap * EVERY + FALL).length);
    }

    // A quiet picture for people who don't want movement: half of the gaps closed
    const stillAt = FIRST + 3 * EVERY - 0.05;
    function step(now: number) {
      start ||= now;
      draw((now - start) / 1000);
      frame = requestAnimationFrame(step);
    }

    const resize = new ResizeObserver(() => {
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      canvas.width = width * ratio;
      canvas.height = height * ratio;
      if (still) draw(stillAt);
    });
    resize.observe(canvas);

    // Only moves while it can be seen
    const seen = new IntersectionObserver(([entry]) => {
      cancelAnimationFrame(frame);
      if (entry.isIntersecting && !still) frame = requestAnimationFrame(step);
    });
    seen.observe(canvas);

    function move(event: PointerEvent) {
      if (event.pointerType !== "mouse") return;
      const box = canvas!.getBoundingClientRect();
      pointer = { x: event.clientX - box.left, y: event.clientY - box.top };
    }
    window.addEventListener("pointermove", move, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
      seen.disconnect();
      window.removeEventListener("pointermove", move);
    };
  }, []);

  return (
    <div className={`relative ${className}`} aria-hidden="true">
      <canvas ref={canvasRef} className="block size-full" />
      <div className="absolute start-1/2 bottom-0 flex -translate-x-1/2 items-center gap-3 rounded-full border border-white/20 bg-[#1b1650] px-4 py-2 text-sm font-semibold whitespace-nowrap text-white rtl:translate-x-1/2">
        <span className="flex gap-1">
          {GAPS.map((gap, index) => (
            <span key={gap} className={`size-2.5 rounded-[3px] transition-colors duration-300 ${index < closed ? "bg-[#ffc94d]" : "bg-white/25"}`} />
          ))}
        </span>
        {t("{{closed}} of {{total}} gaps closed", { closed, total: GAPS.length })}
      </div>
    </div>
  );
}
