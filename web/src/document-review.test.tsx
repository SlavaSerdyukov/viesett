import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { expect, it } from "vitest";
import type { DossierSnapshotResponse as Dossier } from "./contracts";
import { fulfilment, observations, parcelNote } from "./document-review";
import { handoffSources } from "./print-presentation";
import { Requirements } from "./Requirements";
import { DocumentQuality } from "./pages/DocumentQuality";
import { PrintDossier } from "./pages/Print";
import { NotaryHandoff } from "./pages/Notary";
import raw from "./test-fixture.json";

function packet() {
  const data = structuredClone(raw as Dossier);
  const doc = data.documents.find((d) => d.kind === "EPC")!;
  const score = data.evidence.find(
    (e) => e.key === "document.epc.energy_score",
  )!;
  score.sources[0].page = 3;
  data.findings = [];
  data.questions = [];
  data.co_ownership = null;
  data.documents = [doc];
  data.evidence = [
    score,
    { ...score, key: "document.epc.energy_score_unit", value: "kWh/(m² year)" },
  ];
  doc.filename = "private-name.pdf";
  doc.summary = ["Energy score: 450.0 kWh/(m² year)"];
  doc.extraction_quality = "PARTIAL";
  doc.missing_fields = ["Energy label"];
  data.requirements = data.requirements.filter((r) => r.kind === "EPC");
  data.requirements[0].presence = "UNUSABLE";
  data.requirements[0].document_ids = [doc.id];
  return { data, doc, score };
}

it.each([false, true])(
  "both reports distinguish a score from an unverified label, Dutch %s",
  (nl) => {
    const { data, doc } = packet();
    const ui = render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>
          <PrintDossier data={data} nl={nl} />
          <NotaryHandoff data={data} nl={nl} />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    const reports = ui.container.querySelectorAll("main");
    expect(reports.length).toBe(2);
    for (const report of reports) {
      expect(report).toHaveTextContent(
        nl ? "450.0 kWh/(m² jaar)" : "450.0 kWh/(m² year)",
      );
      expect(report).toHaveTextContent(
        nl
          ? "Energielabel niet vastgesteld"
          : "Printed energy label not established",
      );
      expect(report).not.toHaveTextContent(doc.filename);
      expect(report).not.toHaveTextContent(data.workspace.id);
    }
    expect(
      handoffSources(data).some(
        (s) => s.document_id === doc.id && s.page === 3,
      ),
    ).toBe(true);
    expect(reports[0]).toHaveTextContent(
      nl ? "Overzicht voor de koper" : "Buyer summary",
    );
    expect(reports[1]).toHaveTextContent("Relevant pages: 3");
  },
);

it("distinguishes receipt, recognition and usability on the checklist and in the document row", () => {
  const { data, doc } = packet();
  const ui = render(
    <>
      <Requirements items={data.requirements} documents={[doc]} />
      <DocumentQuality
        doc={doc}
        requirements={data.requirements}
        nl={false}
        data={data}
      />
    </>,
  );
  expect(ui.container).toHaveTextContent(
    "Processing complete · Type recognized",
  );
  expect(ui.container).toHaveTextContent("Checks remain open");
  expect(ui.container).toHaveTextContent("Could not read: Energy label");
  expect(ui.container).not.toHaveTextContent("No documents received");
  expect(fulfilment(doc, data.requirements, false)).toContain(
    "has not satisfied",
  );
  data.requirements[0].presence = "PRESENT";
  expect(fulfilment(doc, data.requirements, true)).toContain("Bruikbaar");
  data.requirements[0].validity_status = "EXPIRED";
  expect(fulfilment(doc, data.requirements, false)).toContain("ended");
});

it.each([
  "foreign",
  "stale",
  "missing page",
  "unverified",
  "other file",
  "unreadable",
  "conflict",
  "quarantine",
  "pending",
])("no confirmed observation for %s", (state) => {
  const { data, doc, score } = packet();
  if (state === "foreign") doc.association = "MISMATCH";
  if (state === "stale") data.property.stale = true;
  if (state === "missing page") score.sources[0].page = null;
  if (state === "unverified") score.authority = "UNVERIFIED";
  if (state === "other file") score.sources[0].document_id = "other";
  if (state === "unreadable") doc.unreadable_pages = 2;
  if (state === "conflict")
    data.evidence.push({
      ...score,
      key: "document.epc.conflict",
      value: "energy_score",
    });
  if (state === "quarantine") doc.can_view = false;
  if (state === "pending") doc.status = "READING";
  const { pages, lines } = observations(data, doc, false);
  expect(lines.join(" ")).not.toContain("450");
  expect(pages.size).toBe(0);
});

it("separates the adverse observation, unresolved scope and electrical result", () => {
  const { data, doc, score } = packet();
  doc.kind = "ASBESTOS_CERTIFICATE";
  score.key = "document.asbestos.asbestos_safe";
  score.value = "False";
  expect(observations(data, doc, false).lines.join(" ")).toMatch(
    /not asbestos-safe.*Confirm which parts/,
  );
  expect(observations(data, doc, true).lines.join(" ")).toMatch(
    /niet-asbestveilige.*Bevestig welke delen/,
  );
  doc.kind = "ELECTRICAL_INSPECTION";
  expect(observations(data, doc, false).lines.join(" ")).toContain(
    "conclusion not established",
  );
  score.key = "document.electrical.conforming";
  expect(observations(data, doc, false).lines.join(" ")).toContain(
    "non-conforming",
  );
  expect(observations(data, doc, true).lines.join(" ")).toContain(
    "niet-conform",
  );
});

it("keeps abbreviated parcel matches and PDF scores out of confirmed notary facts", () => {
  const { data, doc } = packet();
  doc.kind = "FLOOD_REPORT";
  doc.association = "UNVERIFIED";
  doc.association_signals = ["section_number_only"];
  doc.association_note = "The division code is unconfirmed.";
  doc.summary = ["P-score (PDF): D", "G-score (PDF): A"];
  expect(parcelNote(doc, true)).toContain("afdelingscode is niet bevestigd");
  const ui = render(
    <MemoryRouter>
      <NotaryHandoff data={data} />
    </MemoryRouter>,
  );
  expect(ui.container).toHaveTextContent("division code is unconfirmed");
  expect(ui.container).not.toHaveTextContent("P-score (PDF): D");
  expect(ui.container).not.toHaveTextContent("G-score (PDF): A");
});
