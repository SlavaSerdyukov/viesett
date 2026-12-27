import type { Action } from "./contracts";
export type Translate = (en: string, nl: string) => string;
export const stageLabels = (t: Translate) => ({
  DISCOVERY: t("Property discovery", "Pand verkennen"),
  COLLECTION: t("Document collection", "Documenten verzamelen"),
  REVIEW: t("Due diligence", "Onderzoek"),
  CLARIFICATIONS: t("Clarifications", "Vragen stellen"),
  DECISION: t("Decision preparation", "Beslissing voorbereiden"),
  NOTARY: t("Notary preparation", "Notaris voorbereiden"),
});
export const roles = (t: Translate) => ({
  BUYER: t("You", "Jij"),
  SELLER: t("Seller", "Verkoper"),
  AGENT: t("Estate agent", "Makelaar"),
  SYNDIC: t("Syndic", "Syndicus"),
  NOTARY: t("Notary", "Notaris"),
  SPECIALIST: t("Technical professional", "Technisch deskundige"),
});
export const statuses = (t: Translate) => ({
  OPEN: t("Open", "Open"),
  IN_PROGRESS: t("In progress", "Bezig"),
  REQUESTED: t("Requested", "Opgevraagd"),
  AWAITING: t("Awaiting response", "Wacht op antwoord"),
  COMPLETED: t("Completed by you", "Zelf afgerond"),
  DISMISSED: t("No longer relevant to me", "Voor mij niet meer relevant"),
});
export const closed = (a: Action) =>
  a.status === "COMPLETED" || a.status === "DISMISSED";
export const dateText = (value: string, nl: boolean) =>
  new Intl.DateTimeFormat(nl ? "nl-BE" : "en-GB", {
    dateStyle: "medium",
    timeZone: "Europe/Brussels",
  }).format(new Date(value));
export const labelFor = (a: Action, t: Translate) =>
  a.kind === "PERSONAL"
    ? t("Personal task", "Eigen taak")
    : a.kind === "REQUEST"
      ? t("Document request", "Documentaanvraag")
      : a.kind === "ASSOCIATION"
        ? t("Property match", "Koppeling met het pand")
        : a.kind === "COPY"
          ? t("Document quality", "Documentkwaliteit")
          : a.kind === "CONFLICT"
            ? t("Conflicting information", "Tegenstrijdige informatie")
            : a.kind === "QUESTION"
              ? t("Clarification", "Verduidelijking")
              : stageLabels(t)[a.stage];
