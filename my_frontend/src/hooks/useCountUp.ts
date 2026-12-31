import { useEffect, useRef, useState } from "react";

export const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** A number that runs from its last value to the new one. */
export function useCountUp(target: number, duration = 1000): number {
  const [value, setValue] = useState(0);
  const shown = useRef(0);

  useEffect(() => {
    const from = shown.current;
    const start = performance.now();
    const length = reducedMotion() ? 0 : duration;
    let frame = 0;
    const step = (now: number) => {
      const progress = length === 0 ? 1 : Math.min(Math.max(now - start, 0) / length, 1);
      shown.current = Math.round(from + (target - from) * (1 - (1 - progress) ** 3));
      setValue(shown.current);
      if (progress < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [target, duration]);

  return value;
}
