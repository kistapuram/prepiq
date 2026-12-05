// Job match form: validate, submit as JSON, then load the saved result.
import { api } from "../api.js";
import { toast, toastAfterNavigation } from "../components/toast.js";
import { applyFieldErrors, setLoading, validateForm } from "../forms.js";

const form = document.getElementById("match-form");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!validateForm(form)) return;

  const button = form.querySelector('[type="submit"]');
  setLoading(button, true);
  try {
    const data = await api(form.dataset.url, {
      method: "POST",
      body: {
        job_title: form.elements.job_title.value.trim(),
        job_description: form.elements.job_description.value,
        resume_id: Number(form.elements.resume_id.value),
      },
    });
    toastAfterNavigation(`Match calculated: ${data.match_percent}%`);
    window.location.assign(data.redirect);
  } catch (error) {
    applyFieldErrors(form, error.fields);
    toast(error.message, "error");
    setLoading(button, false);
  }
});
