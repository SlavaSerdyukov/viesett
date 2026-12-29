import { LanguageSwitch } from "../LanguageSwitch";
import { say as ui } from "../language";
import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { privatePdf } from "../api";
import { Brand, ErrorMessage, Busy } from "../components";
export function PdfViewer() {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus();
  }, []);
  const { id = "", documentId = "" } = useParams(),
    [params] = useSearchParams(),
    [attempt, retry] = useState(0),
    [url, setUrl] = useState<string | null>(null),
    [nativeViewer, setNativeViewer] = useState(true),
    [error, setError] = useState<unknown>(null);
  const page = Math.min(500, Math.max(1, Number(params.get("page")) || 1));
  useEffect(() => {
    setUrl(null);
    setError(null);
    let active = true,
      objectUrl: string | null = null;
    const controller = new AbortController();
    void privatePdf(id, documentId, controller.signal)
      .then((value) => {
        objectUrl = value;
        if (active) setUrl(value);
        else URL.revokeObjectURL(value);
      })
      .catch((e) => {
        if (active) setError(e);
      });
    return () => {
      active = false;
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [id, documentId, attempt]);
  return (
    <main id="main" className="pdf-view">
      <h1 className="sr-only" tabIndex={-1} ref={heading}>
        {ui("Private source document", "Privébrondocument")}
      </h1>
      <header>
        <Brand />
        <LanguageSwitch />
        <Link to={`/workspaces/${id}/documents`}>
          {ui("Back to documents", "Terug naar documenten")}
        </Link>
        <span>
          {ui("Target page", "Doelpagina")} {page}
        </span>
        {url && (
          <a
            className="button secondary"
            href={url}
            download="property-document.pdf"
          >
            {ui("Download PDF", "Pdf downloaden")}
          </a>
        )}
      </header>
      <ErrorMessage error={error} />
      {!!error && (
        <button
          className="button secondary"
          onClick={() => retry((i) => i + 1)}
        >
          {ui("Try again", "Opnieuw proberen")}
        </button>
      )}
      {url && (
        <button
          className="text-button"
          onClick={() => setNativeViewer((shown) => !shown)}
        >
          {nativeViewer
            ? ui("Use download instead", "In plaats daarvan downloaden")
            : ui("Show PDF viewer", "Pdf-lezer tonen")}
        </button>
      )}
      {url && nativeViewer ? (
        <iframe
          title={
            ui(
              "Private document · target page ",
              "Privédocument · doelpagina ",
            ) + page
          }
          src={`${url}#page=${page}`}
          onError={() => setNativeViewer(false)}
        />
      ) : (
        !url &&
        !error && (
          <Busy>
            {ui("Opening private document…", "Privédocument openen…")}
          </Busy>
        )
      )}
      <p className="small muted">
        {ui("Target page", "Doelpagina")} {page}
        {ui(
          ". Page navigation depends on your browser's PDF viewer. No text highlighting is claimed.",
          ". Paginanavigatie hangt af van de pdf-lezer in je browser. Tekstmarkering is niet gegarandeerd.",
        )}
        {url &&
          ui(
            " If native PDF rendering is unavailable or blank, use Download PDF above. The file has already been fetched through your private session.",
            " Gebruik Pdf downloaden als het document niet verschijnt. Het bestand is al opgehaald via je privésessie.",
          )}
      </p>
    </main>
  );
}
