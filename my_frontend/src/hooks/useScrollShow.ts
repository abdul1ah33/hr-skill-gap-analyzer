import { useEffect, useRef, useState } from "react";

const options = { threshold: 0.18, rootMargin: "0px 0px -8% 0px" };

/** Marks every [data-show] element inside with data-shown when it is scrolled into view (see index.css). */
export function useScrollShow<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => {
    const observer = new IntersectionObserver((entries) => {
      for (const { isIntersecting, target } of entries) {
        if (!isIntersecting) continue;
        (target as HTMLElement).dataset.shown = "";
        observer.unobserve(target);
      }
    }, options);
    ref.current?.querySelectorAll("[data-show]").forEach((element) => observer.observe(element));
    return () => observer.disconnect();
  }, []);
  return ref;
}

/** True from the first time the element is scrolled into view. */
export function useSeen<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    if (!ref.current) return;
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      setSeen(true);
      observer.disconnect();
    }, options);
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, seen] as const;
}
