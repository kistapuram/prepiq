// Sharing preferences: save each toggle immediately and keep the link row in step.
import { api } from "../api.js";
import { toast } from "../components/toast.js";

const section = document.getElementById("sharing");
const linkRow = document.getElementById("share-link");

section.addEventListener("change", async (event) => {
  const box = event.target.closest('input[type="checkbox"]');
  if (!box) return;
  box.disabled = true;
  try {
    const data = await api(section.dataset.url, { method: "POST", body: { [box.name]: box.checked } });
    linkRow.hidden = !data.is_public;
    toast("Sharing preference saved.", "success");
    if (box.name === "on_leaderboard") window.location.reload();
  } catch (error) {
    box.checked = !box.checked;
    toast(error.message, "error");
  } finally {
    box.disabled = false;
  }
});

document.getElementById("copy-link").addEventListener("click", async () => {
  const input = linkRow.querySelector("input");
  try {
    await navigator.clipboard.writeText(input.value);
    toast("Link copied.", "success");
  } catch {
    input.select();
    toast("Press Ctrl+C to copy the link.", "info");
  }
});
