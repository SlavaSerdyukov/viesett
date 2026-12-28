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
        title="The documents behind your decision"
        description="Drop in the PDFs you received. Viesett identifies supported documents and updates your dossier."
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
            ? "Uploading and checking documents…"
            : "Drop property documents here"}
        </strong>
        <span>
          PDF · up to {Math.floor(maxBytes / 1024 / 1024)} MB per file
        </span>
        <span className="button secondary">Choose files</span>
        <input
          aria-label="Upload property PDFs"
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
      {busy && <Busy>Updating documents…</Busy>}
      <ErrorMessage error={error} />
      <section className="panel">
        <div className="section-heading">
          <h2>Document checklist</h2>
          <button
            className="text-button"
            disabled={!requested.length}
            onClick={() =>
              void api
                .draft(data.workspace.id, requested)
                .then((r) =>
                  setDraft(
                    r.generated_text +
                      (data.requirements.some(
                        (item) => item.applicability === "CONDITIONAL",
                      )
                        ? "\n\nFor conditional items, please confirm applicability or provide the documented reason for an exemption."
                        : ""),
                  ),
                )
                .catch(setError)
            }
          >
            Generate request <ArrowUpRight size={15} />
          </button>
        </div>
        <Requirements
          items={data.requirements}
          documents={data.documents}
          nl={nl}
        />
      </section>
      <h2 className="group-title" tabIndex={-1} ref={uploadedHeading}>
        {nl ? "Geüploade documenten" : "Uploaded documents"}{" "}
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
              {!nl && d.association_note && <p>{d.association_note}</p>}
              {d.status === "PROCESSING_FAILED" &&
                d.extraction_quality === "PARTIAL" && (
                  <p>
                    Partially analyzed. Information already read is available.
                  </p>
                )}
              {!nl && d.next_action && !d.missing_fields.length && (
                <p>{d.next_action}</p>
              )}
              {d.unreadable_pages > 0 &&
                d.page_count &&
                !activeDocumentJob(d.job_status) && (
                  <p>
                    {d.unreadable_pages} of {d.page_count} pages could not be{" "}
                    {d.status === "PROCESSING_FAILED"
                      ? "processed"
                      : "read reliably"}
                    . Important information may still be missing.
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
                  Viesett could not read enough text to identify or extract
                  reliable information from this PDF.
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
                        If the type is wrong, correct it to read the PDF again.
                        Your selection does not verify its contents.
                      </p>
                    )}
                    <label>
                      Document type
                      <select
                        aria-label={`Document type for ${d.filename}`}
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
                  Retry reading
                </button>
              )}
            </div>
            <div className="document-actions">
              {d.can_view && (
                <Link
                  className="text-button"
                  to={`/workspaces/${data.workspace.id}/documents/${d.id}?page=1`}
                >
                  View PDF <ArrowUpRight size={14} />
                </Link>
              )}
              <button
                className="text-button muted"
                onClick={() => setRemoving(d)}
              >
                Delete
              </button>
            </div>
          </article>
        ))
      ) : (
        <Empty
          title="No property documents yet"
          text="Drop the documents you received from the seller or agent. Viesett will identify supported documents automatically."
        />
      )}
      {removing && (
        <Modal title="Delete this document?" close={() => setRemoving(null)}>
          <p>
            {removing.filename} and its derived evidence will be removed. This
            also clears all assistant conversations for this dossier. Findings
            and completeness will update from the remaining sources.
          </p>
          <button
            className="button"
            onClick={() =>
              void api
                .remove(data.workspace.id, removing.id)
                .then(() => {
                  setRemoving(null);
                  return client.invalidateQueries({
                    queryKey: ["dossier", data.workspace.id],
                  });
                })
                .catch(setError)
            }
          >
            Delete document
          </button>
          <button
            className="button secondary"
            onClick={() => setRemoving(null)}
          >
            Keep document
          </button>
        </Modal>
      )}
      {draft !== null && (
        <Modal title="Request missing information" close={() => setDraft(null)}>
          <label htmlFor="request-text">Review and edit your request</label>
          <textarea
            id="request-text"
            rows={12}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <CopyButton text={draft} />
          <p className="small muted">
            Copy and send this yourself. Viesett does not contact anyone.
          </p>
        </Modal>
      )}
    </>
  );
}
