import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

const REACT_CORE_REGEX =
  /[\\/]node_modules[\\/](react|react-dom|scheduler|react-router|react-router-dom)[\\/]/;

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
    },
  },
  build: {
    // vendor-geo (country-state-city city.json dataset, ~8.7 MB) is lazy-loaded on demand; all initial chunks are < 370 kB
    chunkSizeWarningLimit: 9000,
    rollupOptions: {
      onwarn(warning, warn) {
        warn(warning);
      },
      output: {
        manualChunks(id) {
          if (!id.includes("node_modules")) {
            return undefined;
          }
          if (REACT_CORE_REGEX.test(id)) {
            return "vendor-react";
          }
          if (id.includes("@tanstack")) {
            return "vendor-query";
          }
          if (id.includes("country-state-city")) {
            return "vendor-geo";
          }
          if (id.includes("docx-preview") || id.includes("jszip")) {
            return "vendor-docx";
          }
          if (
            id.includes("recharts") ||
            id.includes("d3-") ||
            id.includes("victory-vendor")
          ) {
            return "vendor-recharts";
          }
          if (id.includes("chart.js") || id.includes("react-chartjs-2")) {
            return "vendor-charts";
          }
          if (id.includes("react-icons")) {
            return "vendor-icons";
          }
          if (
            id.includes("radix-ui") ||
            id.includes("@radix-ui") ||
            id.includes("cmdk") ||
            id.includes("sonner") ||
            id.includes("next-themes")
          ) {
            return "vendor-radix";
          }
          if (
            id.includes("react-phone-number-input") ||
            id.includes("libphonenumber-js") ||
            id.includes("clsx") ||
            id.includes("tailwind-merge") ||
            id.includes("class-variance-authority")
          ) {
            return "vendor-misc";
          }
          return "vendor";
        },
      },
    },
    minify: true,
    sourcemap: false,
  },
  server: {
    host: true,
    port: 5173,
  },
});
