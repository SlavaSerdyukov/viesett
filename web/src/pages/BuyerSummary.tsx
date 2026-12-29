import type { DossierSnapshotResponse as Dossier } from "../contracts";
import { importantFindings } from "../print-presentation";
import { observations, parcelNote } from "../document-review";

export function summary(data: Dossier, nl: boolean) {
  const documents = data.documents.filter(
    (d) => d.can_view && d.status === "ANALYZED",
  );
  const facts = documents
    .map((doc) => ({ doc, ...observations(data, doc, nl) }))
    .filter(
      (x) =>
        x.lines.length &&
        x.doc.association === "MATCHED" &&
        !data.property.stale,
    );
  const selected = facts.slice(0, 4);
  const matters = importantFindings(data);
  const priority = (id: string) => matters.findIndex((f) => f.id === id);
  const priorityOf = (ids: string[]) =>
    Math.min(...ids.map(priority).filter((i) => i >= 0), matters.length);
  const actions = [...data.questions].sort(
    (a, b) =>
      priorityOf(a.finding_ids) - priorityOf(b.finding_ids) ||
      (a.key < b.key ? -1 : a.key > b.key ? 1 : 0),
  );
  const first = actions.slice(0, 3);

  const flood = documents.find(
    (d) => d.kind === "FLOOD_REPORT" && d.association !== "MATCHED",
  );
  return { selected, matters, first, flood };
}
export function BuyerSummary({ data, nl }: { data: Dossier; nl: boolean }) {
  const { selected, matters, first, flood } = summary(data, nl);
  const property = data.property;
  const say = (en: string, dutch: string) => (nl ? dutch : en);
  const alreadyShown = (code: string, ids: (string | null)[]) =>
    selected.some(
      ({ doc, pages }) =>
        ids.includes(doc.id) &&
        pages.size > 0 &&
        ((code === "FL_ASBESTOS_ADVERSE_OBSERVATION" &&
          doc.kind === "ASBESTOS_CERTIFICATE") ||
          (code === "BE_ELECTRICAL_NEGATIVE_SALE" &&
            doc.kind === "ELECTRICAL_INSPECTION")),
    );
  return (
    <section className="buyer-summary">
      <h2>{say("Buyer summary", "Overzicht voor de koper")}</h2>
      <p>
        {!property.stale && property.address_id
          ? say(
              "Official address confirmed by the Flemish Address Register.",
              "Adres bevestigd door het Vlaamse Adressenregister.",
            )
          : say(
              "Confirm the current official address before relying on document matches.",
              "Bevestig eerst het actuele officiële adres.",
            )}{" "}
        {say("Open applicability checks", "Open toepasselijkheidsvragen")} ·{" "}
        {data.completeness.conditional_count}
      </p>
      {matters
        .filter(
          (f) =>
            f.category === "DOCUMENTED_ISSUE" ||
            f.category === "CONFLICTING_INFORMATION",
        )
        .filter(
          (f) =>
            !alreadyShown(
              f.code,
              f.sources.map((s) => s.document_id),
            ),
        )
        .slice(0, 3)
        .map((f) => (
          <p key={f.id}>
            <strong>{f.title}</strong>{" "}
            {f.sources
              .filter((s) => s.document_id && s.page)
              .slice(0, 1)
              .map((s) => (
                <span key={s.label}>
                  {s.label} · p. {s.page}
                </span>
              ))}
          </p>
        ))}
      {selected.map(({ doc, lines, pages }) => (
        <p key={doc.id}>
          <strong>{doc.display_name}</strong>
          {!!pages.size &&
            " · p. " + [...pages].sort((a, b) => a - b).join(", ")}{" "}
          — {lines.join(" ")}
        </p>
      ))}
      {flood && <p>Waterinfo — {parcelNote(flood, nl)}</p>}
      {first.length > 0 && (
        <>
          <h3>{say("What to ask first", "Stel eerst deze vragen")}</h3>
          <p className="small">
            {say(
              "Documented issues first, then conflicts and open checks. See the questions below for sources.",
              "Eerst vastgestelde problemen, dan tegenstrijdigheden en open controles. Bronnen staan bij de vragen.",
            )}
          </p>
          <ol>
            {first.map((q) => (
              <li key={q.key}>
                {nl && q.question_text_nl
                  ? q.question_text_nl
                  : q.question_text}
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}
