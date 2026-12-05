// Micro-interactions: pointer spotlight, magnetic buttons and 3D tilt. Pointer-only, never on touch.
import { motionOK } from "./motion.js";

const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)");

/** Cards with .spotlight track the pointer through CSS variables (no layout work). */
function spotlight() {
  document.addEventListener(
    "pointermove",
    (event) => {
      const card = event.target.closest?.(".spotlight");
      if (!card) return;
      const rect = card.getBoundingClientRect();
      card.style.setProperty("--mx", `${event.clientX - rect.left}px`);
      card.style.setProperty("--my", `${event.clientY - rect.top}px`);
    },
    { passive: true }
  );
}

/** [data-magnetic] elements lean towards the cursor and spring back. */
function magnetic() {
  document.querySelectorAll("[data-magnetic]").forEach((el) => {
    const xTo = window.gsap.quickTo(el, "x", { duration: 0.5, ease: "elastic.out(1, 0.5)" });
    const yTo = window.gsap.quickTo(el, "y", { duration: 0.5, ease: "elastic.out(1, 0.5)" });
    el.addEventListener("pointermove", (event) => {
      const rect = el.getBoundingClientRect();
      xTo((event.clientX - rect.left - rect.width / 2) * 0.22);
      yTo((event.clientY - rect.top - rect.height / 2) * 0.3);
    });
    el.addEventListener("pointerleave", () => {
      xTo(0);
      yTo(0);
    });
  });
}

/** [data-tilt] panels rotate slightly in 3D with the pointer. */
function tilt() {
  document.querySelectorAll("[data-tilt]").forEach((el) => {
    const max = Number(el.dataset.tilt) || 6;
    window.gsap.set(el, { transformPerspective: 900, transformStyle: "preserve-3d" });
    const rx = window.gsap.quickTo(el, "rotationX", { duration: 0.6, ease: "power3.out" });
    const ry = window.gsap.quickTo(el, "rotationY", { duration: 0.6, ease: "power3.out" });
    el.addEventListener("pointermove", (event) => {
      const rect = el.getBoundingClientRect();
      ry(((event.clientX - rect.left) / rect.width - 0.5) * 2 * max);
      rx(-((event.clientY - rect.top) / rect.height - 0.5) * 2 * max);
    });
    el.addEventListener("pointerleave", () => {
      rx(0);
      ry(0);
    });
  });
}

export function initMicroInteractions() {
  if (!finePointer.matches) return;
  spotlight();
  if (!motionOK()) return;
  magnetic();
  tilt();
}
