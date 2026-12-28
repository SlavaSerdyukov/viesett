import { useState } from "react";

import { CopyButton, Citations, Empty, PageIntro } from "../components";
import type { DossierSnapshotResponse as Dossier } from "../contracts";
export function Questions({
  data,
  nl = false,
}: {
  data: Dossier;
  nl?: boolean;
}) {
  const [language, setLanguage] = useState(nl ? "nl" : "en");
  const roles = ["SELLER", "AGENT", "SYNDIC", "NOTARY"];
  return (
    <>
      <PageIntro
        title="A better conversation starts here"
        description="Specific questions based on the available information. Copy them for your next conversation."
      />
      {data.questions.length ? (
        <>
          <div className="section-heading">
            <span>{data.questions.length} questions to clarify</span>
            <CopyButton
              text={data.questions
                .map((q) =>
                  language === "nl" && q.question_text_nl
                    ? q.question_text_nl
                    : q.question_text,
                )
                .join("\n\n")}
            >
              Copy all questions
            </CopyButton>
          </div>
          {data.questions.some((q) => q.question_text_nl) && (
            <label className="question-language">
              Request language{" "}
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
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
                <h2 className="group-title">Ask the {role.toLowerCase()}</h2>
                {data.questions
                  .filter((q) => q.target_role === role)
                  .map((q) => (
                    <article
                      className="panel question"
                      key={q.key}
                      id={`question-${q.key}`}
                    >
                      <h3>
                        {language === "nl" && q.question_text_nl
                          ? q.question_text_nl
                          : q.question_text}
                      </h3>
                      <p>
                        <strong>Why:</strong> {q.reason}
                      </p>
                      <Citations sources={q.sources} wid={data.workspace.id} />
                      <CopyButton
                        text={
                          language === "nl" && q.question_text_nl
                            ? q.question_text_nl
                            : q.question_text
                        }
                      >
                        Copy question
                      </CopyButton>
                    </article>
                  ))}
              </section>
            ))}
        </>
      ) : (
        <Empty
          title="No questions yet"
          text="Questions appear when the available information reveals an open point or missing information."
        />
      )}
    </>
  );
}
