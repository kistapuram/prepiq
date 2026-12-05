// Navigation: public navbar scroll state + mobile menu, and the app shell's mobile drawer.
import { startScroll, stopScroll } from "./animations.js";
import { EASE, motionOK } from "./motion.js";

/** The public navbar condenses into a blurred bar once the page scrolls. */
function navbarOnScroll() {
  const nav = document.getElementById("site-nav");
  if (!nav) return;
  const scrolledClasses = ["bg-ink-950/80", "backdrop-blur-xl", "border-b", "border-line"];
  const inner = nav.querySelector("[data-nav-inner]");
  let scrolled = null;
  const update = () => {
    const next = window.scrollY > 24;
    if (next === scrolled) return;
    scrolled = next;
    nav.classList.toggle("is-scrolled", next);
    scrolledClasses.forEach((cls) => nav.classList.toggle(cls, next));
    inner?.classList.toggle("py-4", !next);
    inner?.classList.toggle("py-2.5", next);
  };
  update();
  window.addEventListener("scroll", update, { passive: true });
}

function publicMobileMenu() {
  const toggle = document.querySelector("[data-menu-toggle]");
  const menu = document.getElementById("mobile-menu");
  if (!toggle || !menu) return;

  const setOpen = (open) => {
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    if (open) {
      menu.classList.remove("hidden");
      if (motionOK()) {
        window.gsap.fromTo(menu, { opacity: 0, y: -8 }, { opacity: 1, y: 0, duration: 0.25, ease: EASE.out });
        window.gsap.fromTo(menu.querySelectorAll("[data-menu-item]"), { opacity: 0, x: -12 },
          { opacity: 1, x: 0, duration: 0.35, ease: EASE.out, stagger: 0.05, delay: 0.05 });
      }
    } else if (motionOK()) {
      window.gsap.to(menu, { opacity: 0, y: -8, duration: 0.18, ease: EASE.in, onComplete: () => menu.classList.add("hidden") });
    } else {
      menu.classList.add("hidden");
    }
  };

  toggle.addEventListener("click", () => setOpen(toggle.getAttribute("aria-expanded") !== "true"));
  menu.addEventListener("click", (event) => event.target.closest("a") && setOpen(false));
  document.addEventListener("keydown", (event) => event.key === "Escape" && toggle.getAttribute("aria-expanded") === "true" && setOpen(false));
}

/** App shell drawer: slides in with a staggered link reveal, traps focus state via `inert`. */
function appDrawer() {
  const drawer = document.getElementById("drawer");
  const backdrop = document.getElementById("drawer-backdrop");
  const opener = document.querySelector("[data-drawer-open]");
  if (!drawer || !backdrop || !opener) return;
  let isOpen = false;

  const open = () => {
    if (isOpen) return;
    isOpen = true;
    drawer.removeAttribute("inert");
    drawer.setAttribute("aria-hidden", "false");
    opener.setAttribute("aria-expanded", "true");
    backdrop.classList.remove("hidden");
    stopScroll();
    document.body.style.overflow = "hidden";
    if (motionOK()) {
      window.gsap.fromTo(backdrop, { opacity: 0 }, { opacity: 1, duration: 0.25 });
      window.gsap.fromTo(drawer, { x: 0, xPercent: -100 }, { xPercent: 0, duration: 0.45, ease: EASE.soft });
      window.gsap.fromTo(drawer.querySelectorAll(".side-link"), { opacity: 0, x: -14 },
        { opacity: 1, x: 0, duration: 0.35, ease: EASE.out, stagger: 0.035, delay: 0.08 });
    } else {
      drawer.style.transform = "translateX(0)";
    }
    drawer.querySelector("[data-drawer-close]")?.focus();
  };

  const close = () => {
    if (!isOpen) return;
    isOpen = false;
    drawer.setAttribute("inert", "");
    drawer.setAttribute("aria-hidden", "true");
    opener.setAttribute("aria-expanded", "false");
    startScroll();
    document.body.style.overflow = "";
    const hide = () => backdrop.classList.add("hidden");
    if (motionOK()) {
      window.gsap.to(backdrop, { opacity: 0, duration: 0.2, onComplete: hide });
      window.gsap.to(drawer, { xPercent: -100, duration: 0.3, ease: EASE.in });
    } else {
      drawer.style.transform = "";
      hide();
    }
    opener.focus();
  };

  opener.addEventListener("click", open);
  document.querySelectorAll("[data-drawer-close]").forEach((el) => el.addEventListener("click", close));
  document.addEventListener("keydown", (event) => event.key === "Escape" && close());
  window.matchMedia("(min-width: 1024px)").addEventListener("change", (event) => event.matches && close());
}

export function initNavigation() {
  navbarOnScroll();
  publicMobileMenu();
  appDrawer();
}
