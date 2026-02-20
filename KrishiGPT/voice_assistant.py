"""
KrishiMitra Voice Assistant — Groq Whisper Edition
  1. Browser MediaRecorder captures audio (reliable on all devices)
  2. AudioContext AnalyserNode handles 2-second silence detection
  3. Audio blob  →  POST /voice-stt  →  Groq Whisper transcript
  4. Transcript  →  POST /voice-chat  →  Groq LLM response text
  5. Response  →  Browser SpeechSynthesis TTS (supports Indian languages)
  Loop repeats automatically until user clicks End or says "band karo".
"""

import streamlit as st
import streamlit.components.v1 as components

# ─────────────────────────────────────────
# Language config (whisper = name passed to backend, tts = BCP-47 for browser)
# ─────────────────────────────────────────
LANGUAGES = {
    "Hindi (हिंदी)":       {"tts": "hi-IN",  "whisper": "Hindi",     "flag": "🇮🇳", "name": "Hindi"},
    "Malayalam (മലയാളം)":  {"tts": "ml-IN",  "whisper": "Malayalam",  "flag": "🌴", "name": "Malayalam"},
    "Tamil (தமிழ்)":       {"tts": "ta-IN",  "whisper": "Tamil",      "flag": "🌟", "name": "Tamil"},
    "Telugu (తెలుగు)":     {"tts": "te-IN",  "whisper": "Telugu",     "flag": "⭐", "name": "Telugu"},
    "Kannada (ಕನ್ನಡ)":    {"tts": "kn-IN",  "whisper": "Kannada",    "flag": "🔷", "name": "Kannada"},
    "Bengali (বাংলা)":     {"tts": "bn-IN",  "whisper": "Bengali",    "flag": "🌸", "name": "Bengali"},
    "Punjabi (ਪੰਜਾਬੀ)":   {"tts": "pa-IN",  "whisper": "Punjabi",    "flag": "🌾", "name": "Punjabi"},
    "English":              {"tts": "en-IN",  "whisper": "English",    "flag": "📤", "name": "English"},
}


def _build_voice_html(tts_lang: str, whisper_lang: str, language_name: str, api_url: str) -> str:
    """Return a self-contained HTML page that runs the entire voice loop in-browser via Groq Whisper."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; font-family:'Segoe UI',sans-serif; }}
  body {{ background:#0f1117; color:#fff; display:flex; flex-direction:column;
          align-items:center; padding:16px; min-height:100vh; }}

  #status-ring {{
    width:110px; height:110px; border-radius:50%;
    display:flex; align-items:center; justify-content:center;
    font-size:2.6rem; margin:8px auto; transition:all 0.4s ease;
  }}
  .ring-idle      {{ background:#222; }}
  .ring-recording {{ background:radial-gradient(circle,#1b5e20,#2e7d32); animation:pulse-green 1.2s infinite; }}
  .ring-uploading {{ background:radial-gradient(circle,#e65100,#f57c00); }}
  .ring-thinking  {{ background:radial-gradient(circle,#1a237e,#283593); }}
  .ring-speaking  {{ background:radial-gradient(circle,#4a148c,#6a1b9a); animation:pulse-purple 0.8s infinite; }}
  .ring-stopped   {{ background:#b71c1c; }}
  @keyframes pulse-green {{
    0%   {{ box-shadow:0 0 0 0   rgba(76,175,80,0.7); }}
    70%  {{ box-shadow:0 0 0 20px rgba(76,175,80,0);  }}
    100% {{ box-shadow:0 0 0 0   rgba(76,175,80,0);   }}
  }}
  @keyframes pulse-purple {{
    0%   {{ box-shadow:0 0 0 0   rgba(156,39,176,0.7); }}
    70%  {{ box-shadow:0 0 0 20px rgba(156,39,176,0);  }}
    100% {{ box-shadow:0 0 0 0   rgba(156,39,176,0);   }}
  }}

  #status-text {{ font-size:1rem; font-weight:600; margin-bottom:4px; text-align:center; }}

  #interim-text {{
    font-size:0.85rem; color:#76ff03; min-height:20px;
    max-width:480px; text-align:center; margin-bottom:8px; font-style:italic;
  }}

  #silence-bar-wrap {{
    width:300px; height:6px; background:#333; border-radius:3px;
    margin:6px auto; overflow:hidden; display:none;
  }}
  #silence-bar {{
    height:6px; background:#76ff03; width:100%; border-radius:3px;
    transition:width 0.1s linear;
  }}

  #volume-bar-wrap {{
    width:300px; height:8px; background:#222; border-radius:4px; margin:4px auto 8px;
    display:none;
  }}
  #volume-bar {{
    height:8px; background:#4caf50; width:0%; border-radius:4px;
    transition:width 0.05s linear;
  }}

  .btn-row {{ display:flex; gap:10px; margin:10px 0; justify-content:center; flex-wrap:wrap; }}
  .btn {{
    padding:10px 22px; border-radius:24px; border:none; cursor:pointer;
    font-size:0.95rem; font-weight:700; transition:all 0.2s;
  }}
  .btn:disabled {{ opacity:0.35; cursor:not-allowed; }}
  #btn-start {{ background:#2e7d32; color:#fff; }}
  #btn-start:hover:not(:disabled) {{ background:#43a047; }}
  #btn-stop  {{ background:#c62828; color:#fff; }}
  #btn-stop:hover:not(:disabled)  {{ background:#e53935; }}

  #chat-box {{
    width:100%; max-width:480px; height:240px; overflow-y:auto;
    background:#1a1a2e; border-radius:12px; padding:12px;
    display:flex; flex-direction:column; gap:8px; margin-top:10px;
  }}
  .bubble {{
    max-width:85%; padding:8px 12px; border-radius:12px;
    font-size:0.85rem; line-height:1.45; word-break:break-word;
  }}
  .bubble-user {{ background:#1565c0; align-self:flex-end;   color:#fff; border-bottom-right-radius:2px; }}
  .bubble-bot  {{ background:#2e7d32; align-self:flex-start; color:#fff; border-bottom-left-radius:2px; }}
  .bubble-info {{ background:#333;    align-self:center;     color:#aaa; font-size:0.75rem; font-style:italic; }}

  #error-box {{
    width:100%; max-width:480px; background:#7f0000; color:#fff;
    border-radius:8px; padding:10px 14px; font-size:0.82rem;
    margin-top:8px; display:none;
  }}
</style>
</head>
<body>

<div id="status-ring" class="ring-idle">🎙️</div>
<div id="status-text">Click Start to begin</div>
<div id="interim-text"></div>
<div id="silence-bar-wrap"><div id="silence-bar"></div></div>
<div id="volume-bar-wrap"><div id="volume-bar"></div></div>

<div class="btn-row">
  <button class="btn" id="btn-start" onclick="startConversation()">🟢 Start</button>
  <button class="btn" id="btn-stop"  onclick="stopConversation()" disabled>🔴 End</button>
</div>

<div id="chat-box"></div>
<div id="error-box"></div>

<script>
const API_BASE     = "{api_url}";
const TTS_LANG     = "{tts_lang}";
const WHISPER_LANG = "{whisper_lang}";
const LANGUAGE     = "{language_name}";

const VOSK_SAMPLE_RATE  = 16000;  // Vosk requires 16 kHz
const SILENCE_THRESHOLD = 0.015;  // Float32 RMS (0.0–1.0); raise if too sensitive
const SILENCE_DELAY_MS  = 2000;
const MIN_RECORD_MS     = 600;

let isRunning      = false;
let audioStream    = null;
let audioContext   = null;
let analyser       = null;
let scriptProc     = null;   // ScriptProcessorNode – captures raw PCM
let pcmFloatBufs   = [];     // collected Float32Array buffers
let silenceStart   = null;
let recordStart    = null;
let rafId          = null;
let convHistory    = [];

const statusRing  = document.getElementById("status-ring");
const statusText  = document.getElementById("status-text");
const interimEl   = document.getElementById("interim-text");
const chatBox     = document.getElementById("chat-box");
const errorBox    = document.getElementById("error-box");
const silenceWrap = document.getElementById("silence-bar-wrap");
const silenceBar  = document.getElementById("silence-bar");
const volWrap     = document.getElementById("volume-bar-wrap");
const volBar      = document.getElementById("volume-bar");

/* ── helpers ──────────────────────────────────────────── */
function setStatus(state, label) {{
  statusRing.className = "ring-" + state;
  const icons = {{ idle:"🎙️", recording:"🔴", uploading:"⬆️", thinking:"💭", speaking:"🔊", stopped:"⛔" }};
  statusRing.textContent = icons[state] || "🎙️";
  statusText.textContent = label || state;
}}
function addBubble(role, text) {{
  const d = document.createElement("div");
  d.className = "bubble bubble-" + role;
  d.textContent = text;
  chatBox.appendChild(d);
  chatBox.scrollTop = chatBox.scrollHeight;
}}
function showError(msg) {{
  errorBox.textContent = "⚠️ " + msg;
  errorBox.style.display = "block";
  setTimeout(() => {{ errorBox.style.display = "none"; }}, 7000);
}}
function hideError() {{ errorBox.style.display = "none"; }}

/* ── silence bar ──────────────────────────────────────── */
function startSilenceBar() {{
  silenceWrap.style.display = "block";
  silenceBar.style.transition = "none";
  silenceBar.style.width = "100%";
  requestAnimationFrame(() => {{
    silenceBar.style.transition = "width " + (SILENCE_DELAY_MS / 1000) + "s linear";
    silenceBar.style.width = "0%";
  }});
}}
function stopSilenceBar() {{
  silenceWrap.style.display = "none";
  silenceBar.style.transition = "none";
  silenceBar.style.width = "100%";
}}

/* ── WAV encoder (Float32 PCM → 16-bit mono WAV) ─────── */
function downsample(buffer, fromRate, toRate) {{
  if (fromRate === toRate) return buffer;
  const ratio   = fromRate / toRate;
  const outLen  = Math.round(buffer.length / ratio);
  const out     = new Float32Array(outLen);
  for (let i = 0; i < outLen; i++) {{
    const start = Math.floor(i * ratio);
    const end   = Math.min(Math.floor((i + 1) * ratio), buffer.length);
    let sum = 0;
    for (let j = start; j < end; j++) sum += buffer[j];
    out[i] = sum / (end - start);
  }}
  return out;
}}

function encodeWAV(floatSamples, sampleRate) {{
  const numSamples = floatSamples.length;
  const buf = new ArrayBuffer(44 + numSamples * 2);
  const view = new DataView(buf);
  function writeStr(off, str) {{ for (let i = 0; i < str.length; i++) view.setUint8(off + i, str.charCodeAt(i)); }}
  writeStr(0,  "RIFF");
  view.setUint32(4,  36 + numSamples * 2, true);
  writeStr(8,  "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);           // PCM chunk size
  view.setUint16(20, 1,  true);           // PCM format
  view.setUint16(22, 1,  true);           // 1 channel (mono)
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true); // byte rate
  view.setUint16(32, 2,  true);           // block align
  view.setUint16(34, 16, true);           // 16-bit depth
  writeStr(36, "data");
  view.setUint32(40, numSamples * 2, true);
  for (let i = 0; i < numSamples; i++) {{
    const s = Math.max(-1, Math.min(1, floatSamples[i]));
    view.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
  }}
  return new Blob([buf], {{ type: "audio/wav" }});
}}

/* ── start recording via AudioContext PCM ─────────────── */
async function startRecording() {{
  if (!isRunning) return;
  hideError();
  pcmFloatBufs = [];
  recordStart  = Date.now();
  silenceStart = null;

  if (!audioStream) {{
    try {{
      audioStream = await navigator.mediaDevices.getUserMedia({{ audio: true, video: false }});
    }} catch (e) {{
      showError("Mic access denied: " + e.message);
      isRunning = false;
      setStatus("stopped", "Mic denied — allow mic and retry");
      document.getElementById("btn-start").disabled = false;
      document.getElementById("btn-stop").disabled  = true;
      return;
    }}
  }}

  if (!audioContext || audioContext.state === "closed") {{
    audioContext = new (window.AudioContext || window.webkitAudioContext)();
  }}

  const src = audioContext.createMediaStreamSource(audioStream);

  // Analyser for volume + silence detection
  analyser = audioContext.createAnalyser();
  analyser.fftSize = 512;
  src.connect(analyser);

  // ScriptProcessorNode captures raw float32 PCM
  scriptProc = audioContext.createScriptProcessor(4096, 1, 1);
  src.connect(scriptProc);
  scriptProc.connect(audioContext.destination);
  scriptProc.onaudioprocess = (e) => {{
    if (!isRunning) return;
    const ch = e.inputBuffer.getChannelData(0);
    // RMS for silence detection
    let sum = 0;
    for (let i = 0; i < ch.length; i++) sum += ch[i] * ch[i];
    const rms = Math.sqrt(sum / ch.length);
    const pct = Math.min(100, (rms / 0.3) * 100);
    volBar.style.width = pct + "%";

    const recDur = Date.now() - (recordStart || 0);
    const isSilent = rms < SILENCE_THRESHOLD;

    if (isSilent && recDur > MIN_RECORD_MS) {{
      if (!silenceStart) {{
        silenceStart = Date.now();
        startSilenceBar();
      }} else if (Date.now() - silenceStart >= SILENCE_DELAY_MS) {{
        silenceStart = null;
        stopSilenceBar();
        submitAudio();
        return;
      }}
    }} else if (!isSilent) {{
      silenceStart = null;
      stopSilenceBar();
    }}

    // Store copy of PCM buffer
    pcmFloatBufs.push(new Float32Array(ch));
  }};

  volWrap.style.display = "block";
  setStatus("recording", "🎤 Listening… speak now");
  interimEl.textContent = "";
}}

/* ── stop, encode WAV, send to Vosk/Whisper ──────────── */
function submitAudio() {{
  // Detach ScriptProcessor so it stops collecting
  if (scriptProc) {{
    scriptProc.disconnect();
    scriptProc.onaudioprocess = null;
    scriptProc = null;
  }}
  volWrap.style.display = "none";

  const dur = Date.now() - (recordStart || 0);
  if (dur < MIN_RECORD_MS || pcmFloatBufs.length === 0) {{
    if (isRunning) startRecording();
    return;
  }}

  // Merge all Float32 buffers into one array
  const totalLen = pcmFloatBufs.reduce((s, b) => s + b.length, 0);
  const merged = new Float32Array(totalLen);
  let offset = 0;
  for (const b of pcmFloatBufs) {{ merged.set(b, offset); offset += b.length; }}
  pcmFloatBufs = [];

  // Downsample to 16 kHz for Vosk
  const nativeRate  = audioContext ? audioContext.sampleRate : 44100;
  const downsampled = downsample(merged, nativeRate, VOSK_SAMPLE_RATE);
  const wavBlob     = encodeWAV(downsampled, VOSK_SAMPLE_RATE);

  setStatus("uploading", "📤 Transcribing…");

  const fd = new FormData();
  fd.append("audio",         wavBlob,      "voice.wav");
  fd.append("language_name", WHISPER_LANG);

  fetch(API_BASE + "/voice-stt", {{ method: "POST", body: fd }})
    .then(r => r.json())
    .then(data => {{
      const engine     = data.engine || "";
      const transcript = (data.transcript || "").trim();
      interimEl.textContent = transcript
        ? transcript + (engine ? " [" + engine + "]" : "")
        : "(no speech detected)";
      if (!transcript) {{
        setTimeout(() => {{ interimEl.textContent = ""; if (isRunning) startRecording(); }}, 1200);
        return;
      }}
      addBubble("user", transcript);
      const lower = transcript.toLowerCase();
      if (lower.includes("band karo") || lower.includes("stop conversation") ||
          lower.includes("bye") || lower.includes("exit")) {{
        stopConversation(); return;
      }}
      getAIResponse(transcript);
    }})
    .catch(e => {{
      showError("STT error: " + e.message + " — Is uvicorn running on port 8000?");
      if (isRunning) setTimeout(startRecording, 1500);
    }});
}}

/* ── LLM response ─────────────────────────────────────── */
function getAIResponse(userText) {{
  setStatus("thinking", "💭 Getting response…");
  convHistory.push({{ role: "user", content: userText }});

  fetch(API_BASE + "/voice-chat", {{
    method: "POST",
    headers: {{ "Content-Type": "application/json" }},
    body: JSON.stringify({{
      text: userText,
      conversation_history: convHistory.slice(-6),
      language_name: LANGUAGE
    }})
  }})
    .then(r => r.json())
    .then(data => {{
      const reply    = (data.response || "").trim();
      const ragUsed  = data.rag_used || false;
      if (!reply) {{ if (isRunning) startRecording(); return; }}
      convHistory.push({{ role: "assistant", content: reply }});
      addBubble("bot", reply + (ragUsed ? " 📚" : ""));
      interimEl.textContent = "";
      speak(reply, () => {{ if (isRunning) startRecording(); }});
    }})
    .catch(e => {{
      showError("AI error: " + e.message);
      if (isRunning) setTimeout(startRecording, 1500);
    }});
}}

/* ── TTS: gTTS via backend (/voice-tts) ──────────────── */
let currentAudio = null;
function stopAudio() {{
  if (currentAudio) {{ currentAudio.pause(); currentAudio.src = ""; currentAudio = null; }}
}}
function speak(text, onEnd) {{
  stopAudio();
  setStatus("speaking", "🔊 Speaking…");
  fetch(API_BASE + "/voice-tts", {{
    method: "POST",
    headers: {{ "Content-Type": "application/json" }},
    body: JSON.stringify({{ text: text, language_name: LANGUAGE }})
  }})
    .then(r => r.json())
    .then(data => {{
      if (!data.audio_b64) {{ if (onEnd) onEnd(); return; }}
      const url   = "data:" + data.mime + ";base64," + data.audio_b64;
      const audio = new Audio(url);
      currentAudio = audio;
      const watchdog = setTimeout(() => {{ stopAudio(); if (onEnd) onEnd(); }}, 20000);
      audio.onended = () => {{ clearTimeout(watchdog); currentAudio = null; if (onEnd) onEnd(); }};
      audio.onerror = () => {{ clearTimeout(watchdog); currentAudio = null; if (onEnd) onEnd(); }};
      audio.play().catch(e => {{ clearTimeout(watchdog); showError("Audio: " + e.message); if (onEnd) onEnd(); }});
    }})
    .catch(e => {{ showError("TTS error: " + e.message); if (onEnd) onEnd(); }});
}}

/* ── start / stop conversation ────────────────────────── */
async function startConversation() {{
  if (isRunning) return;
  isRunning = true;
  document.getElementById("btn-start").disabled = true;
  document.getElementById("btn-stop").disabled  = false;
  convHistory = [];
  hideError();

  const greeting = LANGUAGE === "English"
    ? "Hello! I am KrishiMitra. Ask me anything about farming."
    : "नमस्ते! मैं कृषिमित्र हूँ। बोलिए, मैं सुन रहा हूँ।";

  addBubble("bot", "👋 " + greeting);
  speak(greeting, () => {{ if (isRunning) startRecording(); }});
}}

function stopConversation() {{
  isRunning = false;
  stopSilenceBar();
  silenceStart = null;
  volWrap.style.display = "none";

  if (scriptProc) {{
    try {{ scriptProc.disconnect(); scriptProc.onaudioprocess = null; }} catch (e) {{}}
    scriptProc = null;
  }}
  stopAudio();

  if (audioStream) {{
    audioStream.getTracks().forEach(t => t.stop());
    audioStream = null;
  }}
  if (audioContext && audioContext.state !== "closed") {{
    audioContext.close(); audioContext = null; analyser = null;
  }}

  setStatus("stopped", "⛔ Conversation ended");
  interimEl.textContent = "";
  document.getElementById("btn-start").disabled = false;
  document.getElementById("btn-stop").disabled  = true;

  const bye = LANGUAGE === "English" ? "Thank you! Happy farming!" : "धन्यवाद! खुश रहें।";
  addBubble("bot", bye);
}}
</script>
</body>
</html>"""


# ─────────────────────────────────────────
# Streamlit render function
# ─────────────────────────────────────────
def render_voice_assistant():
    st.markdown("## 🎙️ KrishiMitra — Voice Assistant (Groq Whisper)")
    st.markdown(
        "बोलिए, हम सुन रहे हैं &nbsp;|&nbsp; Speak, we are listening &nbsp;&nbsp;"
        "**| Chrome / Edge recommended**"
    )

    col_lang, col_flag = st.columns([4, 1])
    with col_lang:
        selected = st.selectbox(
            "🌍 Select Language / अपनी भाषा चुनें",
            options=list(LANGUAGES.keys()),
            key="vm_language"
        )
    lang = LANGUAGES[selected]
    with col_flag:
        st.markdown(
            f"<div style='font-size:3rem;text-align:center;margin-top:14px'>{lang['flag']}</div>",
            unsafe_allow_html=True
        )

    st.info(
        "**How to use:** Press **🟢 Start** — KrishiMitra greets you. "
        "Speak your question — **Groq Whisper** transcribes your voice accurately. "
        "After **2 seconds of silence** the answer plays automatically. "
        "The loop continues until you press **🔴 End** or say **'band karo'**."
    )

    html = _build_voice_html(
        tts_lang=lang["tts"],
        whisper_lang=lang["whisper"],
        language_name=lang["name"],
        api_url="http://localhost:8000"
    )
    components.html(html, height=740, scrolling=False)
