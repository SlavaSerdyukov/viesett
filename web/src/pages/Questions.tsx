import { dutchText } from "../dutch";
import { say as ui } from "../language";
import { useState } from "react";

import { CopyButton, Citations, Empty, PageIntro } from "../components";
import type { DossierSnapshotResponse as Dossier } from "../contracts";
export function Questions({
  data,
  nl = false,
  print = false,
}: {
  data: Dossier;
  nl?: boolean;
  print?: boolean;
}) {
  const [override, setLanguage] = useState<{ nl: boolean; value: string }>();
  const language = override?.nl === nl ? override.value : nl ? "nl" : "en";
  const roles = ["SELLER", "AGENT", "SYNDIC", "NOTARY"];
  return (
    <>
      {print ? (
        <h2 className="print-questions">
          {ui("Questions for your review", "Vragen voor je bespreking")}
        </h2>
      ) : (
        <PageIntro
          title={ui(
            "A better conversation starts here",
            "Een beter gesprek begint hier",
          )}
          description={ui(
            "Specific questions based on the available information. Copy them for your next conversation.",
            "Gerichte vragen op basis van de beschikbare informatie. Kopieer ze voor je volgende gesprek.",
          )}
        />
      )}
      {data.questions.length ? (
        <>
          {!print && (
            <div className="section-heading">
              <span>
                {data.questions.length}{" "}
                {ui("questions to clarify", "vragen ter verduidelijking")}
              </span>
              <CopyButton
                text={data.questions
                  .map((q) =>
                    language === "nl"
                      ? (q.question_text_nl ?? dutchText(q.question_text))
                      : q.question_text,
                  )
                  .join("\n\n")}
              >
                {ui("Copy all questions", "Alle vragen kopiëren")}
              </CopyButton>
            </div>
          )}
          {!print && data.questions.some((q) => q.question_text_nl) && (
            <label className="question-language">
              {ui("Request language", "Taal van de aanvraag")}{" "}
              <select
                value={language}
                onChange={(e) => setLanguage({ nl, value: e.target.value })}
              >
                <option value="en">English</option>
                <option value="nl">Nederlands</option>
              </select>
            </label>
          )}
          {roles
            .filter((role) =>
              data.questions.some((q) => q.target_role === role),
            )
            .map((role) => (
              <section key={role}>
                <h2 className="group-title">
                  {nl
                    ? (
                        {
                          SELLER: "Vraag de verkoper",
                          AGENT: "Vraag de makelaar",
                          SYNDIC: "Vraag de syndicus",
                          NOTARY: "Vraag de notaris",
                        } as Record<string, string>
                      )[role]
                    : "Ask the " + role.toLowerCase()}
                </h2>
                {data.questions
                  .filter((q) => q.target_role === role)
                  .map((q) => (
                    <article
                      className="panel question"
                      key={q.key}
                      id={`question-${q.key}`}
                    >
                      <h3 lang={language}>
                        {language === "nl"
                          ? (q.question_text_nl ?? dutchText(q.question_text))
                          : q.question_text}
                      </h3>
                      <p>
                        <strong>{ui("Why:", "Waarom:")}</strong> {q.reason}
                      </p>
                      <Citations sources={q.sources} wid={data.workspace.id} />
                      <CopyButton
                        text={
                          language === "nl"
                            ? (q.question_text_nl ?? dutchText(q.question_text))
                            : q.question_text
                        }
                      >
                        {ui("Copy question", "Vraag kopiëren")}
                      </CopyButton>
                    </article>
                  ))}
              </section>
            ))}
        </>
      ) : (
        <Empty
          title={ui("No questions yet", "Nog geen vragen")}
          text={ui(
            "Questions appear when the available information reveals an open point or missing information.",
            "Vragen verschijnen zodra de beschikbare informatie een open punt of ontbrekend gegeven aan het licht brengt.",
          )}
        />
      )}
    </>
  );
}
