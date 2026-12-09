import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.js"],
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      // 必须用正则 ^/api/，避免把 /apicenter 等以 /api 开头的路由也代理到后端
      "^/api/": {
        target: process.env.VITE_API_TARGET || "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
