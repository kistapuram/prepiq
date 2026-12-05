// Application board: add, drag between stages, or move with the stage menu (keyboard and touch).
import { api } from "../api.js";
import { toast, toastAfterNavigation } from "../components/toast.js";
import { applyFieldErrors, setLoading, validateForm } from "../forms.js";

const form = document.getElementById("application-form");
const board = document.getElementById("board");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!validateForm(form)) return;
  const button = form.querySelector('[type="submit"]');
  setLoading(button, true);
  try {
    await api(form.dataset.url, { method: "POST", body: Object.fromEntries(new FormData(form)) });
    toastAfterNavigation("Application added.");
    window.location.reload();
  } catch (error) {
    if (!applyFieldErrors(form, error.fields)) toast(error.message, "error");
    setLoading(button, false);
  }
});

async function move(card, stage) {
  if (card.closest("[data-stage]").dataset.stage === stage) return;
  try {
    await api(card.dataset.url, { method: "PATCH", body: { stage } });
    toastAfterNavigation("Application moved.");
    window.location.reload(); // refreshes counts and statistics
  } catch (error) {
    card.querySelector("[data-stage-select]").value = card.closest("[data-stage]").dataset.stage;
    toast(error.message, "error");
  }
}

board.addEventListener("change", (event) => {
  const select = event.target.closest("[data-stage-select]");
  if (select) move(select.closest("[data-row]"), select.value);
});

let dragged = null;
board.addEventListener("dragstart", (event) => {
  dragged = event.target.closest("[data-row]");
  if (!dragged) return;
  event.dataTransfer.effectAllowed = "move";
  event.dataTransfer.setData("text/plain", dragged.dataset.url);
});
board.addEventListener("dragend", () => {
  dragged = null;
  board.querySelectorAll("[data-stage]").forEach((column) => column.classList.remove("!border-brand-400"));
});
board.querySelectorAll("[data-stage]").forEach((column) => {
  column.addEventListener("dragover", (event) => {
    if (!dragged) return;
    event.preventDefault();
    column.classList.add("!border-brand-400");
  });
  column.addEventListener("dragleave", (event) => {
    if (!column.contains(event.relatedTarget)) column.classList.remove("!border-brand-400");
  });
  column.addEventListener("drop", (event) => {
    event.preventDefault();
    column.classList.remove("!border-brand-400");
    if (dragged) move(dragged, column.dataset.stage);
  });
});
