import { Badge, Citations, Empty, PageIntro } from "../components";
import type {
  FindingResponse,
  DossierSnapshotResponse as Dossier,
} from "../contracts";
import { date } from "../copy";
import { importantFindings } from "../print-presentation";

const categories: Record<FindingResponse["category"], string> = {
  DOCUMENTED_ISSUE: "Documented issue",
  MISSING_INFORMATION: "Missing information",
  NEEDS_CONFIRMATION: "Needs confirmation",
  CONFLICTING_INFORMATION: "Conflicting information",
};

const currentness = {
  CURRENT_AS_PRINTED: "Within the printed validity period",
  HISTORICAL: "Printed validity expired",
  FUTURE_DATED: "Printed issue date needs review",
  VALIDITY_UNVERIFIED: "Current validity unverified",
};

export function ObservationDetails({
  observation,
}: {
  observation: FindingResponse["observation"];
}) {
  if (!observation) return null;
  return (
    <p className="small">
      {observation.scope} · {currentness[observation.currentness]}
      {observation.issue_date && ` · Dated ${date(observation.issue_date)}`}
      {observation.valid_until &&
        ` · Printed validity until ${date(observation.valid_until)}`}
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
        <span className="small muted">
          {categories[finding.category] ?? finding.group}
        </span>
      </div>
      <h3>{finding.title}</h3>
      <p>{finding.explanation}</p>
      <ObservationDetails observation={finding.observation} />
      <div className="clarify">
        <strong>What to clarify next</strong>
        <p>{finding.next_step}</p>
      </div>
      <details>
        <summary>Sources &amp; check details</summary>
        <Citations sources={finding.sources} wid={wid} />
        <p className="small muted technical-check">
          Check {finding.code} · version{" "}
          {finding.rule_version ?? "not supplied"}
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
        title="What needs a closer look"
        description="Open points from the available information, with sources and practical next steps."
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
          title="No current findings"
          text="No current findings from the information analyzed so far. This does not guarantee that the property has no issues."
        />
      )}
    </>
  );
}
