/** The demo website (docs/demo.md). Set when building; the server has its own switch and does the blocking. */
export const DEMO = import.meta.env.VITE_DEMO_MODE === "true";

// Elements with data-demo-off are hidden in the demo (index.css)
if (DEMO) document.documentElement.classList.add("demo");
