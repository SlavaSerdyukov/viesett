import { useState } from "react";
import { api } from "./api";
import type { HandoffItem } from "./contracts";
import { statuses, roles, type Translate } from "./journey-copy";
function text(item: HandoffItem, t: Translate) {
  return (
    roles(t)[item.recipient] +
    " · " +
    statuses(t)[item.status] +
    " — " +
    t(item.question, item.question_nl)
  );
}
export function HandoffSelection({
  wid,
  nl = false,
}: {
  wid: string;
  nl?: boolean;
}) {
  const t: Translate = (en, du) => (nl ? du : en);
  const [items, setItems] = useState<HandoffItem[] | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  async function load() {
    setBusy(true);
    setFailed(false);
    setSelected([]);
    setItems(null);
    try {
      setItems(await api.handoffItems(wid));
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }
  const include = items?.filter((x) => selected.includes(x.key)) ?? [];
  return (
    <>
      <div className="handoff-selection" lang={nl ? "nl" : "en"}>
        <button
          className="button secondary"
          onClick={() => void load()}
          disabled={busy}
        >
          {items
            ? t("Refresh and clear selections", "Vernieuw en wis selectie")
            : t("Select buyer follow-ups", "Kies op te volgen vragen")}
        </button>
        {failed && (
          <p role="alert">
            {t(
              "Could not load follow-ups. Try again.",
              "Vragen laden mislukt. Probeer opnieuw.",
            )}
          </p>
        )}
        {items && (
          <>
            <p>
              {t(
                "Only tick items you want to add to this printout. Personal tasks and private notes are excluded.",
                "Vink alleen aan wat je wilt afdrukken. Eigen taken en privénotities zijn uitgesloten.",
              )}
            </p>
            {items.length === 0 && (
              <p>
                {t(
                  "No current requests or questions to add.",
                  "Er zijn geen actuele vragen of aanvragen om toe te voegen.",
                )}
              </p>
            )}
            {items.map((item) => (
              <label key={item.key}>
                <input
                  type="checkbox"
                  checked={selected.includes(item.key)}
                  onChange={(e) =>
                    setSelected(
                      e.target.checked
                        ? [...selected, item.key]
                        : selected.filter((k) => k !== item.key),
                    )
                  }
                />
                {text(item, t)}
              </label>
            ))}
          </>
        )}
      </div>
      {include.length > 0 && (
        <section lang={nl ? "nl" : "en"}>
          <h2>
            {t(
              "Follow-ups selected by the buyer",
              "Door de koper geselecteerde vragen",
            )}
          </h2>
          <p>
            {t(
              "Buyer-reported status only. Completion does not confirm the underlying facts.",
              "De koper heeft deze status opgegeven. Afronding bevestigt de onderliggende feiten niet.",
            )}
          </p>
          <ul>
            {include.map((item) => (
              <li key={item.key}>{text(item, t)}</li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
