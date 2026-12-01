// On-device speech to text for the mic button. Runs a small Whisper model inside the browser
// (Safari, Chrome and the iPhone home-screen app), so no transcription key or server is needed.
// The model downloads once (about 40 MB) and the browser caches it for next time.
const LIB = "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1/dist/transformers.min.js";
const MODEL = "Xenova/whisper-tiny.en";

let asrPromise = null;
const files = {};

function load() {
  if (!asrPromise) {
    asrPromise = (async () => {
      const { pipeline, env } = await import(LIB);
      env.allowLocalModels = false;
      return pipeline("automatic-speech-recognition", MODEL, {
        dtype: "q8",
        device: "wasm",
        progress_callback: (p) => {
          if (p.status === "progress" && p.file && p.total) {
            files[p.file] = { loaded: p.loaded, total: p.total };
            const all = Object.values(files);
            const loaded = all.reduce((s, f) => s + f.loaded, 0), total = all.reduce((s, f) => s + f.total, 0);
            postMessage({ type: "progress", pct: total ? Math.round((loaded / total) * 100) : 0, mb: Math.round(total / 1e6) });
          }
        },
      });
    })().catch((e) => { asrPromise = null; throw e; });
  }
  return asrPromise;
}

self.onmessage = async (e) => {
  const { type, id, audio } = e.data || {};
  try {
    if (type === "load") {
      await load();
      postMessage({ type: "ready" });
    } else if (type === "run") {
      const asr = await load();
      const out = await asr(audio, { chunk_length_s: 30, stride_length_s: 5 });
      const text = (Array.isArray(out) ? out.map((o) => o.text).join(" ") : out.text || "").trim();
      postMessage({ type: "result", id, text });
    }
  } catch (err) {
    postMessage({ type: "error", id, error: String((err && err.message) || err) });
  }
};
