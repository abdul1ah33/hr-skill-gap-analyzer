import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "path";

export default defineConfig({
  // For a copy in a folder of a shared domain, such as /demo/ (docs/demo.md)
  base: process.env.VITE_BASE || "/",

  plugins: [
    react(),
    tailwindcss(),
  ],

  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
      "src": path.resolve(import.meta.dirname, "./src"),
    },
  },
});