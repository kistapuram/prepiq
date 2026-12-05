// Profile page: details form, project/certification CRUD modals, password change, account deletion.
import { api } from "../api.js";
import { closeModal, openModal } from "../components/modal.js";
import { toast, toastAfterNavigation } from "../components/toast.js";
import { applyFieldErrors, clearFieldErrors, setLoading, validateForm } from "../forms.js";

/** Collect a form's named inputs into a plain object. */
function formValues(form) {
  const values = {};
  new FormData(form).forEach((value, key) => (values[key] = typeof value === "string" ? value.trim() : value));
  return values;
}

/**
 * Submit a form as JSON with validation, loading state and field-level server errors.
 * @returns {Promise<object|null>} the response payload, or null when validation failed
 */
async function submitJSON(form, url, method) {
  if (!validateForm(form)) return null;
  const button = form.querySelector('[type="submit"]');
  setLoading(button, true);
  try {
    return await api(url, { method, body: formValues(form) });
  } catch (error) {
    if (!applyFieldErrors(form, error.fields)) toast(error.message, "error");
    else toast(error.message, "error", 3000);
    return null;
  } finally {
    setLoading(button, false);
  }
}

// ---- Profile details -------------------------------------------------------
const profileForm = document.getElementById("profile-form");
const chips = document.getElementById("skill-chips");

function renderChips(skills) {
  chips.replaceChildren(
    ...skills.map((skill) => {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = skill;
      return chip;
    })
  );
}

profileForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = await submitJSON(profileForm, profileForm.dataset.url, "PUT");
  if (!data) return;
  profileForm.elements.skills.value = data.skills.join(", ");
  renderChips(data.skills);
  toastAfterNavigation(`${data.message} Readiness score: ${data.readiness}`);
  window.location.reload(); // refresh completion ring and sidebar name
});

// ---- Projects & certifications --------------------------------------------
const LABELS = { project: "project", certification: "certification" };

function openItemModal(kind, item = null) {
  const modal = document.getElementById(`${kind}-modal`);
  const form = modal.querySelector("form");
  form.reset();
  clearFieldErrors(form);
  form.dataset.itemId = item ? item.id : "";
  modal.querySelector("[data-item-title]").textContent = `${item ? "Edit" : "Add"} ${LABELS[kind]}`;
  if (item) {
    Object.entries(item).forEach(([key, value]) => {
      if (form.elements[key]) form.elements[key].value = value ?? "";
    });
  }
  openModal(modal);
}

document.addEventListener("click", (event) => {
  const create = event.target.closest("[data-item-new]");
  if (create) return openItemModal(create.dataset.itemNew);
  const edit = event.target.closest("[data-item-edit]");
  if (edit) openItemModal(edit.dataset.itemEdit, JSON.parse(edit.dataset.item));
});

document.querySelectorAll("[data-item-form]").forEach((form) => {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const id = form.dataset.itemId;
    const url = id ? form.dataset.updateUrl.replace(/\/0$/, `/${id}`) : form.dataset.createUrl;
    const data = await submitJSON(form, url, id ? "PUT" : "POST");
    if (!data) return;
    toastAfterNavigation(data.message);
    window.location.reload();
  });
});

// ---- Password --------------------------------------------------------------
const passwordForm = document.getElementById("password-form");
passwordForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = await submitJSON(passwordForm, passwordForm.dataset.url, "PATCH");
  if (!data) return;
  passwordForm.reset();
  closeModal(document.getElementById("password-modal"));
  toast(data.message, "success");
});

// ---- Delete account --------------------------------------------------------
const deleteForm = document.getElementById("delete-account-form");
deleteForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = await submitJSON(deleteForm, deleteForm.dataset.url, "DELETE");
  if (data) window.location.assign(data.redirect);
});
