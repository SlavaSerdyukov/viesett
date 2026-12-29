import { say as ui } from "../language";
import { Badge, Citations, Empty, PageIntro } from "../components";
import type {
  FindingResponse,
  DossierSnapshotResponse as Dossier,
} from "../contracts";
import { date } from "../copy";
import { importantFindings } from "../print-presentation";

const categories = (): Record<FindingResponse["category"], string> => ({
  DOCUMENTED_ISSUE: ui("Documented issue", "Gedocumenteerd probleem"),
  MISSING_INFORMATION: ui("Missing information", "Ontbrekende informatie"),
  NEEDS_CONFIRMATION: ui("Needs confirmation", "Bevestiging nodig"),
  CONFLICTING_INFORMATION: ui(
    "Conflicting information",
    "Tegenstrijdige informatie",
  ),
});

const currentness = () => ({
  CURRENT_AS_PRINTED: ui(
    "Within the printed validity period",
    "Binnen de vermelde geldigheidsduur",
  ),
  HISTORICAL: ui(
    "Printed validity expired",
    "Vermelde geldigheidsduur verstreken",
  ),
  FUTURE_DATED: ui(
    "Printed issue date needs review",
    "Controleer de afgedrukte afgiftedatum",
  ),
  VALIDITY_UNVERIFIED: ui(
    "Current validity unverified",
    "Huidige geldigheid onbevestigd",
  ),
});

export function ObservationDetails({
  observation,
}: {
  observation: FindingResponse["observation"];
}) {
  if (!observation) return null;
  return (
    <p className="small">
      {observation.scope} · {currentness()[observation.currentness]}
      {observation.issue_date &&
        ui(" · Dated ", " · Gedateerd op ") + date(observation.issue_date)}
      {observation.valid_until &&
        ui(" · Printed validity until ", " · Vermelde geldigheid tot ") +
          date(observation.valid_until)}
    </p>
  );
}

export function FindingCard({
  finding,
  wid,
}: {
  finding: FindingResponse;
  wid: string;
}) {
  return (
    <article className="panel finding-card" id={`finding-${finding.id}`}>
      <div className="finding-top">
        <Badge status={finding.severity} />
        {!(
          finding.category === "MISSING_INFORMATION" &&
          finding.severity === "BLOCKING_DATA_GAP"
        ) && (
          <span className="small muted">
            {categories()[finding.category] ?? finding.group}
          </span>
        )}
      </div>
      <h3>{finding.title}</h3>
      <p>{finding.explanation}</p>
      <ObservationDetails observation={finding.observation} />
      <div className="clarify">
        <strong>
          {ui("What to clarify next", "Wat je nu kunt verduidelijken")}
        </strong>
        <p>{finding.next_step}</p>
      </div>
      <details>
        <summary>
          {ui("Sources & check details", "Bronnen en details van de controle")}
        </summary>
        <Citations sources={finding.sources} wid={wid} />
        <p className="small muted technical-check">
          {ui("Check", "Controle")} {finding.code} {ui("· version", "· versie")}{" "}
          {finding.rule_version ?? ui("not supplied", "niet opgegeven")}
        </p>
      </details>
    </article>
  );
}

export function Findings({ data }: { data: Dossier }) {
  const ordered = [
    ...importantFindings(data),
    ...data.findings.filter((f) => f.severity === "INFO"),
  ];
  const groups = [...new Set(ordered.map((f) => f.group))];
  return (
    <>
      <PageIntro
        title={ui("What needs a closer look", "Wat meer aandacht vraagt")}
        description={ui(
          "Open points from the available information, with sources and practical next steps.",
          "Open punten volgens de beschikbare informatie, met bronnen en praktische vervolgstappen.",
        )}
      />
      {groups.length ? (
        groups.map((g) => (
          <section key={g}>
            <h2 className="group-title">{g}</h2>
            {ordered
              .filter((f) => f.group === g)
              .map((f) => (
                <FindingCard key={f.id} finding={f} wid={data.workspace.id} />
              ))}
          </section>
        ))
      ) : (
        <Empty
          title={ui("No current findings", "Geen actuele bevindingen")}
          text={ui(
            "No current findings from the information analyzed so far. This does not guarantee that the property has no issues.",
            "Geen actuele bevindingen op basis van de onderzochte informatie. Dit garandeert niet dat het pand vrij is van problemen.",
          )}
        />
      )}
    </>
  );
}
