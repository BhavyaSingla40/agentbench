import { defineConfig } from "vite";
export default defineConfig({
  server: {
    proxy: {
      "/api": process.env.API_ORIGIN || "http://127.0.0.1:8000",
      "/docs": process.env.API_ORIGIN || "http://127.0.0.1:8000",
      "/openapi.json": process.env.API_ORIGIN || "http://127.0.0.1:8000",
      "/health": process.env.API_ORIGIN || "http://127.0.0.1:8000",
    },
  },
  test: { include: ["tests/*.test.{js,jsx}"] },
});
