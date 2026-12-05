// GSAP animation system: smooth scroll, page entrance, scroll reveals, counters, meters, page transitions.
import { DURATION, EASE, motionOK } from "./motion.js";

let lenis = null;

/** Lenis smooth scrolling, driven by GSAP's ticker so ScrollTrigger stays in sync. */
function initSmoothScroll() {
  if (!window.Lenis || !window.ScrollTrigger) return;
  lenis = new window.Lenis({ lerp: 0.12, wheelMultiplier: 1, smoothWheel: true, syncTouch: false });
  lenis.on("scroll", window.ScrollTrigger.update);
  window.gsap.ticker.add((time) => lenis.raf(time * 1000));
  window.gsap.ticker.lagSmoothing(0);

  // In-page anchors scroll smoothly and keep focus management intact.
  document.addEventListener("click", (event) => {
    const link = event.target.closest('a[href*="#"]');
    if (!link) return;
    const url = new URL(link.href, window.location.href);
    if (url.pathname !== window.location.pathname || !url.hash) return;
    const target = document.querySelector(url.hash);
    if (!target) return;
    event.preventDefault();
    lenis.scrollTo(target, { offset: -88, duration: 1 });
    history.replaceState(null, "", url.hash);
  });
}

export const stopScroll = () => lenis?.stop();
export const startScroll = () => lenis?.start();

/** Above-the-fold entrance: [data-enter] elements rise in sequence. */
function pageEntrance() {
  const items = window.gsap.utils.toArray("[data-enter]");
  if (!items.length) return;
  window.gsap.fromTo(
    items,
    { opacity: 0, y: 18 },
    { opacity: 1, y: 0, duration: DURATION.base, ease: EASE.out, stagger: 0.06, clearProps: "transform" }
  );
}

/** Scroll reveals: [data-reveal] elements animate once as they enter the viewport, batched for stagger. */
function scrollReveals() {
  const { gsap, ScrollTrigger } = window;
  const items = gsap.utils.toArray("[data-reveal]");
  if (!items.length) return;
  gsap.set(items, { opacity: 0, y: 28 });
  ScrollTrigger.batch(items, {
    start: "top 90%",
    once: true,
    onEnter: (batch) =>
      gsap.to(batch, { opacity: 1, y: 0, duration: DURATION.slow, ease: EASE.soft, stagger: 0.08, clearProps: "transform" }),
  });
}

/** Count-up numbers: <span data-count="87">. */
function counters() {
  const { gsap, ScrollTrigger } = window;
  gsap.utils.toArray("[data-count]").forEach((el) => {
    const end = Number(el.dataset.count);
    if (!Number.isFinite(end)) return;
    const state = { value: 0 };
    el.textContent = "0";
    gsap.to(state, {
      value: end,
      duration: 1.2,
      ease: EASE.out,
      scrollTrigger: { trigger: el, start: "top 95%", once: true },
      onUpdate: () => (el.textContent = Math.round(state.value).toString()),
    });
  });
  ScrollTrigger.refresh();
}

/** Score rings draw their arc; meters grow with scaleX (GPU friendly, no width animation). */
function meters() {
  const { gsap } = window;
  gsap.utils.toArray("[data-ring]").forEach((circle) => {
    const length = Number(circle.getAttribute("stroke-dasharray"));
    const target = Number(circle.getAttribute("stroke-dashoffset"));
    gsap.fromTo(
      circle,
      { strokeDashoffset: length },
      { strokeDashoffset: target, duration: 1.3, ease: EASE.soft, scrollTrigger: { trigger: circle, start: "top 95%", once: true } }
    );
  });
  gsap.utils.toArray("[data-bar]").forEach((bar) => {
    gsap.fromTo(
      bar,
      { scaleX: 0 },
      { scaleX: 1, duration: 1, ease: EASE.soft, scrollTrigger: { trigger: bar, start: "top 96%", once: true } }
    );
  });
}

/** Short fade between pages. Navigation is never delayed by more than ~140ms. */
function pageTransitions() {
  const veil = document.getElementById("page-veil");
  if (!veil) return;

  document.addEventListener("click", (event) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest("a[href]");
    if (!link || link.target === "_blank" || link.hasAttribute("download") || link.closest("[data-no-transition]")) return;
    const url = new URL(link.href, window.location.href);
    const samePage = url.pathname === window.location.pathname && url.search === window.location.search;
    if (url.origin !== window.location.origin || samePage || /\/(file|report)$/.test(url.pathname)) return;

    event.preventDefault();
    window.gsap.to(veil, { opacity: 1, duration: 0.14, ease: "power1.in", onComplete: () => window.location.assign(url.href) });
  });

  // Restoring from the back/forward cache must not leave the veil up.
  window.addEventListener("pageshow", () => window.gsap.set(veil, { opacity: 0 }));
}

/** Animate a freshly inserted element (lists, chat bubbles, result panels). */
export function animateIn(el, vars = {}) {
  if (!motionOK() || !el) return;
  window.gsap.fromTo(el, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.4, ease: EASE.out, clearProps: "transform", ...vars });
}

/** Collapse and remove an element (deleted rows). */
export function animateOut(el) {
  return new Promise((resolve) => {
    const done = () => {
      el.remove();
      resolve();
    };
    if (!motionOK()) return done();
    window.gsap.to(el, { opacity: 0, x: -16, duration: DURATION.fast, ease: EASE.in, onComplete: done });
  });
}

export function initAnimations() {
  if (!motionOK()) {
    document.documentElement.classList.remove("motion");
    return;
  }
  window.gsap.registerPlugin(window.ScrollTrigger);
  window.gsap.defaults({ overwrite: "auto" });
  initSmoothScroll();
  pageEntrance();
  scrollReveals();
  counters();
  meters();
  pageTransitions();
}
