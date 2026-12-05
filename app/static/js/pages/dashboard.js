// Dashboard and readiness pages: trend chart and the "recalculate" action.
import { api } from "../api.js";
import { readJSON, trendChart } from "../components/charts.js";
import { toast } from "../components/toast.js";
import { setLoading } from "../forms.js";

trendChart(document.getElementById("trend-chart"), readJSON("trend-data", []));

const refresh = document.querySelector("[data-refresh-readiness]");
refresh?.addEventListener("click", async () => {
  setLoading(refresh, true);
  try {
    const data = await api(refresh.dataset.refreshReadiness, { method: "POST" });
    toast(`${data.message} Current score: ${data.score}`, "success", 1800);
    setTimeout(() => window.location.reload(), 900);
  } catch (error) {
    toast(error.message, "error");
    setLoading(refresh, false);
  }
});
