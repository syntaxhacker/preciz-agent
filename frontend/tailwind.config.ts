import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        sidebar: { bg: "#111", fg: "#eee", muted: "#888" },
        chat: { bg: "#0d0d0d", user: "#1a3a5c", assistant: "#1a1a2e" },
      },
    },
  },
  plugins: [],
};

export default config;
