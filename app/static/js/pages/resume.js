// Resume upload: drag & drop, client-side file checks, upload with progress states.
import { api } from "../api.js";
import { toast, toastAfterNavigation } from "../components/toast.js";
import { setLoading } from "../forms.js";

const form = document.getElementById("upload-form");
const input = document.getElementById("resume-file");
const dropzone = document.getElementById("dropzone");
const button = document.getElementById("upload-button");
const errorSlot = document.getElementById("upload-error");
const title = document.getElementById("dropzone-title");
const hint = document.getElementById("dropzone-hint");
const progress = document.getElementById("upload-progress");
const statusText = document.getElementById("upload-status");

const maxBytes = Number(form.dataset.maxMb) * 1024 * 1024;
const defaults = { title: title.textContent, hint: hint.textContent };

function showError(message) {
  errorSlot.textContent = message;
  errorSlot.classList.toggle("hidden", !message);
  dropzone.classList.toggle("border-danger/60", Boolean(message));
}

/** Returns an error message for an unacceptable file, or "" when it is fine. */
function problemWith(file) {
  if (!file) return "Choose a PDF resume to upload.";
  if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) return "Only PDF files are supported.";
  if (file.size === 0) return "That file is empty.";
  if (file.size > maxBytes) return `That file is ${(file.size / 1048576).toFixed(1)} MB. The limit is ${form.dataset.maxMb} MB.`;
  return "";
}

function select(file) {
  const problem = problemWith(file);
  showError(problem);
  button.disabled = Boolean(problem);
  if (problem) {
    input.value = "";
    title.textContent = defaults.title;
    hint.textContent = defaults.hint;
    return;
  }
  title.textContent = file.name;
  hint.textContent = `${(file.size / 1024).toFixed(0)} KB · ready to analyse`;
}

input.addEventListener("change", () => select(input.files[0]));

["dragenter", "dragover"].forEach((type) =>
  dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    dropzone.classList.add("border-brand-400", "bg-brand-500/10");
  })
);
["dragleave", "drop"].forEach((type) =>
  dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    dropzone.classList.remove("border-brand-400", "bg-brand-500/10");
  })
);
dropzone.addEventListener("drop", (event) => {
  const file = event.dataTransfer?.files?.[0];
  if (!file) return;
  if (!problemWith(file)) {
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
  }
  select(file);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = input.files[0];
  const problem = problemWith(file);
  if (problem) {
    showError(problem);
    return;
  }

  const data = new FormData();
  data.append("resume", file);
  setLoading(button, true);
  progress.classList.remove("hidden");
  statusText.textContent = "Uploading and reading your resume…";
  const slowNotice = setTimeout(() => (statusText.textContent = "Scoring against the rubric…"), 2500);

  try {
    const result = await api(form.dataset.url, { method: "POST", form: data });
    toastAfterNavigation(`Resume analysed. Score: ${result.score}/100`);
    window.location.assign(result.redirect);
  } catch (error) {
    showError(error.message);
    toast(error.message, "error");
    setLoading(button, false);
    progress.classList.add("hidden");
  } finally {
    clearTimeout(slowNotice);
  }
});
