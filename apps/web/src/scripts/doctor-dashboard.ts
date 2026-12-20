import { initializeProtectedSession, apiRequest } from "../lib/auth";
import { listAppointments, type Appointment } from "../lib/appointments";
import { listLinkedPatients } from "../lib/patient-records";
import { showAvatar } from "../lib/avatar";

const canvas = document.querySelector<HTMLCanvasElement>("#round-heart")!;
const button = document.querySelector<HTMLButtonElement>("#round-motion")!;
void import("./beating-heart")
  .then(({ mountHeart }) => mountHeart(canvas, button))
  .catch(() => {
    canvas.parentElement!.style.display = "none";
    canvas.parentElement!.parentElement!.style.gridTemplateColumns = "1fr";
  });
const list = document.querySelector<HTMLElement>("#round-list")!;
const label = document.querySelector<HTMLElement>("#round-label")!;
const heading = document.querySelector<HTMLElement>("#round-name")!;
const timing = document.querySelector<HTMLElement>("#round-time")!;
const record = document.querySelector<HTMLAnchorElement>("#round-record")!;
const totals = document.querySelector<HTMLElement>("#round-totals")!;
const names = new Map<string, string>();
const clock = new Intl.DateTimeFormat("en-US", {
  hour: "numeric",
  minute: "2-digit",
});
const day = new Intl.DateTimeFormat("en-US", {
  weekday: "short",
  month: "short",
  day: "numeric",
});
const visitType = (a: Appointment) => a.consultation_type.replaceAll("_", " ");
const records = (a: Appointment) =>
  "/doctor/patient-records?" +
  new URLSearchParams({ patient_id: a.patient_id, appointment_id: a.id });
function render(items: Appointment[]) {
  const now = Date.now();
  const visits = items
    .filter(
      (a) =>
        a.status === "in_progress" ||
        (["confirmed", "requested"].includes(a.status) &&
          Date.parse(a.end_at) > now),
    )
    .sort(
      (a, b) =>
        Number(b.status === "in_progress") -
          Number(a.status === "in_progress") ||
        Date.parse(a.start_at) - Date.parse(b.start_at),
    );
  const next = visits[0];
  record.hidden = true;
  timing.textContent = "";
  list.replaceChildren();
  if (next) {
    const start = new Date(next.start_at);
    const minutes = Math.ceil((start.getTime() - now) / 60000);
    label.textContent =
      next.status === "in_progress"
        ? "Visit in progress"
        : next.status === "requested"
          ? "Awaiting confirmation"
          : minutes <= 0
            ? "Scheduled now"
            : "Next confirmed visit";
    heading.textContent = names.get(next.patient_id) || "Patient visit";
    timing.textContent = [
      day.format(start),
      clock.format(start) + " – " + clock.format(new Date(next.end_at)),
      visitType(next),
      minutes > 0 && minutes <= 60 ? "In " + minutes + " min" : "",
    ]
      .filter(Boolean)
      .join(" · ");
    if (names.has(next.patient_id)) {
      record.href = records(next);
      record.hidden = false;
    }
  } else {
    label.textContent = "Schedule";
    heading.textContent = "No upcoming visits";
    list.textContent = "No visits scheduled.";
  }
  for (const a of visits.slice(0, 6)) {
    const row = document.createElement("a");
    row.className = "round-row " + a.status;
    row.href = names.has(a.patient_id) ? records(a) : "/doctor/appointments";
    const start = new Date(a.start_at);
    const when = document.createElement("div");
    when.textContent = clock.format(start);
    const date = document.createElement("small");
    date.textContent = day.format(start);
    when.append(date);
    const info = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = names.get(a.patient_id) || "Patient visit";
    const type = document.createElement("small");
    type.textContent = visitType(a);
    info.append(name, type);
    const badge = document.createElement("em");
    badge.textContent = a.status.replaceAll("_", " ");
    const avatar = document.createElement("span");
    avatar.setAttribute("aria-hidden", "true");
    row.append(avatar, when, info, badge);
    list.append(row);
    void showAvatar(avatar, a.patient_id, name.textContent);
  }
  totals.textContent =
    visits.length +
    " upcoming or active · " +
    visits.filter((a) => a.status === "requested").length +
    " pending · " +
    items.filter((a) => a.status === "completed").length +
    " completed";
}

async function startDashboard() {
  const user = await initializeProtectedSession();
  if (user.role !== "doctor") return;
  const now = new Date();
  document.querySelector("#round-date")!.textContent =
    now.toLocaleDateString("en-US", { dateStyle: "full" }) +
    " · " +
    clock.resolvedOptions().timeZone;
  void apiRequest<{ full_name?: string }>("/doctors/me")
    .then((profile) => {
      const title = document.querySelector("#main h1");
      if (title && profile.full_name)
        title.textContent =
          "Good " +
          (now.getHours() < 12
            ? "morning"
            : now.getHours() < 17
              ? "afternoon"
              : "evening") +
          ", " +
          profile.full_name;
    })
    .catch(() => {
      /* Keep the layout heading if the profile is unavailable. */
    });
  const reviews = document.createElement("details");
  totals.after(reviews);
  const summary = document.createElement("summary");
  summary.textContent = "Loading patient ratings…";
  summary.style.cursor = "pointer";
  reviews.append(summary);
  void apiRequest<{average:number; count:number; recent:{rating:number; feedback:string|null}[]}>("/reviews/received")
    .then(data => {
      summary.textContent = data.count
        ? "★ " + data.average.toFixed(1) + " / 5 · Patient reviews (" + data.count + ")"
        : "No patient reviews yet";
      for (const item of data.recent) {
        const line = document.createElement("p");
        line.textContent = item.rating + "/5" + (item.feedback ? " · " + item.feedback : "");
        line.style.overflowWrap = "anywhere";
        reviews.append(line);
      }
    }).catch(() => { summary.textContent = "Patient ratings unavailable"; });
  const linked = listLinkedPatients("").catch(() => []);
  const items: Appointment[] = [];
  for (let page = 1; ; page++) {
    const result = await listAppointments("?page_size=100&page=" + page);
    items.push(...result.items);
    if (
      !result.items.length ||
      items.length >= result.total ||
      result.page !== page
    )
      break;
  }
  render(items);
  for (const patient of await linked)
    names.set(patient.patient_id, patient.full_name);
  render(items);
  const timer = window.setInterval(() => {
    if (!document.hidden && !list.contains(document.activeElement))
      render(items);
  }, 60000);
  window.addEventListener("pagehide", (event) => {
    if (!event.persisted) clearInterval(timer);
  });
}
void startDashboard().catch(() => {
  heading.textContent = "Schedule unavailable";
  list.textContent = "Open the calendar or refresh to try again.";
});
