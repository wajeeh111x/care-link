import {
  listAppointments,
  transition,
  type Appointment,
} from "../lib/appointments";
import { ApiError, apiRequest, initializeProtectedSession } from "../lib/auth";
import { showAvatar } from "../lib/avatar";

const root = document.querySelector<HTMLElement>("#appointments")!;
const feedback = document.querySelector<HTMLElement>("#feedback")!;
const tabs = Array.from(
  document.querySelectorAll<HTMLButtonElement>(".appointment-tabs [data-tab]"),
);
let active = "upcoming";
const items: Appointment[] = [];
type Rating = { appointment_id: string; rating: number };
const scores = new Map<string, number>();
const cards = new Map<string, HTMLElement>();

async function readRatings() {
  for (const row of await apiRequest<Rating[]>("/reviews/mine")) {
    scores.set(row.appointment_id, row.rating);
  }
}

function review(container: HTMLElement, id: string, loaded: boolean) {
  const score = scores.get(id);
  if (score) {
    container.textContent = "Your rating: " + score + "/5 · Review submitted";
    return;
  }
  if (!loaded) {
    container.textContent = "Could not check previous ratings. ";
    const retry = document.createElement("button");
    retry.textContent = "Retry";
    retry.onclick = async () => {
      retry.disabled = true;
      try {
        await readRatings();
        review(container, id, true);
      } catch {
        retry.disabled = false;
      }
    };
    container.append(retry);
    return;
  }
  container.innerHTML = `<form><label>Rating
    <select required name="rating"><option value="">Choose a rating</option>
    <option>5</option><option>4</option><option>3</option><option>2</option><option>1</option></select></label>
    <label>Optional feedback<input maxlength="2000" name="feedback" placeholder="Avoid private medical details"></label>
    <button type="submit">Review doctor</button><span role="status"></span></form>`;
  const form = container.querySelector("form")!;
  const submit = form.querySelector("button")!;
  const status = form.querySelector("span")!;
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    const data = new FormData(form);
    submit.disabled = true;
    status.textContent = "Sending…";
    try {
      const saved = await apiRequest<Rating>(
        "/reviews/appointments/" + encodeURIComponent(id),
        {
          method: "POST",
          body: JSON.stringify({
            rating: Number(data.get("rating")),
            feedback: String(data.get("feedback") || "").trim(),
          }),
        },
      );
      scores.set(id, saved.rating);
      review(container, id, true);
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        container.textContent =
          "Review already submitted for this appointment.";
        try {
          await readRatings();
          if (scores.has(id)) review(container, id, true);
        } catch {
          return;
        }
      } else {
        status.textContent = "Unable to submit your review. Please retry.";
        submit.disabled = false;
      }
    }
  };
}

function card(a: Appointment) {
  const el = document.createElement("article");
  el.className = "glass-panel p-4";
  const date = document.createElement("strong");
  date.textContent = new Date(a.start_at).toLocaleString();
  const info = document.createElement("p");
  info.textContent =
    a.status.replaceAll("_", " ") + " · " + a.consultation_type;
  const avatar = document.createElement("span");
  avatar.setAttribute("aria-hidden", "true");
  el.append(avatar, date, info);
  queueMicrotask(() => void showAvatar(avatar, a.doctor_id, "Dr"));
  if (a.status === "completed") {
    const link = document.createElement("a");
    link.href = "/patient/records#signed-soap";
    link.textContent = "View signed reports";
    const box = document.createElement("div");
    box.textContent = "Checking rating…";
    box.dataset.rating = a.id;
    el.append(link, box);
  }
  if (a.status === "requested" || a.status === "confirmed") {
    const cancel = document.createElement("button");
    cancel.className = "btn-secondary";
    cancel.textContent = "Cancel appointment";
    cancel.onclick = async () => {
      if (!window.confirm("Cancel this appointment?")) return;
      cancel.disabled = true;
      try {
        const saved = await transition(a.id, "cancel", "Patient cancellation");
        a.status = saved.status;
        cards.set(a.id, card(a));
        render();
      } catch {
        cancel.disabled = false;
        feedback.textContent = "Cancellation failed. Try again.";
      }
    };
    el.append(cancel);
  }
  return el;
}

function render() {
  const rows = items
    .filter((a) => {
      if (active === "completed") return a.status === "completed";
      if (active === "cancelled")
        return a.status === "cancelled" || a.status === "no_show";
      return (
        a.status === "in_progress" ||
        (["requested", "confirmed"].includes(a.status) &&
          Date.parse(a.end_at) > Date.now())
      );
    })
    .sort(
      (a, b) =>
        (active === "upcoming" ? 1 : -1) *
        (Date.parse(a.start_at) - Date.parse(b.start_at)),
    );
  root.replaceChildren(...rows.map((a) => cards.get(a.id)!));
  feedback.textContent = rows.length
    ? rows.length + " appointment" + (rows.length === 1 ? "" : "s")
    : "No " + active + " appointments.";
}

async function load() {
  const user = await initializeProtectedSession();
  if (user.role !== "patient") return;
  for (let page = 1; ; page++) {
    const data = await listAppointments("?page=" + page + "&page_size=100");
    items.push(...data.items);
    if (!data.items.length || items.length >= data.total || data.page !== page)
      break;
  }
  for (const a of items) cards.set(a.id, card(a));
  render();
  if (items.some((a) => a.status === "completed")) {
    const loaded = await readRatings().then(
      () => true,
      () => false,
    );
    for (const [id, el] of cards) {
      const box = el.querySelector<HTMLElement>("[data-rating]");
      if (box) review(box, id, loaded);
    }
  }
}
for (const tab of tabs)
  tab.onclick = () => {
    active = tab.dataset.tab!;
    for (const other of tabs) {
      other.classList.toggle("active", other === tab);
      other.setAttribute("aria-pressed", String(other === tab));
    }
    render();
  };
void load().catch(() => {
  feedback.textContent = "Unable to load appointments. Refresh to retry.";
});
