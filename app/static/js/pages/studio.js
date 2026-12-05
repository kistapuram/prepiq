// Career Studio: submit a generator form, then open the saved draft.
import { api } from "../api.js";
import { toast } from "../components/toast.js";
import { applyFieldErrors, setLoading, validateForm } from "../forms.js";

document.querySelectorAll("form[data-studio]").forEach((form) => {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!validateForm(form)) return;
    const button = form.querySelector('[type="submit"]');
    setLoading(button, true);
    try {
      const data = await api(form.dataset.url, { method: "POST", body: Object.fromEntries(new FormData(form)) });
      window.location.assign(data.redirect);
    } catch (error) {
      if (!applyFieldErrors(form, error.fields)) toast(error.message, "error");
      setLoading(button, false);
    }
  });
});

document.getElementById("copy-result")?.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(document.getElementById("result-text").textContent);
    toast("Draft copied.", "success");
  } catch {
    toast("Select the text and press Ctrl+C to copy.", "info");
  }
});
