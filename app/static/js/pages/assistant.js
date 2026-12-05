// AI assistant chat: message rendering, sending, suggested prompts and clearing the conversation.
import { animateIn } from "../animations.js";
import { api } from "../api.js";
import { readJSON } from "../components/charts.js";
import { confirmDialog } from "../components/modal.js";
import { toast } from "../components/toast.js";
import { setLoading } from "../forms.js";

const form = document.getElementById("chat-form");
const input = document.getElementById("chat-input");
const sendButton = document.getElementById("chat-send");
const log = document.getElementById("chat-log");
const emptyState = document.getElementById("chat-empty");
const clearButton = document.getElementById("clear-chat");

const SPARKLES = '<svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/></svg>';

let busy = false;

function node(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

const scrollToEnd = () => (log.scrollTop = log.scrollHeight);

function avatar() {
  const el = node("span", "mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-500/15 text-brand-300");
  el.innerHTML = SPARKLES; // static markup, never user content
  return el;
}

/** Build one chat row. Message text always goes in through textContent. */
function renderMessage(message) {
  if (message.role === "user") {
    const row = node("div", "flex justify-end");
    row.dataset.message = "";
    row.append(node("p", "max-w-[85%] whitespace-pre-line break-words rounded-2xl rounded-br-md bg-brand-500 px-4 py-2.5 text-sm text-white", message.content));
    return row;
  }
  const row = node("div", "flex items-start gap-2.5");
  row.dataset.message = "";
  const body = node("div", "min-w-0 max-w-[85%]");
  body.append(node("p", "whitespace-pre-line break-words rounded-2xl rounded-bl-md border border-line bg-ink-900 px-4 py-2.5 text-sm text-fg", message.content));
  if (message.engine) body.append(node("p", "mt-1 px-1 text-2xs text-subtle", message.engine));
  row.append(avatar(), body);
  return row;
}

function typingIndicator() {
  const row = node("div", "flex items-start gap-2.5");
  const bubble = node("div", "typing flex items-center gap-1 rounded-2xl rounded-bl-md border border-line bg-ink-900 px-4 py-3.5");
  bubble.setAttribute("aria-label", "The assistant is typing");
  bubble.append(node("span"), node("span"), node("span"));
  row.append(avatar(), bubble);
  return row;
}

function append(el) {
  emptyState.classList.add("hidden");
  clearButton.classList.remove("hidden");
  log.append(el);
  animateIn(el);
  scrollToEnd();
}

function resizeInput() {
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight + 2}px`;
  sendButton.disabled = busy || !input.value.trim();
}

async function send(text) {
  const message = text.trim();
  if (busy || !message) return;
  busy = true;
  input.value = "";
  resizeInput();

  const userRow = renderMessage({ role: "user", content: message });
  append(userRow);
  const typing = typingIndicator();
  append(typing);

  try {
    const data = await api(form.dataset.url, { method: "POST", body: { message } });
    typing.remove();
    append(renderMessage(data.reply));
  } catch (error) {
    typing.remove();
    userRow.remove(); // the message was not saved: give it back to the student to retry
    input.value = message;
    if (!log.querySelector("[data-message]")) {
      emptyState.classList.remove("hidden");
      clearButton.classList.add("hidden");
    }
    toast(error.message, "error");
  } finally {
    busy = false;
    resizeInput();
    input.focus();
  }
}

// ---- Events ----
form.addEventListener("submit", (event) => {
  event.preventDefault();
  send(input.value);
});
input.addEventListener("input", resizeInput);
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    send(input.value);
  }
});
document.getElementById("prompts").addEventListener("click", (event) => {
  const chip = event.target.closest("[data-prompt]");
  if (chip) send(chip.dataset.prompt);
});

clearButton.addEventListener("click", async () => {
  const confirmed = await confirmDialog({
    title: "Clear this conversation?",
    message: "Every message will be permanently deleted. Your scores are not affected.",
    confirmLabel: "Clear chat",
  });
  if (!confirmed) return;
  setLoading(clearButton, true);
  try {
    const data = await api(clearButton.dataset.url, { method: "DELETE" });
    log.querySelectorAll("[data-message]").forEach((row) => row.remove());
    emptyState.classList.remove("hidden");
    clearButton.classList.add("hidden");
    toast(data.message, "success");
  } catch (error) {
    toast(error.message, "error");
  } finally {
    setLoading(clearButton, false);
  }
});

readJSON("chat-data", []).forEach((message) => log.append(renderMessage(message)));
scrollToEnd();
resizeInput();
