// Shared motion constants and guards. Every animation in the app checks motionOK().

export const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

/** True when GSAP is loaded and the user has not asked for reduced motion. */
export const motionOK = () => Boolean(window.gsap) && !reducedMotion.matches;

// Framer-Motion-like vocabulary expressed as GSAP eases.
export const EASE = {
  out: "power3.out", // default entrance
  spring: "back.out(1.5)", // playful overshoot for small elements
  soft: "expo.out", // long, soft settle
  in: "power2.in", // exits
};

export const DURATION = { fast: 0.2, base: 0.5, slow: 0.8 };
