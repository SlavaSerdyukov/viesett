import path from "node:path";
import { defineConfig } from "vitest/config";
import base from "./vite.config";

const stage = process.env.VIESETT_QA_STAGE;
if (!stage) throw new Error("Run local QA via scripts/local_qa.py");
const proxy = { "/api": "http://127.0.0.1:18080" };

export default defineConfig({
  ...base,
  envDir: false,
  cacheDir: path.join(stage, "vite"),
  server: { ...base.server, proxy },
  preview: { ...base.preview, proxy },
});
