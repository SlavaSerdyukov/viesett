import { useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "./api";
import { date } from "./copy";
import { ErrorMessage } from "./components";
import type {
  ContextAnswerResponse,
  DossierSnapshotResponse,
  MissingContextQuestion,
} from "./contracts";

const intents: Record<string, string> = {
  PURCHASE: "Considering a purchase",
  OTHER: "Another situation",
  NOT_SURE: "Not sure",
};

export function contextSummary(answer: ContextAnswerResponse) {
  if (answer.code === "KNOWN_DEED_DATE")
    return `Buyer-provided deed date: ${date(answer.value)}. Confirm any provisional timeline against the deed or with the notary. The answer does not establish an obligation or who pays.`;
  const review = answer.review_needed
    ? " The recorded transaction information differs from the answer. Ask your notary to confirm which checks apply."
    : " Any applicability suggested by this answer needs confirmation.";
  return `Buyer-provided purchase context: ${intents[answer.value]}.${review}`;
}

export function TransactionContext({
  data,
}: {
  data: DossierSnapshotResponse;
}) {
  const client = useQueryClient(),
    heading = useRef<HTMLHeadingElement>(null);
  const [values, setValues] = useState<Record<string, string>>({}),
    [busy, setBusy] = useState(false),
    [error, setError] = useState<unknown>(null);
  if (!data.context_questions?.length && !data.context_answers?.length)
    return null;

  async function save(code: MissingContextQuestion["code"], clear = false) {
    setBusy(true);
    setError(null);
    try {
      const args: [] | [typeof code] = code === "KNOWN_DEED_DATE" ? [] : [code];
      const result = clear
        ? await api.clearContext(data.workspace.id, ...args)
        : await api.answerContext(data.workspace.id, values[code], ...args);
      client.setQueryData(["dossier", data.workspace.id], result);
      setValues((old) => ({ ...old, [code]: "" }));
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
      heading.current?.focus();
    }
  }
  return (
    <section className="panel context-panel" aria-busy={busy}>
      <h2 tabIndex={-1} ref={heading}>
        One transaction detail to clarify
      </h2>
      {data.context_questions?.map((q) => {
        const input =
          q.answer_type === "DATE" ? "deed-date" : "purchase-intent";
        return (
          <form
            key={q.code}
            onSubmit={(e) => {
              e.preventDefault();
              void save(q.code);
            }}
          >
            <p>{q.question}</p>
            <p>{q.why_needed}</p>
            <p className="small muted">{q.source_preference}</p>
            {q.answer_type === "DATE" ? (
              <>
                <label htmlFor={input}>Known signed deed date</label>
                <input
                  id={input}
                  type="date"
                  min="1900-01-01"
                  max={new Date().toLocaleDateString("en-CA")}
                  value={values[q.code] ?? ""}
                  onChange={(e) =>
                    setValues({ ...values, [q.code]: e.target.value })
                  }
                  required
                  disabled={busy}
                />
              </>
            ) : (
              <>
                <label htmlFor={input}>Purchase context</label>
                <select
                  id={input}
                  value={values[q.code] ?? ""}
                  onChange={(e) =>
                    setValues({ ...values, [q.code]: e.target.value })
                  }
                  required
                  disabled={busy}
                >
                  <option value="">Choose an answer</option>
                  {Object.entries(q.choices).map(([v, name]) => (
                    <option value={v} key={v}>
                      {name}
                    </option>
                  ))}
                </select>
              </>
            )}
            <button className="button secondary" disabled={busy}>
              Use as unverified transaction context
            </button>
            <p className="small">
              Optional. If you do not know, leave this for your notary; the rest
              of your dossier remains usable.
            </p>
          </form>
        );
      })}
      {data.context_answers?.map((a) => (
        <div key={a.evidence_id}>
          <p>{contextSummary(a)} · Unverified</p>
          <button
            className="text-button"
            disabled={busy}
            onClick={() => void save(a.code, true)}
          >
            Remove my answer
          </button>
        </div>
      ))}
      <ErrorMessage error={error} />
    </section>
  );
}
