import { say } from "../language";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, Upload, FileText } from "lucide-react";
import { api } from "../api";
import { useBatch, UploadProgress } from "./UploadProgress";
import {
  Badge,
  Busy,
  CopyButton,
  Empty,
  ErrorMessage,
  Modal,
  PageIntro,
} from "../components";
import type {
  DocumentSummaryResponse,
  DossierSnapshotResponse as Dossier,
} from "../contracts";
import { associationLabel, date, documentReadingStatus, kind } from "../copy";
import { Requirements } from "../Requirements";
import { activeDocumentJob } from "../polling";
import { DocumentQuality, matchNL, readingNL } from "./DocumentQuality";
export function Documents({
  data,
  maxBytes,
  nl = false,
  onLanguage,
}: {
  data: Dossier;
  maxBytes: number;
  nl?: boolean;
  onLanguage?: (language: string) => void;
}) {
  const uploadedHeading = useRef<HTMLHeadingElement>(null);
  const [completedAction, setCompletedAction] = useState(0);
  useEffect(() => {
    // Let React close the attestation dialog and commit the updated list first.
    if (completedAction && !document.querySelector("dialog[open]"))
      uploadedHeading.current?.focus();
  }, [completedAction]);
  const client = useQueryClient(),
    [busy, setBusy] = useState(false),
    [error, setError] = useState<unknown>(null),
    [removing, setRemoving] = useState<DocumentSummaryResponse | null>(null),
    [submitting, setSubmitting] = useState(false),
    [draft, setDraft] = useState<string | null>(null);
  const batch = useBatch(data.workspace.id, maxBytes, setBusy, () => {
    setError(null);
    setCompletedAction((previous) => previous + 1);
  });
  const upload = batch.start;
  async function change(did: string, kind?: string) {
    setBusy(true);
    setError(null);
    try {
      if (kind) await api.classify(data.workspace.id, did, kind);
      else await api.retry(data.workspace.id, did);
      await client.invalidateQueries({
        queryKey: ["dossier", data.workspace.id],
      });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
      setCompletedAction((previous) => previous + 1);
    }
  }
  const requested = [
    ...new Set([
      ...data.requirements
        .filter(
          (r) =>
            !["NOT_REQUIRED", "NOT_YET_EFFECTIVE"].includes(r.applicability) &&
            r.presence !== "PRESENT",
        )
        .map((r) => r.kind),
      ...(data.co_ownership ? ["SYNDIC_INFORMATION"] : []),
    ]),
  ];
  return (
    <>
      <PageIntro
        title={say(
          "The documents behind your decision",
          "De documenten voor je beslissing",
        )}
        description={say(
          "Drop in the PDFs you received. Viesett identifies supported documents and updates your dossier.",
          "Sleep de ontvangen pdf’s hierheen. Viesett herkent ondersteunde documenten en werkt je dossier bij.",
        )}
      />
      <label
        className={`upload-zone ${busy ? "disabled" : ""}`}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          if (!busy) void upload(e.dataTransfer.files);
        }}
      >
        <Upload size={29} />
        <strong>
          {busy
            ? say(
                "Uploading and checking documents…",
                "Documenten uploaden en controleren…",
              )
            : say(
                "Drop property documents here",
                "Sleep hier je vastgoeddocumenten naartoe",
              )}
        </strong>
        <span>
          {say("PDF · up to", "Pdf · tot")} {Math.floor(maxBytes / 1024 / 1024)}{" "}
          {say("MB per file", "MB per bestand")}
        </span>
        <span className="button secondary">
          {say("Choose files", "Bestanden kiezen")}
        </span>
        <input
          aria-label={say("Upload property PDFs", "Vastgoed-pdf’s uploaden")}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          disabled={busy}
          onChange={(e) => {
            void upload(e.target.files);
            e.target.value = "";
          }}
        />
      </label>
      <UploadProgress
        batch={batch}
        nl={nl}
        disabled={busy || batch.reviewing}
      />
      {busy && (
        <Busy>{say("Updating documents…", "Documenten bijwerken…")}</Busy>
      )}
      {!removing && <ErrorMessage error={error} />}
      <div className="document-guide">
        <a href="#checklist">
          {say("Go to checklist", "Naar de controlelijst")} ↓
        </a>
        {data.documents.some((d) => activeDocumentJob(d.job_status)) && (
          <p role="status">
            {say(
              "Checking your PDFs. If updates pause, check the status here.",
              "We controleren je pdf’s. Controleer hier de status als de updates stoppen.",
            )}{" "}
            <button
              className="text-button"
              disabled={busy}
              onClick={() =>
                void client.invalidateQueries({
                  queryKey: ["dossier", data.workspace.id],
                })
              }
            >
              {say("Refresh status", "Status vernieuwen")}
            </button>
          </p>
        )}
      </div>
      <h2 className="group-title" tabIndex={-1} ref={uploadedHeading}>
        {say("Uploaded documents", "Geüploade documenten")}{" "}
        <span className="muted">{data.documents.length}</span>
      </h2>
      {onLanguage && data.documents.length > 0 && (
        <button
          className="text-button"
          onClick={() => onLanguage(nl ? "en" : "nl")}
        >
          {nl
            ? "Document guidance in English"
            : "Documentuitleg in het Nederlands"}
        </button>
      )}
      {data.documents.length ? (
        data.documents.map((d) => (
          <article className="panel document-row" key={d.id}>
            <FileText size={23} />
            <div className="document-info">
              <h3>{d.display_name || d.filename}</h3>
              <p>
                {d.display_name && d.display_name !== d.filename
                  ? d.filename
                  : kind(d.kind)}{" "}
                · {date(d.created_at)}
              </p>
              <div className="status-row">
                <Badge
                  status={
                    d.status === "PROCESSING_FAILED"
                      ? "FAILED"
                      : d.extraction_quality === "PARTIAL"
                        ? "PARTIAL"
                        : d.extraction_quality === "MINIMAL"
                          ? "REVIEW"
                          : d.status
                  }
                  text={
                    nl
                      ? readingNL(d)
                      : documentReadingStatus(d.status, d.extraction_quality)
                  }
                />
                <Badge
                  status={d.association}
                  text={nl ? matchNL(d) : associationLabel(d.association)}
                />
              </div>
              <DocumentQuality
                doc={d}
                requirements={data.requirements}
                nl={nl}
                data={data}
              />
              {d.can_view && d.status === "ANALYZED" && (
                <SourcePages data={data} doc={d} />
              )}
              {!nl && d.association_note && <p>{d.association_note}</p>}
              {d.status === "PROCESSING_FAILED" &&
                d.extraction_quality === "PARTIAL" && (
                  <p>
                    {say(
                      "Partially analyzed. Information already read is available.",
                      "Gedeeltelijk verwerkt. Reeds uitgelezen informatie blijft beschikbaar.",
                    )}
                  </p>
                )}
              {!nl && d.next_action && !d.missing_fields.length && (
                <p>{d.next_action}</p>
              )}
              {d.unreadable_pages > 0 &&
                d.page_count &&
                !activeDocumentJob(d.job_status) && (
                  <p>
                    {d.status === "PROCESSING_FAILED"
                      ? say(
                          `${d.unreadable_pages} of ${d.page_count} pages could not be processed.`,
                          `${d.unreadable_pages} van ${d.page_count} pagina’s konden niet worden verwerkt.`,
                        )
                      : say(
                          `${d.unreadable_pages} of ${d.page_count} pages could not be read reliably.`,
                          `${d.unreadable_pages} van ${d.page_count} pagina’s konden niet betrouwbaar worden gelezen.`,
                        )}{" "}
                    {say(
                      "Important information may still be missing.",
                      "Er kan nog belangrijke informatie ontbreken.",
                    )}
                  </p>
                )}
              {d.summary
                .filter(
                  () =>
                    !nl ||
                    ![
                      "EPC",
                      "ASBESTOS_CERTIFICATE",
                      "ELECTRICAL_INSPECTION",
                      "FLOOD_REPORT",
                    ].includes(d.kind),
                )
                .map((s) => (
                  <p key={s}>{s}</p>
                ))}
              {d.status === "OCR_REQUIRED" && (
                <p>
                  {say(
                    "Viesett could not read enough text to identify or extract reliable information from this PDF.",
                    "Viesett kon onvoldoende tekst uit deze pdf lezen om betrouwbare gegevens te herkennen of uit te lezen.",
                  )}
                </p>
              )}
              {d.can_view &&
                !activeDocumentJob(d.job_status) &&
                d.kind !== "PROPERTY_INFORMATION" &&
                (d.status === "UNKNOWN" ||
                  d.extraction_quality === "UNSUPPORTED" ||
                  d.extraction_quality === "MINIMAL" ||
                  d.extraction_quality === "PARTIAL") && (
                  <>
                    {d.status === "UNKNOWN" ? (
                      <p>
                        {nl
                          ? "We konden het documenttype niet bepalen. Ook na tekstherkenning kan de titel onleesbaar zijn. Controleer het origineel of kies hieronder het juiste type."
                          : "We couldn't confidently identify this document. Even after text recognition, the heading may be unclear. Check the original or choose its type below."}
                      </p>
                    ) : (
                      <p>
                        {say(
                          "If the type is wrong, correct it to read the PDF again. Your selection does not verify its contents.",
                          "Corrigeer een verkeerd type om de pdf opnieuw te laten lezen. Je keuze bevestigt de inhoud niet.",
                        )}
                      </p>
                    )}
                    <label>
                      {say("Document type", "Documenttype")}
                      <select
                        aria-label={
                          say("Document type for ", "Documenttype voor ") +
                          d.filename
                        }
                        value={d.kind}
                        disabled={busy}
                        onChange={(e) => void change(d.id, e.target.value)}
                      >
                        {d.supported_kinds.map((k) => (
                          <option key={k} value={k}>
                            {kind(k)}
                          </option>
                        ))}
                      </select>
                    </label>
                  </>
                )}
              {d.can_retry && (
                <button
                  className="text-button"
                  disabled={busy}
                  onClick={() => void change(d.id)}
                >
                  {say("Retry reading", "Opnieuw lezen")}
                </button>
              )}
            </div>
            <div className="document-actions">
              {d.can_view && (
                <Link
                  className="text-button"
                  to={`/workspaces/${data.workspace.id}/documents/${d.id}?page=1`}
                >
                  {say("View PDF", "Pdf bekijken")} <ArrowUpRight size={14} />
                </Link>
              )}
              <button
                className="text-button muted"
                disabled={busy || submitting}
                onClick={() => {
                  setError(null);
                  setRemoving(d);
                }}
              >
                {say("Delete", "Verwijderen")}
              </button>
            </div>
          </article>
        ))
      ) : (
        <Empty
          title={say(
            "No property documents yet",
            "Nog geen vastgoeddocumenten",
          )}
          text={say(
            "Drop the documents you received from the seller or agent. Viesett will identify supported documents automatically.",
            "Sleep hier de documenten van de verkoper of makelaar naartoe. Viesett herkent ondersteunde documenten automatisch.",
          )}
        />
      )}
      <section className="panel" id="checklist">
        <div className="section-heading">
          <h2>{say("Document checklist", "Controlelijst documenten")}</h2>
          <button
            className="text-button"
            disabled={!requested.length || busy || submitting}
            onClick={() => {
              setError(null);
              setSubmitting(true);
              void api
                .draft(data.workspace.id, requested, nl ? "nl" : "en")
                .then((r) =>
                  setDraft(
                    r.generated_text +
                      (data.requirements.some(
                        (item) => item.applicability === "CONDITIONAL",
                      )
                        ? say(
                            "\n\nFor conditional items, please confirm applicability or provide the documented reason for an exemption.",
                            "\n\nBevestig voor de voorwaardelijke onderdelen of ze van toepassing zijn of geef de gedocumenteerde reden voor een vrijstelling.",
                          )
                        : ""),
                  ),
                )
                .catch(setError)
                .finally(() => setSubmitting(false));
            }}
          >
            {submitting && !removing
              ? say("Preparing request…", "Aanvraag opstellen…")
              : say("Generate request", "Aanvraag opstellen")}{" "}
            <ArrowUpRight size={15} />
          </button>
        </div>
        <Requirements
          items={data.requirements}
          documents={data.documents}
          nl={nl}
        />
      </section>
      {removing && (
        <Modal
          title={say("Delete this document?", "Dit document verwijderen?")}
          close={() => {
            if (!submitting) {
              setRemoving(null);
              setError(null);
            }
          }}
        >
          <p>
            {removing.filename}{" "}
            {say(
              "and its derived evidence will be removed. This also clears all assistant conversations for this dossier. Findings and completeness will update from the remaining sources.",
              "en de bijbehorende bewijsgegevens worden verwijderd. Ook alle gesprekken met de assistent voor dit dossier verdwijnen. De bevindingen en de volledigheid worden bijgewerkt op basis van de resterende bronnen.",
            )}
          </p>
          <ErrorMessage error={error} />
          <button
            className="button"
            disabled={submitting}
            onClick={() => {
              setSubmitting(true);
              setError(null);
              void api
                .remove(data.workspace.id, removing.id)
                .then(() => {
                  setRemoving(null);
                  return client.invalidateQueries({
                    queryKey: ["dossier", data.workspace.id],
                  });
                })
                .catch(setError)
                .finally(() => setSubmitting(false));
            }}
          >
            {submitting
              ? say("Removing…", "Verwijderen…")
              : say("Delete document", "Document verwijderen")}
          </button>
          <button
            className="button secondary"
            disabled={submitting}
            onClick={() => {
              setRemoving(null);
              setError(null);
            }}
          >
            {say("Keep document", "Document behouden")}
          </button>
        </Modal>
      )}
      {draft !== null && (
        <Modal
          title={say(
            "Request missing information",
            "Ontbrekende informatie opvragen",
          )}
          close={() => setDraft(null)}
        >
          <label htmlFor="request-text">
            {say(
              "Review and edit your request",
              "Controleer en bewerk je aanvraag",
            )}
          </label>
          <textarea
            id="request-text"
            rows={12}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <CopyButton text={draft} />
          <p className="small muted">
            {say(
              "Copy and send this yourself. Viesett does not contact anyone.",
              "Kopieer en verzend dit zelf. Viesett neemt met niemand contact op.",
            )}
          </p>
        </Modal>
      )}
    </>
  );
}

function SourcePages({
  data,
  doc,
}: {
  data: Dossier;
  doc: DocumentSummaryResponse;
}) {
  const pages = new Set<number>();
  for (const e of data.evidence) {
    if (e.authority !== "DOCUMENTED") continue;
    for (const s of e.sources)
      if (
        s.kind === "DOCUMENT" &&
        s.document_id === doc.id &&
        s.page &&
        s.page > 0 &&
        (!doc.page_count || s.page <= doc.page_count)
      )
        pages.add(s.page);
  }
  if (!pages.size) return null;
  return (
    <div className="source-pages">
      {say("Source pages", "Bronpagina’s")}{" "}
      {[...pages]
        .sort((a, b) => a - b)
        .map((p) => (
          <Link
            key={p}
            className="page-link"
            aria-label={doc.filename + " · p. " + p}
            to={`/workspaces/${data.workspace.id}/documents/${doc.id}?page=${p}`}
          >
            p. {p}
          </Link>
        ))}
    </div>
  );
}
