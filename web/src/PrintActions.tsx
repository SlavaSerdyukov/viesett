import { LanguageSwitch } from "./LanguageSwitch";
import { say as ui } from "./language";
import { Link } from "react-router-dom";
import { Printer } from "lucide-react";

export function PrintActions({
  wid,
  notary,
}: {
  wid: string;
  notary: boolean;
}) {
  return (
    <div className="print-tools">
      <div className="print-controls">
        <LanguageSwitch />
        <Link to={`/workspaces/${wid}/overview`}>
          {ui("Back to dossier", "Terug naar dossier")}
        </Link>
        <Link to={`/workspaces/${wid}/${notary ? "print" : "notary"}`}>
          {notary
            ? ui("Print full dossier", "Volledig dossier afdrukken")
            : ui("Prepare for notary", "Voor de notaris")}
        </Link>
        <button className="button" onClick={() => window.print()}>
          <Printer size={16} />
          {ui("Print / Save as PDF", "Afdrukken / opslaan als pdf")}
        </button>
      </div>
      <p className="print-help">
        {ui(
          "Before sharing, disable “Headers and footers” in the browser print settings. Check the preview for a private URL.",
          "Schakel ‘Kop- en voetteksten’ uit in de afdrukinstellingen van je browser. Controleer het afdrukvoorbeeld op privélinks voordat je het deelt.",
        )}
      </p>
    </div>
  );
}

export function PrintDisclaimer() {
  return (
    <footer className="print-footer">
      {ui(
        "Viesett provides automated property and document information assistance. Legally significant decisions and binding documents should be reviewed with your Belgian notary or another qualified professional.",
        "Viesett helpt automatisch bij het verwerken van woninggegevens en documenten. Bespreek juridisch belangrijke beslissingen en bindende documenten met je Belgische notaris of een andere bevoegde deskundige.",
      )}
    </footer>
  );
}
