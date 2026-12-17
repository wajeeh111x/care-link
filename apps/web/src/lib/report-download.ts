import { apiDownload, ApiError } from "./auth";

export function bindPatientReportDownload() {
  const button = document.querySelector<HTMLButtonElement>("#download-report");
  const status = document.querySelector<HTMLElement>("#pdf-status");
  if (!button || !status) return;
  button.addEventListener("click", async () => {
    if (button.disabled) return;
    const label = button.textContent;
    button.disabled = true;
    button.textContent = "Preparing PDF…";
    status.textContent = "Generating your report. This may take a moment.";
    try {
      const blob = await apiDownload("/patients/me/comprehensive-report.pdf");
      if ((await blob.slice(0, 5).text()) !== "%PDF-") {
        status.textContent = "The server did not return a PDF. Please retry.";
        return;
      }
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "carelink-medical-report.pdf";
      document.body.append(link);
      try {
        link.click();
        status.textContent = "Download requested. Check your browser’s downloads.";
      } finally {
        link.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      }
    } catch (error) {
      status.textContent = error instanceof ApiError && error.status === 401
        ? "Please sign in again to download your report."
        : "Could not prepare the PDF. Please try again.";
    } finally {
      button.textContent = label;
      button.disabled = false;
    }
  });
}
