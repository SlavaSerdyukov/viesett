import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../api";
import { useAccess } from "../access";

const messages = {
  queued: ["Queued for upload", "In wachtrij"],
  sending: ["Uploading", "Bezig met uploaden"],
  received: ["Received", "Ontvangen"],
  pending: ["Not yet uploaded", "Nog niet geüpload"],
  unknown: [
    "Receipt uncertain. Check the document list before retrying.",
    "Ontvangst onzeker. Controleer de documenten voor u opnieuw probeert.",
  ],
  invalid: [
    "Failed. Choose a valid PDF.",
    "Mislukt. Kies een geldig PDF-bestand.",
  ],
  large: [
    "Failed. Choose a smaller PDF.",
    "Mislukt. Kies een kleiner PDF-bestand.",
  ],
  auth: [
    "Upload stopped. Reconnect and check the document list.",
    "Upload gestopt. Meld u opnieuw aan en controleer de documenten.",
  ],
  limited: [
    "Awaiting retry. Wait a minute before trying again.",
    "Wacht een minuut voor u opnieuw probeert.",
  ],
  service: [
    "Awaiting retry. The service is temporarily unavailable.",
    "Wacht op nieuwe poging. De dienst is tijdelijk niet beschikbaar.",
  ],
  stopped: [
    "Upload stopped. Refresh your dossier before retrying.",
    "Upload gestopt. Vernieuw uw dossier voor u opnieuw probeert.",
  ],
} as const;

type State = keyof typeof messages;
type Entry = { name: string; file?: File; state: State; uncertain?: boolean };

// File names are not identity. This digest uses the same bytes as server deduplication.
async function reconcile(wid: string, file: File) {
  try {
    const bytes = await file.arrayBuffer();
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    const hex = Array.from(hash, (b) => b.toString(16).padStart(2, "0")).join(
      "",
    );
    const list = await api.receipts(wid);
    return list.some(
      (d) =>
        d.workspace_id === wid && d.status !== "DELETED" && d.sha256 === hex,
    );
  } catch (error) {
    if (error instanceof ApiError && [401, 403, 429].includes(error.status))
      throw error;
    return undefined;
  }
}

function failure(error: unknown): State {
  if (!(error instanceof ApiError)) return "unknown";
  switch (error.status) {
    case 413:
      return "large";
    case 415:
    case 422:
      return "invalid";
    case 401:
    case 403:
      return "auth";
    case 429:
      return "limited";
    default:
      return error.status >= 500 || error.status === 408
        ? "unknown"
        : "stopped";
  }
}

export function useBatch(
  wid: string,
  maxBytes: number,
  setBusy: (busy: boolean) => void,
  complete: () => void,
) {
  const access = useAccess();
  const client = useQueryClient();
  const [rows, setRows] = useState<Entry[]>([]);
  const active = useRef(false);
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    const warn = (e: BeforeUnloadEvent) => {
      if (active.current) {
        e.preventDefault();
        e.returnValue = true;
      }
    };
    window.addEventListener("beforeunload", warn);
    return () => {
      mounted.current = false;
      window.removeEventListener("beforeunload", warn);
    };
  }, []);

  function submit(list: Entry[], indexes: number[]) {
    access.uploads(async () => {
      if (!mounted.current || active.current) return;
      active.current = true;
      setBusy(true);
      const next = [...list];
      function change(i: number, state: State, uncertain = false) {
        next[i] = {
          ...next[i],
          state,
          uncertain,
          file: state === "received" ? undefined : next[i].file,
        };
        if (mounted.current) setRows([...next]);
      }
      for (const i of indexes) change(i, "queued", next[i].uncertain);
      try {
        for (const i of indexes) {
          const { file, uncertain } = next[i];
          if (!mounted.current || !file) break;
          if (
            !file.size ||
            file.size > maxBytes ||
            !file.name.toLowerCase().endsWith(".pdf")
          ) {
            change(i, file.size > maxBytes ? "large" : "invalid");
            continue;
          }
          change(i, "sending");
          try {
            if (uncertain) {
              const found = await reconcile(wid, file);
              if (found) {
                change(i, "received");
                continue;
              }
              if (found === undefined) {
                change(i, "unknown", true);
                break;
              }
            }
            if (!mounted.current) break;
            const data = await api.upload(wid, file);
            if (!mounted.current) break;
            client.setQueryData(["dossier", wid], data);
            change(i, "received");
          } catch (error) {
            if (!mounted.current) break;
            const state = failure(error);
            if (state === "invalid" || state === "large") {
              change(i, state);
              continue;
            }
            if (state === "unknown") {
              try {
                const found = await reconcile(wid, file);
                if (found) {
                  change(i, "received");
                  continue;
                }
                change(
                  i,
                  found === false &&
                    error instanceof ApiError &&
                    error.status === 503
                    ? "service"
                    : "unknown",
                  true,
                );
              } catch (checkError) {
                change(i, failure(checkError), true);
              }
            } else change(i, state, !!uncertain);
            // No automatic resend. A service, session or transport issue pauses the queue.
            break;
          }
        }
      } finally {
        if (mounted.current) {
          next.forEach((item, i) => {
            if (item.state === "queued") change(i, "pending", item.uncertain);
          });
          await Promise.all(
            ["dossier", "journey"].map((key) =>
              client.invalidateQueries({ queryKey: [key, wid] }),
            ),
          );
          if (mounted.current) {
            setBusy(false);
            complete();
          }
        }
        active.current = false;
      }
    });
  }
  function start(files: FileList | null) {
    if (!files?.length || active.current) return;
    const previous = rows.some((row) => row.file) ? rows : [];
    const added = Array.from(files, (file) => ({
      name: file.name,
      file,
      state: "pending" as const,
    }));
    // A cancelled or failed policy review must not make a selection disappear.
    setRows([...previous, ...added]);
    submit(
      [...previous, ...added],
      added.map((_, i) => previous.length + i),
    );
  }
  return {
    rows,
    reviewing: access?.working ?? true,
    start,
    clear: () => setRows([]),
    retry: () =>
      submit(
        rows,
        rows.flatMap((row, i) => (row.file ? [i] : [])),
      ),
  };
}

export function UploadProgress({
  batch,
  nl,
  disabled,
}: {
  batch: ReturnType<typeof useBatch>;
  nl: boolean;
  disabled: boolean;
}) {
  const { rows } = batch;
  if (!rows.length) return null;
  const received = rows.filter((row) => row.state === "received").length;
  const failed = rows.filter(
    (row) => row.state === "large" || row.state === "invalid",
  ).length;
  const retry = received < rows.length && !disabled;
  return (
    <section className="panel upload-progress">
      <h2>{nl ? "Uploadstatus" : "Upload status"}</h2>
      <p role="status">
        {nl
          ? `${received} van ${rows.length} bestanden ontvangen.`
          : `${received} of ${rows.length} files received.`}{" "}
        {!!failed &&
          (nl
            ? `${failed} mislukt.`
            : failed === 1
              ? "1 file could not be uploaded."
              : `${failed} files could not be uploaded.`)}
      </p>
      <ol>
        {rows.map((entry, i) => (
          <li key={i}>
            <bdi>{entry.name}</bdi> ·{" "}
            <strong>{messages[entry.state][nl ? 1 : 0]}</strong>
          </li>
        ))}
      </ol>
      <p className="small">
        {nl
          ? "Ontvangst bevestigt geen goedkeuring of analyse. Identieke bestanden delen één document."
          : "Receipt is separate from safety checks and analysis. Identical files share one document."}
      </p>
      {received < rows.length && (
        <p className="small">
          {nl
            ? "Blijf op deze pagina. Controleer na vertrek of herladen de lijst en selecteer ontbrekende bestanden opnieuw."
            : "Stay on this page. After leaving or reloading, check the list and reselect missing files."}
        </p>
      )}
      {retry && (
        <button className="button secondary" onClick={batch.retry}>
          {nl
            ? "Ontbrekende uploads opnieuw proberen"
            : "Retry outstanding uploads"}
        </button>
      )}
      {!disabled && (
        <button className="text-button" onClick={batch.clear}>
          {nl ? "Uploadlijst sluiten" : "Dismiss upload list"}
        </button>
      )}
    </section>
  );
}
