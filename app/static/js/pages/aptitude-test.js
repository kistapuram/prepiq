// Timed aptitude test: question navigation, countdown, answer persistence and submission.
import { api } from "../api.js";
import { confirmDialog } from "../components/modal.js";
import { toast } from "../components/toast.js";
import { setLoading } from "../forms.js";
import { EASE, motionOK } from "../motion.js";

const root = document.getElementById("test");
const questions = [...root.querySelectorAll(".question")];
const palette = [...root.querySelectorAll("[data-jump]")];
const storageKey = `prepiq:aptitude:${root.dataset.attempt}`;
const deadline = Date.now() + Number(root.dataset.remaining) * 1000;

const el = {
  prev: document.getElementById("prev"),
  next: document.getElementById("next"),
  clear: document.getElementById("clear"),
  submit: document.getElementById("submit-test"),
  timer: document.getElementById("timer"),
  timerText: document.getElementById("timer-text"),
  progress: document.getElementById("progress"),
  answered: document.getElementById("answered-count"),
};

let current = 0;
let submitted = false;
let timerId = null;
let answers = {}; // question id -> selected option index

// ---- Persistence (survives an accidental refresh; the server timer keeps running) ----
function restore() {
  try {
    answers = JSON.parse(sessionStorage.getItem(storageKey) || "{}");
  } catch {
    answers = {};
  }
  Object.entries(answers).forEach(([questionId, choice]) => {
    const input = root.querySelector(`input[name="q-${questionId}"][value="${choice}"]`);
    if (input) input.checked = true;
  });
}

function persist() {
  try {
    sessionStorage.setItem(storageKey, JSON.stringify(answers));
  } catch {
    /* storage unavailable: answers stay in memory */
  }
}

// ---- Rendering ----
function refresh() {
  const answeredCount = Object.keys(answers).length;
  el.answered.textContent = answeredCount;
  el.progress.style.transform = `scaleX(${answeredCount / questions.length})`;
  el.prev.disabled = current === 0;
  el.next.disabled = current === questions.length - 1;

  palette.forEach((button, index) => {
    const isAnswered = questions[index].dataset.question in answers;
    button.classList.toggle("bg-brand-500", isAnswered);
    button.classList.toggle("border-brand-500", isAnswered);
    button.classList.toggle("text-white", isAnswered);
    button.classList.toggle("ring-2", index === current);
    button.classList.toggle("ring-brand-300", index === current);
    button.setAttribute("aria-current", index === current ? "step" : "false");
  });
}

function show(index) {
  if (index === current || index < 0 || index >= questions.length) return;
  const direction = index > current ? 1 : -1;
  questions[current].hidden = true;
  current = index;
  const section = questions[current];
  section.hidden = false;
  if (motionOK()) {
    window.gsap.fromTo(section, { opacity: 0, x: 28 * direction }, { opacity: 1, x: 0, duration: 0.35, ease: EASE.out, clearProps: "transform" });
  }
  refresh();
  section.querySelector("input")?.focus({ preventScroll: true });
}

// ---- Timer ----
function tick() {
  const remaining = Math.max(0, Math.round((deadline - Date.now()) / 1000));
  const minutes = String(Math.floor(remaining / 60)).padStart(2, "0");
  const seconds = String(remaining % 60).padStart(2, "0");
  el.timerText.textContent = `${minutes}:${seconds}`;
  const urgent = remaining <= 60;
  el.timer.classList.toggle("border-danger/50", urgent);
  el.timer.classList.toggle("text-danger", urgent);
  if (remaining === 60) toast("One minute remaining.", "warning");
  if (remaining === 0) submit(true);
}

// ---- Submission ----
async function submit(auto = false) {
  if (submitted) return;
  if (!auto) {
    const unanswered = questions.length - Object.keys(answers).length;
    const confirmed = await confirmDialog({
      title: "Submit your test?",
      message: unanswered ? `You have ${unanswered} unanswered question${unanswered > 1 ? "s" : ""}. Unanswered questions score zero.` : "You have answered every question.",
      confirmLabel: "Submit test",
    });
    if (!confirmed) return;
  }
  submitted = true;
  clearInterval(timerId);
  setLoading(el.submit, true);
  try {
    const data = await api(root.dataset.submitUrl, { method: "POST", body: { answers } });
    sessionStorage.removeItem(storageKey);
    window.location.assign(data.redirect);
  } catch (error) {
    submitted = false;
    setLoading(el.submit, false);
    toast(error.message, "error");
  }
}

// ---- Events ----
root.addEventListener("change", (event) => {
  const input = event.target;
  if (!input.matches('input[type="radio"]')) return;
  answers[input.name.slice(2)] = Number(input.value);
  persist();
  refresh();
});

el.prev.addEventListener("click", () => show(current - 1));
el.next.addEventListener("click", () => show(current + 1));
el.submit.addEventListener("click", () => submit(false));
el.clear.addEventListener("click", () => {
  const section = questions[current];
  section.querySelectorAll("input").forEach((input) => (input.checked = false));
  delete answers[section.dataset.question];
  persist();
  refresh();
});
palette.forEach((button) => button.addEventListener("click", () => show(Number(button.dataset.jump))));

document.addEventListener("keydown", (event) => {
  if (event.target.closest(".modal-backdrop") || event.altKey || event.ctrlKey || event.metaKey) return;
  if (event.key === "ArrowRight" && !event.target.matches("input")) show(current + 1);
  if (event.key === "ArrowLeft" && !event.target.matches("input")) show(current - 1);
});

window.addEventListener("beforeunload", (event) => {
  if (!submitted) event.preventDefault();
});

restore();
refresh();
timerId = setInterval(tick, 1000);
tick();
