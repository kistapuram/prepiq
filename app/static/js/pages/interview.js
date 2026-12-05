// Mock interview session: one question at a time, answer evaluation and feedback rendering.
import { animateIn } from "../animations.js";
import { api } from "../api.js";
import { readJSON } from "../components/charts.js";
import { toast, toastAfterNavigation } from "../components/toast.js";
import { applyFieldErrors, setFieldError, setLoading, validateForm } from "../forms.js";

const state = readJSON("interview-state", {});
const root = document.getElementById("interview");
const form = document.getElementById("answer-form");
const textarea = document.getElementById("answer");
const submitButton = document.getElementById("submit-answer");
const nextButton = document.getElementById("next-question");
const evaluation = document.getElementById("evaluation");

const DIMENSIONS = [
  ["clarity", "Clarity"],
  ["relevance", "Relevance"],
  ["specificity", "Specificity"],
];

let question = state.question;
let upcoming = null; // next question payload, or a redirect URL once the interview is complete
let busy = false;

const draftKey = () => `prepiq:interview:${root.dataset.session}:${question.position}`;
const tone = (score) => (score >= 75 ? "success" : score >= 50 ? "warning" : "danger");

function node(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

// ---- Drafts (survive an accidental refresh) ----
function readDraft() {
  try {
    return sessionStorage.getItem(draftKey()) || "";
  } catch {
    return "";
  }
}

function saveDraft() {
  try {
    sessionStorage.setItem(draftKey(), textarea.value);
  } catch {
    /* storage unavailable: the draft stays in the textarea */
  }
}

function clearDraft() {
  try {
    sessionStorage.removeItem(draftKey());
  } catch {
    /* nothing to clear */
  }
}

// ---- Rendering ----
function updateWordCount() {
  document.getElementById("word-count").textContent = (textarea.value.trim().match(/\S+/g) || []).length;
}

function renderQuestion(answered) {
  document.getElementById("question-position").textContent = `Question ${question.position} of ${question.total}`;
  document.getElementById("question-category").textContent = question.category;
  const topic = document.getElementById("question-topic");
  topic.textContent = question.topic;
  topic.classList.toggle("hidden", !question.topic);
  document.getElementById("question-text").textContent = question.text;
  document.getElementById("progress").style.transform = `scaleX(${answered / question.total})`;
}

function setAnswering(answering) {
  textarea.readOnly = !answering;
  submitButton.classList.toggle("hidden", !answering);
  evaluation.hidden = answering;
}

function renderEvaluation(result) {
  document.getElementById("evaluation-engine").textContent = result.engine;
  document.getElementById("evaluation-score").replaceChildren(
    node("span", `badge-${tone(result.score)} tabular-nums`, `${Math.round(result.score)} / 100`)
  );

  const dimensions = document.getElementById("evaluation-dimensions");
  dimensions.replaceChildren(
    ...DIMENSIONS.map(([key, label]) => {
      const value = Number(result[key]) || 0;
      const wrap = node("div");
      const head = node("div", "mb-1.5 flex items-baseline justify-between");
      head.append(node("dt", "text-xs text-muted", label), node("dd", "text-sm font-semibold tabular-nums", `${value.toFixed(1)} / 10`));
      const meter = node("div", `meter tone-${tone(value * 10)}`);
      meter.setAttribute("role", "progressbar");
      meter.setAttribute("aria-label", label);
      meter.setAttribute("aria-valuemin", "0");
      meter.setAttribute("aria-valuemax", "10");
      meter.setAttribute("aria-valuenow", String(value));
      const bar = node("span");
      bar.style.width = `${value * 10}%`;
      meter.append(bar);
      wrap.append(head, meter);
      return wrap;
    })
  );

  document.getElementById("evaluation-feedback").textContent = result.feedback;
  const tips = document.getElementById("evaluation-tips");
  tips.replaceChildren(...result.tips.map((tip) => node("li", "rounded-xl border border-line bg-ink-900 px-3.5 py-2.5 text-sm text-muted", tip)));
  document.getElementById("evaluation-tips-wrap").classList.toggle("hidden", !result.tips.length);
}

// ---- Submission ----
async function submitAnswer() {
  if (busy || textarea.readOnly) return;
  if (!validateForm(form)) return;
  busy = true;
  setLoading(submitButton, true);
  try {
    const data = await api(state.answerUrl, { method: "POST", body: { answer: textarea.value } });
    clearDraft();
    upcoming = data.done ? data.redirect : data.next;
    renderEvaluation(data.evaluation);
    renderQuestion(question.position);
    document.getElementById("next-label").textContent = data.done ? "View results" : "Next question";
    setAnswering(false);
    animateIn(evaluation);
    nextButton.focus({ preventScroll: true });
    evaluation.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (error) {
    if (error.status === 409 && error.data.redirect) {
      window.location.assign(error.data.redirect); // already completed in another tab
      return;
    }
    if (!applyFieldErrors(form, error.fields)) toast(error.message, "error");
  } finally {
    busy = false;
    setLoading(submitButton, false);
  }
}

function advance() {
  if (typeof upcoming === "string") {
    toastAfterNavigation("Interview complete. Your readiness score has been updated.");
    setLoading(nextButton, true);
    window.location.assign(upcoming);
    return;
  }
  if (!upcoming) return;
  question = upcoming;
  upcoming = null;
  textarea.value = readDraft();
  setFieldError(textarea, "");
  textarea.dispatchEvent(new Event("input", { bubbles: true })); // refresh the counters
  renderQuestion(question.position - 1);
  setAnswering(true);
  animateIn(document.getElementById("question-card"));
  window.scrollTo({ top: 0, behavior: "smooth" });
  textarea.focus({ preventScroll: true });
}

// ---- Events ----
form.addEventListener("submit", (event) => {
  event.preventDefault();
  submitAnswer();
});

let saveTimer;
textarea.addEventListener("input", () => {
  updateWordCount();
  clearTimeout(saveTimer);
  saveTimer = setTimeout(saveDraft, 400);
});
textarea.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    submitAnswer();
  }
});
nextButton.addEventListener("click", advance);

textarea.value = readDraft();
textarea.dispatchEvent(new Event("input", { bubbles: true }));
renderQuestion(question.position - 1);
