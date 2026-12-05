// Voice mode for mock interviews, using the browser's own speech APIs:
// read the question aloud, dictate the answer, and show speaking pace and filler words.
import { toast } from "../components/toast.js";

const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const FILLERS = /\b(um+|uh+|basically|actually|you know|kind of|sort of|i guess|like i said)\b/gi;

const textarea = document.getElementById("answer");
const speakButton = document.getElementById("speak-question");
const micButton = document.getElementById("dictate");
const micLabel = document.getElementById("dictate-label");
const stats = document.getElementById("delivery");

if ("speechSynthesis" in window) {
  speakButton.hidden = false;
  speakButton.addEventListener("click", () => {
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(document.getElementById("question-text").textContent));
  });
  window.addEventListener("pagehide", () => window.speechSynthesis.cancel());
}

if (Recognition) {
  micButton.hidden = false;
  const recognition = new Recognition();
  recognition.lang = "en-IN";
  recognition.continuous = true;
  recognition.interimResults = false;

  let listening = false;
  let startedAt = 0;
  let spoken = "";

  const render = () => {
    const words = (spoken.match(/\S+/g) || []).length;
    const minutes = (Date.now() - startedAt) / 60000;
    const pace = minutes > 0.08 ? `${Math.round(words / minutes)} words/min` : "measuring pace";
    const fillers = (spoken.match(FILLERS) || []).length;
    stats.hidden = false;
    stats.textContent = `Spoken: ${words} words · ${pace} · ${fillers} filler word(s) · 110–160 words/min is comfortable`;
  };

  const setListening = (value) => {
    listening = value;
    micLabel.textContent = value ? "Stop dictating" : "Dictate answer";
    micButton.setAttribute("aria-pressed", String(value));
    micButton.classList.toggle("!border-danger/60", value);
  };

  const stop = () => {
    if (listening) recognition.stop();
  };

  recognition.addEventListener("result", (event) => {
    if (textarea.readOnly) return; // answer already submitted
    for (let i = event.resultIndex; i < event.results.length; i += 1) {
      if (!event.results[i].isFinal) continue;
      const text = event.results[i][0].transcript.trim();
      spoken += ` ${text}`;
      const joined = textarea.value ? `${textarea.value.trimEnd()} ${text}` : text;
      textarea.value = joined.slice(0, textarea.maxLength);
      textarea.dispatchEvent(new Event("input", { bubbles: true }));
    }
    render();
  });
  recognition.addEventListener("end", () => setListening(false));
  recognition.addEventListener("error", (event) => {
    if (event.error === "not-allowed") toast("Microphone permission was denied.", "error");
    else if (event.error !== "aborted" && event.error !== "no-speech") toast("Dictation stopped. You can keep typing.", "warning");
  });

  micButton.addEventListener("click", () => {
    if (listening) return stop();
    if (textarea.readOnly) return;
    spoken = "";
    startedAt = Date.now();
    try {
      recognition.start();
      setListening(true);
    } catch {
      toast("Dictation could not start. Try again.", "warning");
    }
  });

  document.getElementById("answer-form").addEventListener("submit", stop);
  document.getElementById("next-question").addEventListener("click", () => {
    stop();
    stats.hidden = true;
  });
}
