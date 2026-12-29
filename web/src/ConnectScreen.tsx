import { LanguageSwitch } from "./LanguageSwitch";
import { say as ui } from "./language";
import { Link } from "react-router-dom";
import { useAccess } from "./access";
import { Brand } from "./components";
import { useEffect, useRef } from "react";
export function ConnectScreen() {
  const access = useAccess();
  const button = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    button.current?.focus();
  }, []);
  return (
    <main id="main" className="start narrow">
      <Brand />
      <LanguageSwitch />
      <h1>{ui("Your dossier is private.", "Je dossier is privé.")}</h1>
      <p>
        {ui(
          "Reconnect with the access token for this dossier to continue.",
          "Maak opnieuw verbinding met het toegangstoken voor dit dossier.",
        )}
      </p>
      <p>
        {ui(
          "If an upload was interrupted, check the document list after reconnecting and select any missing PDFs again.",
          "Controleer na een onderbroken upload de lijst zodra je weer verbonden bent en selecteer ontbrekende pdf’s opnieuw.",
        )}
      </p>
      <button
        ref={button}
        className="button"
        onClick={() => access.request(async () => {}, true)}
      >
        {ui("Connect to dossier", "Verbinding maken met dossier")}
      </button>
      <Link to="/">
        {ui("Back to property check", "Terug naar woningonderzoek")}
      </Link>
    </main>
  );
}
