import "@testing-library/jest-dom/vitest";
import { afterEach } from "vitest";
import { cleanup } from "@testing-library/react";
import { selectLanguage, language } from "./language";
afterEach(() => {
  cleanup();
  if (language() !== "en") selectLanguage("en");
});
