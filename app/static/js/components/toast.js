// Toast notifications with spring-like enter/exit.
import { motionOK } from "../motion.js";

const ICONS = {
  success: '<path d="M20 6 9 17l-5-5"/>',
  error: '<path d="M18 6 6 18M6 6l12 12"/>',
  warning: '<path d="M12 9v4M12 17h.01M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
};
const COLORS = { success: "text-success", error: "text-danger", warning: "text-warning", info: "text-brand-300" };

function dismiss(el) {
  if (el.dataset.closing) return;
  el.dataset.closing = "1";
  if (motionOK()) {
    window.gsap.to(el, { opacity: 0, x: 24, duration: 0.22, ease: "power2.in", onComplete: () => el.remove() });
  } else {
    el.remove();
  }
}

export function toast(message, type = "info", duration = 4500) {
  const host = document.getElementById("toasts");
  if (!host || !message) return;
  const kind = ICONS[type] ? type : "info";

  const el = document.createElement("div");
  el.className = "toast";
  el.dataset.type = kind;
  el.innerHTML = `<svg class="mt-0.5 h-4 w-4 shrink-0 ${COLORS[kind]}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[kind]}</svg><p class="min-w-0 flex-1 text-fg"></p><button type="button" class="-mr-1 text-subtle transition hover:text-fg" aria-label="Dismiss"><svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg></button>`;
  el.querySelector("p").textContent = message; // textContent: never interpret messages as HTML
  el.querySelector("button").addEventListener("click", () => dismiss(el));
  host.appendChild(el);

  if (motionOK()) {
    window.gsap.fromTo(el, { opacity: 0, y: 16, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 0.45, ease: "back.out(1.6)" });
  }
  if (duration) setTimeout(() => dismiss(el), duration);
}

const PENDING_KEY = "prepiq:toast";

/** Queue a toast to appear after the next page load (used before reloads and redirects). */
export function toastAfterNavigation(message, type = "success") {
  try {
    sessionStorage.setItem(PENDING_KEY, JSON.stringify([type, message]));
  } catch {
    /* storage unavailable: the action still succeeded, only the toast is skipped */
  }
}

/** Show messages flashed by the server, plus any toast queued before navigation. */
export function showFlashedMessages() {
  let messages = [];
  try {
    messages = JSON.parse(document.getElementById("flash-data")?.textContent || "[]");
    const pending = sessionStorage.getItem(PENDING_KEY);
    if (pending) {
      sessionStorage.removeItem(PENDING_KEY);
      messages.push(JSON.parse(pending));
    }
  } catch {
    /* ignore malformed data */
  }
  messages.forEach(([category, message], i) => setTimeout(() => toast(message, category), 250 + i * 150));
}
