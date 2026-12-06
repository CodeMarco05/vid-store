// vidstore web UI. Plain JS, no build step. User data is only ever inserted as text.
"use strict";

const state = { presets: [], limits: {}, files: [], jobs: [], finished: new Set() };
const $ = (selector) => document.querySelector(selector);
const encodeForm = $("#encode-form");
const NUMBER_FIELDS = ["cell_size", "width", "height", "fps", "repeat", "nsym"];
const PROFILE_FIELDS = ["color_bits", ...NUMBER_FIELDS];

// --- helpers --------------------------------------------------------------------------------

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function size(bytes) {
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`;
}

let messageTimer;
function message(text, isError = false) {
  const box = $("#message");
  box.textContent = text;
  box.className = isError ? "message error" : "message";
  box.hidden = false;
  clearTimeout(messageTimer);
  messageTimer = setTimeout(() => { box.hidden = true; }, isError ? 9000 : 5000);
}

async function api(method, path, body) {
  const options = { method, headers: {} };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) throw new Error((data && data.error) || `request failed (${response.status})`);
  return data;
}

function fillSelect(select, files, placeholder) {
  const previous = select.value;
  select.replaceChildren();
  if (placeholder !== undefined) select.append(new Option(placeholder, ""));
  for (const file of files) select.append(new Option(`${file.name} (${size(file.size)})`, file.id));
  if ([...select.options].some((o) => o.value === previous)) select.value = previous;
}

// --- presets and the encode form ------------------------------------------------------------

function applyPreset(name) {
  const preset = state.presets.find((p) => p.name === name);
  if (!preset) return;
  for (const field of PROFILE_FIELDS) encodeForm.elements[field].value = preset[field];
  updateCarrierControls();
  estimate();
}

function updateCarrierControls() {
  const hasCarrier = encodeForm.elements.carrier_id.value !== "";
  const strength = encodeForm.elements.strength;
  strength.disabled = !hasCarrier;
  $("#strength-value").textContent = hasCarrier ? strength.value : "(only with a carrier)";
  const gray = encodeForm.elements.color_bits.querySelector('option[value="2"]');
  gray.disabled = hasCarrier;
  if (hasCarrier && encodeForm.elements.color_bits.value === "2") {
    encodeForm.elements.color_bits.value = "1";
  }
}

function settings() {
  const values = { preset: encodeForm.elements.preset.value };
  for (const field of PROFILE_FIELDS) {
    const raw = encodeForm.elements[field].value.trim();
    if (raw !== "") values[field] = Number(raw);
  }
  return values;
}

let estimateTimer;
function estimate() {
  clearTimeout(estimateTimer);
  estimateTimer = setTimeout(async () => {
    const box = $("#estimate");
    const fileId = encodeForm.elements.file_id.value;
    if (!fileId) {
      box.textContent = "Choose a file to see the estimate.";
      return;
    }
    const carrier = encodeForm.elements.carrier_id.value !== "";
    try {
      const info = await api("POST", "/api/info", { file_id: fileId, carrier, ...settings() });
      box.textContent =
        `${size(info.file_size)} → ${info.payload_per_frame} bytes per frame · ` +
        `${info.data_frames} data frames · ${info.video_frames} video frames · ` +
        `about ${info.duration_seconds.toFixed(1)} s of video`;
    } catch (error) {
      box.textContent = `Not possible: ${error.message}`;
    }
  }, 250);
}

async function loadPresets() {
  const data = await api("GET", "/api/presets");
  state.presets = data.presets;
  state.limits = data.limits;
  const select = encodeForm.elements.preset;
  for (const preset of data.presets) {
    const label = `${preset.name} · ${preset.width}x${preset.height}, ${preset.payload_per_frame} B/frame`;
    select.append(new Option(label, preset.name));
  }
  select.value = data.default;
  for (const field of NUMBER_FIELDS) {
    encodeForm.elements[field].min = data.limits[field].min;
    encodeForm.elements[field].max = data.limits[field].max;
    encodeForm.elements[field].title = `${data.limits[field].min} – ${data.limits[field].max}`;
  }
  const strength = encodeForm.elements.strength;
  strength.min = data.limits.strength.min;
  strength.max = data.limits.strength.max;
  strength.value = data.limits.strength.default;
  $("#limits").textContent =
    `Up to ${size(data.max_upload_bytes)} per file, ${size(data.max_total_bytes)} of uploads in total.`;
  applyPreset(data.default);
}

encodeForm.addEventListener("input", (event) => {
  if (event.target.name === "strength") $("#strength-value").textContent = event.target.value;
});
encodeForm.addEventListener("change", (event) => {
  if (event.target.name === "preset") applyPreset(event.target.value);
  else {
    if (event.target.name === "carrier_id") updateCarrierControls();
    estimate();
  }
});
$("#reset").addEventListener("click", () => applyPreset(encodeForm.elements.preset.value));

encodeForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const body = { kind: "encode", file_id: encodeForm.elements.file_id.value, ...settings() };
  const carrier = encodeForm.elements.carrier_id.value;
  if (carrier) {
    body.carrier_id = carrier;
    body.strength = Number(encodeForm.elements.strength.value);
  }
  body.verify = encodeForm.elements.verify.checked;
  const output = encodeForm.elements.output_name.value.trim();
  if (output) body.output_name = output;
  await startJob(body, "Encoding started");
});

// --- decode and verify ----------------------------------------------------------------------

$("#decode-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const body = { kind: "decode", file_id: form.elements.file_id.value };
  const output = form.elements.output_name.value.trim();
  if (output) body.output_name = output;
  await startJob(body, "Decoding started");
});

$("#verify-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  await startJob(
    { kind: "verify", file_id: form.elements.file_id.value, video_id: form.elements.video_id.value },
    "Verification started",
  );
});

async function startJob(body, text) {
  if (!body.file_id) {
    message("Choose a file first.", true);
    return;
  }
  try {
    await api("POST", "/api/jobs", body);
    message(`${text}. See the job list.`);
    await refreshJobs();
  } catch (error) {
    message(error.message, true);
  }
}

// --- files ----------------------------------------------------------------------------------

async function refreshFiles() {
  state.files = await api("GET", "/api/files");
  const videos = state.files.filter((f) => f.kind === "video");
  fillSelect(encodeForm.elements.file_id, state.files);
  fillSelect(encodeForm.elements.carrier_id, videos, "none · plain cells");
  fillSelect($("#decode-form").elements.file_id, videos);
  fillSelect($("#verify-form").elements.file_id, state.files);
  fillSelect($("#verify-form").elements.video_id, videos);
  updateCarrierControls();
  estimate();

  const rows = $("#file-rows");
  rows.replaceChildren();
  for (const file of state.files) {
    const row = element("tr");
    row.append(element("td", file.name, "name"), element("td", size(file.size)));
    row.append(element("td", file.kind), element("td", file.origin));
    const actions = element("td");
    const download = element("a", "Download", "button secondary");
    download.href = `/api/files/${file.id}`;
    download.setAttribute("download", "");
    const remove = element("button", "Delete", "button secondary");
    remove.type = "button";
    remove.addEventListener("click", async () => {
      try {
        await api("DELETE", `/api/files/${file.id}`);
        await refreshFiles();
      } catch (error) {
        message(error.message, true);
      }
    });
    actions.append(download, remove);
    row.append(actions);
    rows.append(row);
  }
  $("#no-files").hidden = state.files.length > 0;
}

function uploadOne(file) {
  return new Promise((resolve) => {
    const request = new XMLHttpRequest();
    const bar = $("#upload-progress");
    bar.hidden = false;
    bar.value = 0;
    request.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable) bar.value = (100 * event.loaded) / event.total;
    });
    request.addEventListener("loadend", () => {
      bar.hidden = true;
      if (request.status === 201) {
        message(`Uploaded ${file.name}`);
      } else {
        let error = `upload failed (${request.status})`;
        try { error = JSON.parse(request.responseText).error || error; } catch { /* keep */ }
        message(`${file.name}: ${error}`, true);
      }
      resolve();
    });
    const data = new FormData();
    data.append("file", file, file.name);
    request.open("POST", "/api/files");
    request.send(data);
  });
}

async function upload(files) {
  for (const file of files) await uploadOne(file);
  await refreshFiles();
}

$("#file-input").addEventListener("change", (event) => {
  upload([...event.target.files]);
  event.target.value = "";
});
const drop = $("#drop");
drop.addEventListener("dragover", (event) => { event.preventDefault(); drop.classList.add("over"); });
drop.addEventListener("dragleave", () => drop.classList.remove("over"));
drop.addEventListener("drop", (event) => {
  event.preventDefault();
  drop.classList.remove("over");
  upload([...event.dataTransfer.files]);
});

// --- jobs -----------------------------------------------------------------------------------

function clock(totalSeconds) {
  const rounded = Math.max(0, Math.round(totalSeconds));
  const minutes = Math.floor(rounded / 60);
  const rest = String(rounded % 60).padStart(2, "0");
  return minutes >= 60
    ? `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}:${rest}`
    : `${minutes}:${rest}`;
}

function elapsed(job) {
  return job.elapsed_seconds === null ? "" : clock(job.elapsed_seconds);
}

// Status cell of a running job: phase, bar, percent and the estimated time left.
function runningStatus(job) {
  const cell = element("td");
  const phase = job.cancel_requested ? "cancelling…" : job.phase || "starting";
  if (job.total === null) {
    const what = job.done > 0 ? `${phase} · searching header (${job.done} frames)` : phase;
    cell.append(element("div", what, "status-running"));
    return cell;
  }
  const percent = Math.floor(100 * job.progress);
  cell.append(element("div", `${phase} · ${percent} % (${job.done} / ${job.total} frames)`));
  const bar = element("progress", undefined, "job-progress");
  bar.max = 1;
  bar.value = job.progress;
  cell.append(bar);
  let estimate = "estimating…";
  if (job.remaining_seconds !== null && job.elapsed_seconds >= 2) {
    const end = new Date(Date.now() + job.remaining_seconds * 1000);
    const at = end.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    estimate = `about ${clock(job.remaining_seconds)} left · done ≈ ${at}`;
  }
  cell.append(element("div", estimate, "hint"));
  return cell;
}

async function refreshJobs() {
  state.jobs = await api("GET", "/api/jobs");
  let newResults = false;
  const rows = $("#job-rows");
  rows.replaceChildren();
  for (const job of [...state.jobs].reverse()) {
    if ((job.status === "done" || job.status === "failed") && !state.finished.has(job.id)) {
      state.finished.add(job.id);
      newResults = true;
    }
    const row = element("tr");
    row.append(element("td", job.kind), element("td", job.label, "name"));
    const status = job.status === "running" ? runningStatus(job) : element("td", job.status, `status-${job.status}`);
    row.append(status, element("td", elapsed(job)));
    const result = element("td");
    if (job.status === "queued" || job.status === "running") {
      const cancel = element("button", "Cancel", "button secondary");
      cancel.type = "button";
      cancel.disabled = Boolean(job.cancel_requested);
      cancel.addEventListener("click", async () => {
        try {
          await api("POST", `/api/jobs/${job.id}/cancel`);
        } catch (error) {
          message(error.message, true); // e.g. the job ended just before the click
        }
        await refreshJobs();
      });
      result.append(cancel);
    } else if (job.status === "failed") result.append(element("span", job.error, "status-failed"));
    else if (job.kind === "verify" && job.status === "done") {
      result.append(element("span", job.matches ? "matches" : "does not match",
        job.matches ? "status-done" : "status-failed"));
    } else if (job.result_id) {
      const file = state.files.find((f) => f.id === job.result_id);
      const link = element("a", file ? `Download ${file.name}` : "Download", "button secondary");
      link.href = `/api/files/${job.result_id}`;
      link.setAttribute("download", "");
      result.append(link);
    }
    row.append(result);
    rows.append(row);
  }
  $("#no-jobs").hidden = state.jobs.length > 0;
  const open = state.jobs.filter((j) => j.status === "queued" || j.status === "running").length;
  $("#job-count").textContent = open ? `(${open})` : "";
  if (newResults) await refreshFiles();
}

// --- line art: a grid of cells with rays, drawn once ----------------------------------------

function drawArt() {
  const svgNs = "http://www.w3.org/2000/svg";
  const rays = document.querySelector(".art .rays");
  for (let i = 0; i < 72; i += 1) {
    const angle = (i / 72) * Math.PI * 2;
    const line = document.createElementNS(svgNs, "line");
    line.setAttribute("x1", 200 + Math.cos(angle) * 120);
    line.setAttribute("y1", 220 + Math.sin(angle) * 120);
    line.setAttribute("x2", 200 + Math.cos(angle) * 230);
    line.setAttribute("y2", 220 + Math.sin(angle) * 230);
    rays.append(line);
  }
  const cells = document.querySelector(".art .cells");
  let seed = 7;
  for (let row = 0; row < 12; row += 1) {
    for (let col = 0; col < 12; col += 1) {
      seed = (seed * 1103515245 + 12345) % 2147483648;
      const rect = document.createElementNS(svgNs, "rect");
      const border = row === 0 || col === 0 || row === 11 || col === 11;
      const on = border ? (row + col) % 2 === 0 : seed % 3 === 0;
      rect.setAttribute("x", 128 + col * 12);
      rect.setAttribute("y", 148 + row * 12);
      rect.setAttribute("width", 11);
      rect.setAttribute("height", 11);
      rect.setAttribute("class", on ? "on" : "off");
      cells.append(rect);
    }
  }
}

// --- start ----------------------------------------------------------------------------------

drawArt();
loadPresets()
  .then(refreshFiles)
  .then(refreshJobs)
  .catch((error) => message(error.message, true));
setInterval(() => refreshJobs().catch(() => {}), 1000);
