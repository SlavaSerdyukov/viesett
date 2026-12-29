import { Languages } from "lucide-react";
import { useLanguage, selectLanguage, say } from "./language";

export function LanguageSwitch() {
  const current = useLanguage();
  return (
    <label className="language-switch">
      <Languages size={16} aria-hidden />
      <span className="sr-only">
        {say("Interface language", "Taal van de website")}
      </span>
      <select
        value={current}
        onChange={(event) => selectLanguage(event.target.value)}
      >
        <option lang="en" value="en">
          EN
        </option>
        <option lang="nl" value="nl">
          NL
        </option>
      </select>
    </label>
  );
}
