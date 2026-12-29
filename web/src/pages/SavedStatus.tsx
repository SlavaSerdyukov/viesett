import { useState, useId } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api";
import { activeDocumentJob } from "../polling";
import { importantFindings, missingInformation } from "../print-presentation";
import { say } from "../language";
import { kind, date } from "../copy";

export function SavedStatus({ id, name }: { id: string; name: string }) {
  const [expanded, toggle] = useState(false);
  const region = useId();

  return (
    <>
      <button
        className="text-button summary-toggle"
        aria-label={
          (expanded
            ? say("Hide status", "Status verbergen")
            : say("Check status", "Status bekijken")) +
          " · " +
          name
        }
        aria-controls={region}
        aria-expanded={expanded}
        onClick={() => toggle(!expanded)}
      >
        {expanded
          ? say("Hide status", "Status verbergen")
          : say("Check status", "Status bekijken")}
      </button>
      <div id={region} hidden={!expanded} className="saved-details">
        {expanded && <StatusDetails id={id} />}
      </div>
    </>
  );
}
function StatusDetails({ id }: { id: string }) {
  const { data, isFetching, isError, refetch } = useQuery({
    queryKey: ["dossier", id],
    queryFn: ({ signal }) => api.dossier(id, signal),
    staleTime: 0,
    gcTime: 0,
    retry: false,
  });
  return isError ? (
    <p role="alert">
      {say("Status unavailable.", "Status niet beschikbaar.")}{" "}
      <button className="text-button" onClick={() => void refetch()}>
        {say("Try again", "Opnieuw proberen")}
      </button>
    </p>
  ) : isFetching || !data ? (
    <p role="status">{say("Checking documents…", "Documenten controleren…")}</p>
  ) : (
    <>
      <p>
        <strong>
          {say("Supplied files", "Ontvangen bestanden")} ·{" "}
          {data.documents.length}
        </strong>{" "}
        · {say("Queued or processing", "In wachtrij of in verwerking")} ·{" "}
        {data.documents.filter((d) => activeDocumentJob(d.job_status)).length}
      </p>
      {!!data.documents.length && (
        <ul>
          {data.documents.map((d) => (
            <li key={d.id}>
              {kind(d.kind)} · {d.filename}
            </li>
          ))}
        </ul>
      )}
      <p>
        {say("Findings to review", "Te bekijken bevindingen")} ·{" "}
        {importantFindings(data).length} ·{" "}
        {say("Information gaps", "Ontbrekende informatie")} ·{" "}
        {missingInformation(data).length} ·{" "}
        {say("May apply", "Mogelijk van toepassing")} ·{" "}
        {data.completeness.conditional_count}
      </p>
      {data.property.stale && (
        <p>
          {say(
            "Check the latest official information.",
            "Controleer de actuele officiële gegevens.",
          )}
        </p>
      )}
      {data.truncated && (
        <p>
          {say(
            "Only the current selection is shown.",
            "Alleen de huidige selectie wordt getoond.",
          )}
        </p>
      )}
      <p className="small">
        {say("Last update", "Laatst bijgewerkt")} · {date(data.last_updated)}
      </p>
      <div className="resume-links">
        <Link to={"/workspaces/" + id + "/documents"}>
          {say("Review documents", "Documenten bekijken")}
        </Link>{" "}
        <Link to={"/workspaces/" + id + "/journey"}>
          {say("Resume preparation", "Voorbereiding hervatten")}
        </Link>{" "}
        <button className="text-button" onClick={() => void refetch()}>
          {say("Refresh status", "Status vernieuwen")}
        </button>
      </div>
    </>
  );
}
