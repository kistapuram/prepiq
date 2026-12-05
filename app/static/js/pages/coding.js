// Coding workspace: CodeMirror editor, per-language drafts, run/submit and result rendering.
import { animateIn } from "../animations.js";
import { api } from "../api.js";
import { readJSON } from "../components/charts.js";
import { confirmDialog } from "../components/modal.js";
import { toast } from "../components/toast.js";
import { setLoading } from "../forms.js";

const config = readJSON("editor-config", {});
const languageSelect = document.getElementById("language");
const textarea = document.getElementById("editor");
const results = document.getElementById("results");
const verdict = document.getElementById("verdict");
const runButton = document.getElementById("run-code");
const submitButton = document.getElementById("submit-code");

const draftKey = (language) => `prepiq:code:${window.location.pathname}:${language}`;

// ---- Editor (falls back to the plain textarea if CodeMirror failed to load) ----
const editor = window.CodeMirror
  ? window.CodeMirror.fromTextArea(textarea, {
      lineNumbers: true,
      indentUnit: 4,
      tabSize: 4,
      indentWithTabs: false,
      lineWrapping: false,
      extraKeys: {
        Tab: (cm) => cm.replaceSelection(" ".repeat(cm.getOption("indentUnit"))),
        "Ctrl-Enter": () => execute("run"),
        "Cmd-Enter": () => execute("run"),
      },
    })
  : null;

const getCode = () => (editor ? editor.getValue() : textarea.value);
const setCode = (code) => (editor ? editor.setValue(code) : (textarea.value = code));

function readDraft(language) {
  try {
    return localStorage.getItem(draftKey(language));
  } catch {
    return null;
  }
}

function saveDraft() {
  try {
    localStorage.setItem(draftKey(languageSelect.value), getCode());
  } catch {
    /* storage unavailable */
  }
}

function loadLanguage(language) {
  const fromServer = language === config.lastLanguage ? config.lastCode : "";
  setCode(readDraft(language) ?? (fromServer || config.starter[language] || ""));
  editor?.setOption("mode", config.modes[language]);
}

// ---- Result rendering (textContent only: program output is never treated as HTML) ----
function node(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

function block(label, content) {
  const wrap = node("div");
  wrap.append(node("p", "caption mb-1", label), node("pre", "code-block max-h-40", content === "" ? "(empty)" : content));
  return wrap;
}

function renderCase(test) {
  const passed = test.status === "passed";
  const card = node("div", "panel p-3.5");
  const head = node("div", "flex items-center justify-between gap-3");
  const title = node("div", "flex items-center gap-2 text-sm font-medium");
  title.append(
    node("span", `flex h-5 w-5 items-center justify-center rounded-full text-2xs font-bold ${passed ? "bg-success/15 text-success" : "bg-danger/15 text-danger"}`, passed ? "✓" : "✕"),
    node("span", "", `Test ${test.number}${test.hidden ? " (hidden)" : ""}`)
  );
  head.append(title, node("span", "text-xs tabular-nums text-subtle", `${passed ? "Passed" : config.statusLabels[test.status] || test.status} · ${test.ms} ms`));
  card.append(head);

  if (!test.hidden && !passed) {
    const grid = node("div", "mt-3 grid gap-3 sm:grid-cols-3");
    grid.append(block("Input", test.input), block("Expected", test.expected), block("Your output", test.output));
    card.append(grid);
    if (test.stderr) {
      const errorWrap = node("div", "mt-3");
      errorWrap.append(node("p", "caption mb-1", "Error output"), node("pre", "code-block max-h-48 !text-danger", test.stderr));
      card.append(errorWrap);
    }
  }
  return card;
}

function renderOutcome(outcome, kind) {
  const accepted = outcome.status === "accepted";
  verdict.replaceChildren(
    node("span", accepted ? "badge-success" : "badge-danger",
      `${kind === "run" && accepted ? "Samples passed" : config.statusLabels[outcome.status]} · ${outcome.passed}/${outcome.total}`)
  );
  const list = node("div", "space-y-2.5");
  outcome.results.forEach((test) => list.append(renderCase(test)));
  if (outcome.results.length < outcome.total) {
    list.append(node("p", "caption px-1", `Stopped after a time limit: ${outcome.total - outcome.results.length} test(s) not run.`));
  }
  results.replaceChildren(list);
  animateIn(list);
}

function renderLoading(kind) {
  verdict.replaceChildren(node("span", "badge", kind === "run" ? "Running…" : "Judging…"));
  const skeleton = node("div", "space-y-2.5");
  for (let i = 0; i < 3; i++) skeleton.append(node("div", "skeleton h-12"));
  results.replaceChildren(skeleton);
}

function prependSubmission(submission) {
  const row = document.createElement("tr");
  const accepted = submission.status === "accepted";
  const cells = [
    node("td"),
    node("td", "tabular-nums text-muted", `${submission.passed} / ${submission.total}`),
    node("td", "capitalize text-muted", submission.language),
    node("td", "tabular-nums text-muted", `${submission.runtime_ms} ms`),
    node("td", "text-muted", "just now"),
  ];
  cells[0].append(node("span", accepted ? "badge-success" : "badge-danger", config.statusLabels[submission.status]));
  row.append(...cells);
  document.getElementById("submissions-body").prepend(row);
  document.getElementById("submissions-table").classList.remove("hidden");
  document.getElementById("submissions-empty").classList.add("hidden");
  const counter = document.getElementById("submission-count");
  counter.textContent = Number(counter.textContent) + 1;
}

// ---- Run / submit ----
let busy = false;

async function execute(kind) {
  if (busy) return;
  const code = getCode();
  if (!code.trim()) {
    toast("Write some code before running.", "warning");
    return;
  }
  busy = true;
  const button = kind === "run" ? runButton : submitButton;
  setLoading(button, true);
  (kind === "run" ? submitButton : runButton).disabled = true;
  renderLoading(kind);
  saveDraft();

  try {
    const data = await api(kind === "run" ? config.runUrl : config.submitUrl, {
      method: "POST",
      body: { language: languageSelect.value, code },
    });
    renderOutcome(data.result, kind);
    if (kind === "submit") {
      prependSubmission(data.submission);
      if (data.result.status === "accepted") {
        document.getElementById("solved-badge").classList.remove("hidden");
        toast(data.first_solve ? "Accepted! Your readiness score has been updated." : "Accepted.", "success");
      } else {
        toast(`${config.statusLabels[data.result.status]}: ${data.result.passed}/${data.result.total} tests passed.`, "error");
      }
    }
  } catch (error) {
    verdict.replaceChildren();
    results.replaceChildren(node("div", "alert-error", error.message));
    toast(error.message, "error");
  } finally {
    busy = false;
    setLoading(button, false);
    runButton.disabled = false;
    submitButton.disabled = false;
  }
}

// ---- Events ----
languageSelect.value = config.lastLanguage || languageSelect.value;
let activeLanguage = languageSelect.value;
loadLanguage(activeLanguage);

languageSelect.addEventListener("change", () => {
  try {
    localStorage.setItem(draftKey(activeLanguage), getCode()); // keep the draft of the language being left
  } catch {
    /* storage unavailable */
  }
  activeLanguage = languageSelect.value;
  loadLanguage(activeLanguage);
});

let saveTimer;
const scheduleSave = () => {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(saveDraft, 600);
};
if (editor) editor.on("change", scheduleSave);
else textarea.addEventListener("input", scheduleSave);

runButton.addEventListener("click", () => execute("run"));
submitButton.addEventListener("click", () => execute("submit"));

document.getElementById("reset-code").addEventListener("click", async () => {
  const confirmed = await confirmDialog({
    title: "Reset your code?",
    message: "This replaces the editor contents with the starter code for this language.",
    confirmLabel: "Reset code",
  });
  if (!confirmed) return;
  setCode(config.starter[languageSelect.value] || "");
  saveDraft();
});
