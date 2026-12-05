// Landing page: Three.js particle field in the hero and a scroll-scrubbed timeline.
import { motionOK, reducedMotion } from "../motion.js";

/** A slowly rotating constellation of points. Renders one static frame under reduced motion. */
function heroScene() {
  const canvas = document.getElementById("hero-canvas");
  const THREE = window.THREE;
  if (!canvas || !THREE) return;

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: false, powerPreference: "low-power" });
  } catch {
    return; // WebGL unavailable: the CSS grid and glow remain as the background
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 100);
  camera.position.z = 9;

  const COUNT = window.innerWidth < 640 ? 700 : 1500;
  const positions = new Float32Array(COUNT * 3);
  const colors = new Float32Array(COUNT * 3);
  const brand = new THREE.Color("#7462ff");
  const aqua = new THREE.Color("#3ddbd9");
  for (let i = 0; i < COUNT; i++) {
    // Points on a noisy sphere shell.
    const radius = 4.2 + Math.random() * 2.6;
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(2 * Math.random() - 1);
    positions[i * 3] = radius * Math.sin(phi) * Math.cos(theta);
    positions[i * 3 + 1] = radius * Math.sin(phi) * Math.sin(theta) * 0.62;
    positions[i * 3 + 2] = radius * Math.cos(phi);
    const color = brand.clone().lerp(aqua, Math.random());
    colors.set([color.r, color.g, color.b], i * 3);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  const points = new THREE.Points(
    geometry,
    new THREE.PointsMaterial({ size: 0.045, vertexColors: true, transparent: true, opacity: 0.75, depthWrite: false })
  );
  scene.add(points);

  const resize = () => {
    const { clientWidth: width, clientHeight: height } = canvas.parentElement;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.render(scene, camera);
  };
  resize();
  window.addEventListener("resize", resize);

  if (reducedMotion.matches) return; // static frame only

  const pointer = { x: 0, y: 0 };
  window.addEventListener("pointermove", (event) => {
    pointer.x = event.clientX / window.innerWidth - 0.5;
    pointer.y = event.clientY / window.innerHeight - 0.5;
  }, { passive: true });

  // Only render while the hero is on screen and the tab is visible.
  let visible = true;
  new IntersectionObserver(([entry]) => (visible = entry.isIntersecting)).observe(canvas);

  const clock = new THREE.Clock();
  const frame = () => {
    requestAnimationFrame(frame);
    if (!visible || document.hidden) return;
    const elapsed = clock.getElapsedTime();
    points.rotation.y = elapsed * 0.04 + pointer.x * 0.35;
    points.rotation.x = pointer.y * 0.2;
    renderer.render(scene, camera);
  };
  frame();
}

/** The timeline's progress line fills as the section scrolls through the viewport. */
function timelineScrub() {
  const line = document.getElementById("timeline-progress");
  if (!line) return;
  if (!motionOK()) {
    line.style.transform = "scaleY(1)";
    return;
  }
  window.gsap.to(line, {
    scaleY: 1,
    ease: "none",
    scrollTrigger: { trigger: "#timeline", start: "top 70%", end: "bottom 60%", scrub: 0.6 },
  });
}

/** Subtle parallax on the hero copy as the page scrolls away. */
function heroParallax() {
  if (!motionOK()) return;
  window.gsap.to("#hero-canvas", {
    yPercent: 18,
    ease: "none",
    scrollTrigger: { trigger: "#hero-canvas", start: "top top", end: "bottom top", scrub: true },
  });
}

heroScene();
timelineScrub();
heroParallax();
