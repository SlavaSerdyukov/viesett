import type { DossierSnapshotResponse } from "./contracts";

export function activeDocumentJob(status: string | null | undefined) {
  return ["QUEUED", "RUNNING", "FAILED_RETRYABLE"].includes(status ?? "");
}

export function processingInterval(
  data: DossierSnapshotResponse | undefined,
  failures: number,
  now = Date.now(),
  observedSince = 0,
) {
  if (
    failures >= 4 ||
    !data?.documents.some((d) => {
      const since = new Date(d.processing_since ?? d.created_at).getTime();
      return activeDocumentJob(d.job_status)
        ? now - Math.max(observedSince, since) < 120_000
        : ["PENDING", "IN_PROGRESS"].includes(d.status) &&
            now - since < 120_000;
    })
  )
    return false;
  return Math.min(30_000, 3000 * 2 ** failures);
}
