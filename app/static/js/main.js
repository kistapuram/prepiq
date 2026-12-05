// Entry point loaded on every page.
import { animateOut, initAnimations } from "./animations.js";
import { api } from "./api.js";
import { confirmDialog, initModals } from "./components/modal.js";
import { showFlashedMessages, toast } from "./components/toast.js";
import { initForms, setLoading } from "./forms.js";
import { initMicroInteractions } from "./micro.js";
import { initNavigation } from "./navigation.js";

/**
 * Generic delete buttons: <button data-delete-url="/api/..." data-confirm="...">.
 * Removes the closest [data-row], or follows data-redirect / the server's redirect.
 */
function initDeleteButtons() {
  document.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-delete-url]");
    if (!button) return;
    const confirmed = await confirmDialog({ title: "Delete this item?", message: button.dataset.confirm || "This cannot be undone." });
    if (!confirmed) return;

    setLoading(button, true);
    try {
      const data = await api(button.dataset.deleteUrl, { method: "DELETE" });
      const redirect = button.dataset.redirect || (button.closest("[data-row]") ? "" : data.redirect);
      if (redirect) {
        window.location.assign(redirect);
        return;
      }
      const row = button.closest("[data-row]");
      const list = row?.parentElement;
      if (row) await animateOut(row);
      toast(data.message || "Deleted.", "success");
      if (list && !list.querySelector("[data-row]")) window.location.reload(); // show the empty state
    } catch (error) {
      toast(error.message, "error");
      setLoading(button, false);
    }
  });
}

/** Tabs: [data-tabs] containers with .tab[data-tab="panel-id"] buttons. */
function initTabs() {
  document.querySelectorAll("[data-tabs]").forEach((group) => {
    const tabs = [...group.querySelectorAll(".tab[data-tab]")];
    const select = (tab) => {
      tabs.forEach((t) => {
        const selected = t === tab;
        t.setAttribute("aria-selected", String(selected));
        t.tabIndex = selected ? 0 : -1;
        const panel = document.getElementById(t.dataset.tab);
        if (panel) panel.hidden = !selected;
      });
    };
    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => select(tab));
      tab.addEventListener("keydown", (event) => {
        if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
        const next = tabs[(index + (event.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
        next.focus();
        select(next);
      });
    });
  });
}

function init() {
  window.__prepiqReady = true;
  initAnimations();
  initNavigation();
  initForms();
  initModals();
  initMicroInteractions();
  initDeleteButtons();
  initTabs();
  showFlashedMessages();
}

init();
