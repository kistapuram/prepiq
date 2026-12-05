// Modals: spring-in panel, backdrop fade, Escape/backdrop to close, focus restore.
import { startScroll, stopScroll } from "../animations.js";
import { EASE, motionOK } from "../motion.js";

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
const active = new Map(); // backdrop element -> {restoreFocus, onKey}

export function openModal(backdrop) {
  if (!backdrop || active.has(backdrop)) return;
  const panel = backdrop.querySelector("[data-modal-panel]") || backdrop.firstElementChild;
  const restoreFocus = document.activeElement;

  const onKey = (event) => {
    if (event.key === "Escape") return closeModal(backdrop);
    if (event.key !== "Tab") return;
    const items = [...panel.querySelectorAll(FOCUSABLE)].filter((el) => el.offsetParent !== null);
    if (!items.length) return;
    const first = items[0];
    const last = items[items.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };

  active.set(backdrop, { restoreFocus, onKey });
  backdrop.classList.add("is-open");
  stopScroll();
  document.addEventListener("keydown", onKey);
  if (motionOK()) {
    window.gsap.fromTo(backdrop, { opacity: 0 }, { opacity: 1, duration: 0.2 });
    window.gsap.fromTo(panel, { opacity: 0, y: 28, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 0.45, ease: EASE.spring });
  }
  (panel.querySelector("[autofocus]") || panel.querySelector(FOCUSABLE))?.focus();
}

export function closeModal(backdrop) {
  const state = active.get(backdrop);
  if (!state) return;
  active.delete(backdrop);
  document.removeEventListener("keydown", state.onKey);
  const panel = backdrop.querySelector("[data-modal-panel]") || backdrop.firstElementChild;
  const finish = () => {
    backdrop.classList.remove("is-open");
    if (!active.size) startScroll();
    state.restoreFocus?.focus?.();
    backdrop.dispatchEvent(new CustomEvent("modal:closed"));
  };
  if (motionOK()) {
    window.gsap.to(panel, { opacity: 0, y: 16, scale: 0.97, duration: 0.18, ease: EASE.in });
    window.gsap.to(backdrop, { opacity: 0, duration: 0.2, onComplete: finish });
  } else {
    finish();
  }
}

/** Wire [data-modal-open="#id"] triggers, [data-modal-close] buttons and backdrop clicks. */
export function initModals() {
  document.addEventListener("click", (event) => {
    const opener = event.target.closest("[data-modal-open]");
    if (opener) return openModal(document.querySelector(opener.dataset.modalOpen));
    const closer = event.target.closest("[data-modal-close]");
    if (closer) return closeModal(closer.closest(".modal-backdrop"));
    if (event.target.classList?.contains("modal-backdrop")) closeModal(event.target);
  });
}

/** Promise-based confirmation dialog. Resolves true when the user confirms. */
export function confirmDialog({ title = "Are you sure?", message = "", confirmLabel = "Delete" } = {}) {
  const backdrop = document.getElementById("confirm-modal");
  if (!backdrop) return Promise.resolve(window.confirm(message || title));
  backdrop.querySelector("#confirm-title").textContent = title;
  backdrop.querySelector("#confirm-message").textContent = message;
  const accept = backdrop.querySelector("[data-confirm-accept]");
  const cancel = backdrop.querySelector("[data-confirm-cancel]");
  accept.textContent = confirmLabel;

  return new Promise((resolve) => {
    let result = false;
    const onAccept = () => {
      result = true;
      closeModal(backdrop);
    };
    const onCancel = () => closeModal(backdrop);
    const onClosed = () => {
      accept.removeEventListener("click", onAccept);
      cancel.removeEventListener("click", onCancel);
      resolve(result);
    };
    accept.addEventListener("click", onAccept);
    cancel.addEventListener("click", onCancel);
    backdrop.addEventListener("modal:closed", onClosed, { once: true });
    openModal(backdrop);
  });
}
