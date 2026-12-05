// Client-side validation and submit states. The server validates everything again.
import { motionOK } from "./motion.js";

const EMAIL = /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/;

const fieldOf = (input) => input.closest(".field");

export function setFieldError(input, message) {
  const field = fieldOf(input);
  if (!field) return;
  const slot = field.querySelector(".field-error");
  field.classList.toggle("has-error", Boolean(message));
  field.classList.toggle("is-valid", !message && Boolean(input.value));
  input.setAttribute("aria-invalid", String(Boolean(message)));
  if (slot) slot.textContent = message || "";
}

/** Show server-side {field: message} errors on a form; returns true if any matched a field. */
export function applyFieldErrors(form, fields = {}) {
  let matched = false;
  Object.entries(fields).forEach(([name, message]) => {
    const input = form.elements[name];
    if (input && fieldOf(input)) {
      setFieldError(input, message);
      matched = true;
    }
  });
  form.querySelector(".has-error .input, .has-error .textarea, .has-error .select")?.focus();
  return matched;
}

export function clearFieldErrors(form) {
  form.querySelectorAll(".field.has-error").forEach((field) => {
    field.classList.remove("has-error");
    const slot = field.querySelector(".field-error");
    if (slot) slot.textContent = "";
  });
}

function messageFor(input) {
  const value = input.value.trim();
  const label = input.dataset.label || fieldOf(input)?.querySelector(".label")?.textContent.replace("*", "").trim() || "This field";
  if (input.required && !value) return `${label} is required.`;
  if (!value) return "";
  if (input.type === "email" && !EMAIL.test(value)) return "Enter a valid email address.";
  if (input.minLength > 0 && value.length < input.minLength) return `${label} must be at least ${input.minLength} characters.`;
  if (input.dataset.rule === "password" && !(/[A-Za-z]/.test(value) && /\d/.test(value))) return "Password must contain a letter and a number.";
  if (input.dataset.match) {
    const other = input.form.elements[input.dataset.match];
    if (other && other.value !== input.value) return "Passwords do not match.";
  }
  if (input.type === "number") {
    const number = Number(value);
    if (Number.isNaN(number)) return `${label} must be a number.`;
    if (input.min !== "" && number < Number(input.min)) return `${label} must be at least ${input.min}.`;
    if (input.max !== "" && number > Number(input.max)) return `${label} must be at most ${input.max}.`;
  }
  if (input.type === "url" && !/^https?:\/\/[^\s.]+\.[^\s]+$/i.test(value)) return `${label} must start with http:// or https://.`;
  return "";
}

/** Validate every field in a form; focuses the first invalid one. */
export function validateForm(form) {
  let firstInvalid = null;
  form.querySelectorAll(".field input, .field textarea, .field select").forEach((input) => {
    const message = messageFor(input);
    setFieldError(input, message);
    if (message && !firstInvalid) firstInvalid = input;
  });
  if (firstInvalid) {
    firstInvalid.focus();
    if (motionOK()) {
      window.gsap.fromTo(fieldOf(firstInvalid), { x: -6 }, { x: 0, duration: 0.5, ease: "elastic.out(1, 0.35)", clearProps: "transform" });
    }
  }
  return !firstInvalid;
}

export function setLoading(button, loading) {
  if (!button) return;
  button.classList.toggle("is-loading", loading);
  button.disabled = loading;
  button.setAttribute("aria-busy", String(loading));
}

export function initForms() {
  // Validate on blur, clear the error as soon as the user corrects the field.
  document.addEventListener("focusout", (event) => {
    const input = event.target;
    if (input.matches?.("form[data-validate] .field input, form[data-validate] .field textarea") && input.value) {
      setFieldError(input, messageFor(input));
    }
  });
  document.addEventListener("input", (event) => {
    const field = event.target.closest?.(".field.has-error");
    if (field && !messageFor(event.target)) setFieldError(event.target, "");
  });

  // Classic (non-fetch) forms: block invalid submits, show a loading state on valid ones.
  document.querySelectorAll("form[data-validate]:not([data-ajax])").forEach((form) => {
    form.noValidate = true;
    form.addEventListener("submit", (event) => {
      if (!validateForm(form)) {
        event.preventDefault();
        return;
      }
      setLoading(form.querySelector('[type="submit"]'), true);
    });
  });
  window.addEventListener("pageshow", () => document.querySelectorAll(".btn.is-loading").forEach((b) => setLoading(b, false)));

  // Password visibility toggles.
  document.querySelectorAll("[data-toggle-password]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = document.getElementById(button.dataset.togglePassword);
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.setAttribute("aria-pressed", String(show));
      button.setAttribute("aria-label", show ? "Hide password" : "Show password");
    });
  });

  // Live character counters: <textarea data-counter="#id">.
  document.querySelectorAll("[data-counter]").forEach((input) => {
    const out = document.querySelector(input.dataset.counter);
    if (!out) return;
    const update = () => (out.textContent = `${input.value.length.toLocaleString()} / ${Number(input.maxLength).toLocaleString()}`);
    input.addEventListener("input", update);
    update();
  });
}
