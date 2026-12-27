import { useState } from "react";
import { Link } from "react-router-dom";
import { Upload, Copy, Check } from "lucide-react";
import { Citations, Modal } from "../components";
import type { Action, PurchaseJourney } from "../contracts";
import {
  dateText,
  roles,
  stageLabels,
  statuses,
  type Translate,
} from "../journey-copy";
import type { api } from "../api";

export type Edit = Parameters<typeof api.changeJourney>[1];
export type Editor = {
  task?: Action;
  revision: string;
  stage: Action["stage"];
};
export function ActionEditor({
  editor,
  journey,
  wid,
  t,
  nl,
  save,
  pending,
  error,
  close,
}: {
  editor: Editor;
  journey: PurchaseJourney;
  wid: string;
  t: Translate;
  nl: boolean;
  save: (change: Edit) => void;
  pending: boolean;
  error: string;
  close: () => void;
}) {
  const { task, revision } = editor;
  const [status, setStatus] = useState<Action["status"]>(
    task?.status ?? "OPEN",
  );
  const [removing, setRemoving] = useState(false);
  const [copied, setCopied] = useState<"ok" | "failed" | null>(null);
  const message = task && (nl ? task.request_nl : task.request);
  const request = task?.kind === "REQUEST" || task?.kind === "COPY";
  const stale = revision !== journey.revision;
  const processing = task?.options.length === 0;
  const base = "/workspaces/" + wid + "/";
  const title = task
    ? nl
      ? task.title_nl
      : task.title
    : t("Add a personal task", "Eigen taak toevoegen");
  return (
    <Modal title={title} close={close}>
      <div className="journey-editor" lang={nl ? "nl" : "en"}>
        {task && (
          <>
            <p className="j-reason">{nl ? task.reason_nl : task.reason}</p>
            {processing && (
              <p role="status">
                {t(
                  "Wait for document processing before updating this action.",
                  "Wacht tot de documenten verwerkt zijn om deze actie te wijzigen.",
                )}
              </p>
            )}
            {task.changed && (
              <p className="notice">
                {t(
                  "The dossier changed. Earlier tracking is in History.",
                  "Het dossier is gewijzigd. Eerdere opvolging staat in de historiek.",
                )}
              </p>
            )}
            {message && (
              <div className="j-message">
                <strong>
                  {t("To", "Aan")} · {roles(t)[task.recipient]}
                </strong>
                <p>{message}</p>
                <button
                  className="button secondary small-button"
                  onClick={() => {
                    void (async () => {
                      try {
                        await navigator.clipboard.writeText(message);
                        setCopied("ok");
                      } catch {
                        setCopied("failed");
                      }
                    })();
                  }}
                >
                  {copied === "ok" ? <Check size={14} /> : <Copy size={14} />}
                  {copied === "ok"
                    ? t("Copied", "Gekopieerd")
                    : request
                      ? t("Copy request", "Aanvraag kopiëren")
                      : t("Copy question", "Vraag kopiëren")}
                </button>
                <small role="status">
                  {copied === "failed"
                    ? t(
                        "Select and copy the text above.",
                        "Selecteer en kopieer de tekst hierboven.",
                      )
                    : t(
                        "Send it yourself. Nothing is sent here.",
                        "Verstuur dit zelf. Hier wordt niets verzonden.",
                      )}
                </small>
              </div>
            )}
            <Citations sources={task.sources} wid={wid} compact nl={nl} />
            <div className="j-links">
              {task.kind !== "PERSONAL" && (
                <>
                  {task.finding_ids.length > 0 && (
                    <Link to={base + "findings#finding-" + task.finding_ids[0]}>
                      {t("View finding", "Bekijk bevinding")}
                    </Link>
                  )}
                  {task.question_key && (
                    <Link to={base + "questions#question-" + task.question_key}>
                      {t("View question", "Bekijk vraag")}
                    </Link>
                  )}
                  {task.stage === "DISCOVERY" ? (
                    <Link to={base + "overview"}>
                      {t("Open overview", "Naar overzicht")}
                    </Link>
                  ) : task.kind === "HANDOFF" ? (
                    <Link to={base + "notary"}>
                      {t("Prepare for notary", "Notarispakket")}
                    </Link>
                  ) : task.kind === "REVIEW" ? (
                    <Link to={base + "findings"}>
                      {t("Review findings", "Bekijk bevindingen")}
                    </Link>
                  ) : (
                    <Link to={base + "documents"}>
                      <Upload size={14} />
                      {t(
                        "Upload received document",
                        "Ontvangen document uploaden",
                      )}
                    </Link>
                  )}
                </>
              )}
            </div>
          </>
        )}
        {!processing && (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              const form = new FormData(event.currentTarget);
              const details = {
                revision,
                note: String(form.get("note") ?? ""),
                target_date: String(form.get("date") ?? "") || null,
              };
              if (task)
                save({ ...details, operation: "track", key: task.key, status });
              else
                save({
                  ...details,
                  operation: "create",
                  title: String(form.get("title")),
                  stage: form.get("stage") as Action["stage"],
                  recipient: form.get("recipient") as Action["recipient"],
                });
            }}
          >
            {!task && (
              <>
                <label>
                  {t("Task name", "Naam van de taak")}
                  <input
                    name="title"
                    required
                    maxLength={140}
                    pattern={".*\\S.*"}
                  />
                </label>
                <div className="j-fields">
                  <label>
                    {t("Stage", "Fase")}
                    <select name="stage" defaultValue={editor.stage}>
                      {Object.entries(stageLabels(t)).map(([k, v]) => (
                        <option key={k} value={k}>
                          {v}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    {t("Recipient", "Voor wie")}
                    <select name="recipient">
                      {Object.entries(roles(t)).map(([k, v]) => (
                        <option key={k} value={k}>
                          {v}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
              </>
            )}
            <div className="j-fields">
              {task && (
                <label>
                  {t("Action status", "Status van de actie")}
                  <select
                    value={status}
                    onChange={(e) =>
                      setStatus(e.target.value as Action["status"])
                    }
                  >
                    {task.options.map((s) => (
                      <option key={s} value={s}>
                        {s === "OPEN" && task.completed_at
                          ? t("Reopen", "Heropenen")
                          : s === "COMPLETED" && task.kind === "QUESTION"
                            ? t(
                                "Answer received · completed by you",
                                "Antwoord ontvangen · zelf afgerond",
                              )
                            : statuses(t)[s]}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <label>
                {t("Personal target date", "Eigen streefdatum")}
                <input
                  name="date"
                  type="date"
                  defaultValue={task?.target_date ?? ""}
                  max="9999-12-31"
                />
              </label>
            </div>
            {task?.completed_at && (
              <small>
                {t("Completed by you", "Zelf afgerond")} ·{" "}
                {dateText(task.completed_at, nl)}
              </small>
            )}
            <label>
              {t("Private note", "Privénotitie")}
              <textarea
                name="note"
                maxLength={600}
                rows={3}
                defaultValue={task?.note ?? ""}
              />
            </label>
            <small>
              {t(
                "Keep personal details out. Notes stay private and are excluded from the notary handoff. Your target date is a reminder only.",
                "Vermijd persoonsgegevens. Notities blijven privé en komen niet in het notarispakket. Je streefdatum is een geheugensteun.",
              )}
            </small>
            <p className="small">
              {t(
                "Tracking an action never verifies a document or changes a finding.",
                "Je opvolging bevestigt geen documenten en wijzigt geen bevindingen.",
              )}
            </p>
            {(error || stale) && (
              <p role="alert">
                {stale
                  ? t(
                      "This journey changed. Close and reopen the action to review the current version.",
                      "Het traject is gewijzigd. Sluit en heropen de actie voor de actuele versie.",
                    )
                  : error}
              </p>
            )}
            <div className="j-actions">
              <button disabled={pending || stale} className="button">
                {task
                  ? t("Save changes", "Wijzigingen opslaan")
                  : t("Add task", "Taak toevoegen")}
              </button>
              {task?.kind === "PERSONAL" && (
                <button
                  type="button"
                  className="text-button j-delete"
                  disabled={pending || stale}
                  onClick={() =>
                    removing
                      ? save({ operation: "remove", revision, key: task.key })
                      : setRemoving(true)
                  }
                >
                  {removing
                    ? t("Confirm removal", "Verwijdering bevestigen")
                    : t("Remove task", "Taak verwijderen")}
                </button>
              )}
            </div>
          </form>
        )}
      </div>
    </Modal>
  );
}
