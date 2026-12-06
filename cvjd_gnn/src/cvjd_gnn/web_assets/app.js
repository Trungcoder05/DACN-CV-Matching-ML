"use strict";

const $ = (selector) => document.querySelector(selector);
const form = $("#cv-form");
const runSelect = $("#run-select");
const textInput = $("#cv-text");
const skillsInput = $("#cv-skills");
const analyzeButton = $("#analyze-button");
const exportButton = $("#export-button");
const formatter = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
let models = [];
let lastResult = null;
let busy = false;
const liveMode = () => $("#search-mode").value === "live";

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function errorMessage(message = "") {
  $("#form-error").textContent = message;
  $("#form-error").hidden = !message;
}

async function request(url, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 90000);
  try {
    const response = await fetch(url, { ...options, signal: controller.signal });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Yêu cầu chưa thực hiện được. Vui lòng thử lại.");
    return data;
  } catch (error) {
    if (error.name === "AbortError") throw new Error("Phân tích mất quá nhiều thời gian. Vui lòng thử lại với CV ngắn hơn.");
    if (error instanceof TypeError) throw new Error("Không kết nối được máy chủ. Hãy kiểm tra chương trình web đang chạy.");
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

function invalidate() {
  lastResult = null;
  exportButton.disabled = true;
  $("#results-content").hidden = true;
  $("#empty-state").hidden = false;
  $("#character-count").textContent = `${formatter.format(textInput.value.length)} ký tự`;
  errorMessage();
}

function selectTab(name, focus = false) {
  for (const item of ["text", "file"]) {
    const button = $(`#${item}-tab`);
    const active = item === name;
    button.classList.toggle("active", active);
    button.setAttribute("aria-selected", String(active));
    button.tabIndex = active ? 0 : -1;
    $(`#${item}-panel`).hidden = !active;
    if (active && focus) button.focus();
  }
}

for (const name of ["text", "file"]) {
  $(`#${name}-tab`).addEventListener("click", () => selectTab(name));
  $(`#${name}-tab`).addEventListener("keydown", (event) => {
    if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) {
      event.preventDefault();
      const next = event.key === "Home" ? "text" : event.key === "End" ? "file" : name === "text" ? "file" : "text";
      selectTab(next, true);
    }
  });
}

function updateModel() {
  const model = models.find((item) => item.id === runSelect.value);
  if (!model) return;
  $("#cv-count").textContent = formatter.format(model.cv_count);
  $("#job-count").textContent = formatter.format(model.job_count);
  const demo = model.dataset_kind === "synthetic_demo";
  $("#dataset-badge").textContent = demo ? "Dữ liệu demo" : model.has_weak_labels ? "Có nhãn tự động" : "Mô hình đã lưu";
  $("#dataset-badge").classList.toggle("real", !demo && !model.has_weak_labels);
  const notice = $("#dataset-notice");
  notice.hidden = false;
  notice.textContent = demo
    ? "Đang dùng dữ liệu giả lập. Kết quả chỉ để thử chương trình, chưa đánh giá độ phù hợp thực tế."
    : model.has_weak_labels
      ? "Mô hình có sử dụng nhãn tự động. Cần đối chiếu kết quả với đánh giá độc lập của con người."
      : "Kết quả dựa trên mô hình đã huấn luyện của nhóm và danh mục vị trí hiện có.";
  invalidate();
}

async function loadModels() {
  try {
    ({ models } = await request("/api/models"));
    runSelect.replaceChildren();
    if (!models.length) {
      runSelect.append(element("option", "", "Chưa có mô hình"));
      $("#dataset-badge").textContent = "Chưa sẵn sàng";
      $("#dataset-notice").hidden = false;
      $("#dataset-notice").textContent = "Chưa có GNN đã lưu. Bạn vẫn có thể đọc CV và đối chiếu tin đang tuyển theo kỹ năng.";
      analyzeButton.disabled = !liveMode();
      return;
    }
    for (const model of models) {
      const option = element("option", "", model.id);
      option.value = model.id;
      runSelect.append(option);
    }
    runSelect.disabled = false;
    analyzeButton.disabled = false;
    updateModel();
  } catch (error) {
    $("#dataset-badge").textContent = "Chưa kết nối";
    errorMessage(error.message);
  }
}

function setBusy(value) {
  busy = value;
  for (const control of form.elements) control.disabled = value;
  runSelect.disabled = value || !models.length;
  analyzeButton.disabled = value || (!liveMode() && !models.length);
  exportButton.disabled = value || !lastResult;
  $("#analyze-label").textContent = value ? "Đang phân tích…" : "Phân tích CV";
  $(".spinner").hidden = !value;
  $("#loading-state").hidden = !value;
  $(".results-panel").setAttribute("aria-busy", String(value));
}

function tags(container, values, missing = false) {
  container.replaceChildren();
  for (const value of values) container.append(element("span", missing ? "tag missing" : "tag", value));
}

function skillList(value) {
  return (value || "").split(";").map((part) => part.trim()).filter(Boolean);
}

function renderResult(result) {
  lastResult = result;
  $("#empty-state").hidden = true;
  $("#results-content").hidden = false;
  const recognized = result.recognized_skills;
  $("#skill-count").textContent = String(recognized.length);
  tags($("#recognized-skills"), recognized.length ? recognized : ["Chưa nhận diện được kỹ năng"]);
  const unknown = result.unknown_graph_skills;
  $("#unknown-skills").hidden = !unknown.length;
  $("#unknown-skills").textContent = unknown.length ? `Kỹ năng chưa có trong danh mục của GNN: ${unknown.join(", ")}. Hệ thống vẫn dùng chúng để đối chiếu kỹ năng với tin tuyển dụng.` : "";
  const live = result.mode === "live";
  const warnings = result.warnings || result.training_warnings || [];
  $("#result-warnings").replaceChildren(...warnings.map(w => element("p", "", w)));
  $("#result-warnings").hidden = !warnings.length;
  const profileBox = $("#profile-results");
  profileBox.replaceChildren();
  profileBox.hidden = !result.profile;
  if (result.profile) {
    profileBox.append(element("h3", "", "Nội dung nhận diện trong CV"), element("p", "field-hint", result.profile.method));
    for (const section of result.profile.sections) {
      const detail = element("details");
      detail.append(element("summary", "", `${section.name}: ${section.found ? "có dấu hiệu" : "chưa nhận diện"}`));
      detail.append(element("p", "", section.evidence || "Hãy kiểm tra lại nội dung đã đọc."));
      profileBox.append(detail);
    }
    for (const suggestion of result.profile.suggestions) profileBox.append(element("p", "profile-tip", suggestion));
  }
  const retrieved = result.feed?.fetched_at ? new Date(result.feed.fetched_at).toLocaleString("vi-VN") : "chưa cập nhật được";
  $("#result-summary").textContent = live
    ? `${result.ranked_jobs.length}/${result.total_candidates} tin sau lọc · Xếp theo ${result.sort_by === "gnn" ? "GNN thử nghiệm" : "kỹ năng trùng"} · Tải lúc ${retrieved}${result.feed.stale ? " · DỮ LIỆU CŨ / NGUỒN LỖI" : ""}`
    : `${result.ranked_jobs.length} vị trí · Sắp xếp theo điểm của mô hình`;
  $(".score-note").textContent = result.note;
  const container = $("#job-results");
  container.replaceChildren();
  result.ranked_jobs.forEach((job, index) => {
    const card = element("article", "job-card");
    const top = element("div", "job-top");
    const info = element("div", "job-info");
    info.append(element("h3", "", job.jd_title || job.jd_id), element("span", "job-id", live ? `${job.company} · ${job.location}${job.remote ? " · Remote (xem điều kiện)" : ""}` : `Vị trí · ${job.jd_id}`));
    const label = { high: "Dự đoán: Cao", medium: "Dự đoán: Trung bình", low: "Dự đoán: Thấp" }[job.predicted_label] || "Chưa xác định";
    const level = ["high", "medium", "low"].includes(job.predicted_label) ? job.predicted_label : "low";
    top.append(info);
    if (!live) top.append(element("span", `level-badge ${level}`, label));
    else if (job.gnn_score != null) top.append(element("span", "level-badge", `GNN thử nghiệm: ${formatter.format(job.gnn_score)}/100`));
    const score = element("div", "score-row");
    const meter = element("meter");
    meter.min = 0;
    meter.max = 100;
    const scoreValue = live ? job.skill_coverage : job.ranking_score;
    meter.value = Math.max(0, Math.min(100, Number(scoreValue || 0)));
    meter.setAttribute("aria-label", live ? "Tỷ lệ kỹ năng trong tin được nhắc trong CV" : "Điểm xếp hạng");
    const scoreText = element("span", "score-value", scoreValue == null ? "Chưa rõ" : formatter.format(scoreValue));
    scoreText.append(element("small", "", live ? "% kỹ năng" : "/100"));
    score.append(meter, scoreText);
    card.append(top, score, element("div", "skill-label", "KỸ NĂNG TRÙNG KHỚP"));
    const matched = skillList(job.matched_skills);
    const matches = element("div", "tags");
    if (matched.length) tags(matches, matched);
    else matches.append(element("p", "no-skills", "Chưa tìm thấy kỹ năng trùng trong danh sách."));
    card.append(matches);
    const missing = skillList(job.missing_skills);
    const details = element("details");
    details.append(element("summary", "", missing.length ? `${missing.length} kỹ năng trong tin chưa thấy ở CV` : "Xem đối chiếu kỹ năng"));
    const gaps = element("div", "tags");
    tags(gaps, missing.length ? missing : ["Không có kỹ năng thiếu trong danh sách"], missing.length > 0);
    details.append(gaps);
    card.append(details);
    if (live) {
      const description = element("details");
      description.append(element("summary", "", "Nội dung tin tuyển dụng"), element("p", "job-description", job.jd_text));
      card.append(description);
      const date = job.posted_at ? new Date(job.posted_at).toLocaleDateString("vi-VN") : "không có ngày";
      card.append(element("p", "field-hint", `Nguồn: ${job.source} · Đăng: ${date}`));
      const link = element("a", "apply-link", "Xem tin gốc / ứng tuyển");
      if (job.apply_url?.startsWith("https://")) {
        link.href = job.apply_url; link.target = "_blank"; link.rel = "noopener noreferrer";
        card.append(link);
      }
    }
    container.append(card);
  });
  if (live && !result.ranked_jobs.length) container.append(element("p", "empty-message", "Chưa có tin phù hợp với bộ lọc trong nguồn hiện tại. Thử bỏ lọc cấp độ hoặc đổi khu vực; đây không phải kết luận rằng bạn không có cơ hội."));
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy || (!liveMode() && !models.length)) return;
  if (!textInput.value.trim()) {
    errorMessage("Bạn hãy nhập nội dung CV hoặc chọn “Dùng CV mẫu” để thử.");
    selectTab("text");
    textInput.focus();
    return;
  }
  invalidate();
  $("#empty-state").hidden = true;
  const payload = { run_id: runSelect.value, cv_text: textInput.value, top_k: Number($("#top-k").value) };
  if (liveMode()) Object.assign(payload, {market: $("#market").value, entry_only: $("#entry-only").checked, keywords: $("#keywords").value, sort_by: $("#sort-by").value});
  if (skillsInput.value.trim()) payload.cv_skills = skillsInput.value.split(/[,;\n]+/).map((part) => part.trim()).filter(Boolean);
  setBusy(true);
  try {
    const result = await request(liveMode() ? "/api/opportunities" : "/api/predict", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    renderResult(result);
    if (matchMedia("(max-width: 760px)").matches) $(".results-panel").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    errorMessage(error.message);
    $("#empty-state").hidden = false;
  } finally {
    setBusy(false);
  }
});

$("#sample-button").addEventListener("click", async () => {
  try {
    const sample = await request("/api/sample");
    textInput.value = sample.cv_text;
    skillsInput.value = sample.cv_skills.join(", ");
    $("#file-status").hidden = true;
    $("#cv-file").value = "";
    invalidate();
    textInput.focus();
  } catch (error) { errorMessage(error.message); }
});

async function loadFile(file) {
  if (!file || busy) return;
  invalidate();
  setBusy(true);
  $("#analyze-label").textContent = "Đang đọc tệp…";
  try {
    if (file.size > 8388608) throw new Error("Tệp vượt quá 8 MB.");
    const extension = file.name.split(".").pop().toLowerCase();
    if (!["txt", "json", "pdf", "docx", "png", "jpg", "jpeg"].includes(extension)) throw new Error("Hãy chọn PDF, DOCX, PNG, JPG, TXT hoặc JSON.");
    const encoded = await new Promise((resolve, reject) => {
      const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(",")[1]);
      reader.onerror = () => reject(new Error("Không đọc được tệp.")); reader.readAsDataURL(file);
    });
    const record = await request("/api/extract", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({filename: file.name, content_base64: encoded})});
    if (!record || typeof record.cv_text !== "string" || !record.cv_text.trim()) throw new Error("Tệp cần chứa nội dung CV. JSON phải có trường cv_text là văn bản.");
    if (record.cv_text.length > 100000) throw new Error("Nội dung CV vượt quá 100.000 ký tự.");
    const supplied = record.cv_skills;
    if (supplied != null && typeof supplied !== "string" && !(Array.isArray(supplied) && supplied.every((item) => typeof item === "string"))) throw new Error("cv_skills phải là danh sách kỹ năng hoặc chuỗi văn bản.");
    textInput.value = record.cv_text;
    skillsInput.value = Array.isArray(supplied) ? supplied.join(", ") : supplied || "";
    $("#file-status").textContent = `Đã đọc ${file.name} · ${record.method}. ${(record.warnings || []).join(" ")} Hãy kiểm tra nội dung bên dưới.`;
    $("#file-status").hidden = false;
    selectTab("text");
    invalidate();
  } catch (error) { errorMessage(error.message); }
  finally { setBusy(false); }
}

$("#cv-file").addEventListener("change", (event) => loadFile(event.target.files[0]));
const dropZone = $("#drop-zone");
for (const eventName of ["dragenter", "dragover"]) dropZone.addEventListener(eventName, (event) => {
  event.preventDefault();
  if (!busy) dropZone.classList.add("dragging");
});
for (const eventName of ["dragleave", "drop"]) dropZone.addEventListener(eventName, (event) => {
  event.preventDefault();
  dropZone.classList.remove("dragging");
  if (eventName === "drop") loadFile(event.dataTransfer.files[0]);
});

exportButton.addEventListener("click", () => {
  if (!lastResult) return;
  const fields = ["jd_id", "jd_title", "company", "location", "source", "apply_url", "posted_at", "skill_coverage", "gnn_score", "ranking_score", "predicted_label", "matched_skills", "missing_skills"];
  function cell(value) {
    let text = String(value ?? "");
    if (/^[\s]*[=+\-@]/.test(text)) text = `'${text}`;
    return `"${text.replaceAll('"', '""')}"`;
  }
  const csv = "\uFEFF" + [fields.map(cell).join(","), ...lastResult.ranked_jobs.map((job) => fields.map((field) => cell(job[field])).join(","))].join("\r\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" }));
  const link = element("a");
  link.href = url;
  link.download = "cvmatch-ket-qua.csv";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

textInput.addEventListener("input", invalidate);
skillsInput.addEventListener("input", invalidate);
$("#top-k").addEventListener("change", invalidate);
runSelect.addEventListener("change", updateModel);
$("#search-mode").addEventListener("change", () => { $("#live-options").hidden = !liveMode(); invalidate(); setBusy(false); });
for (const name of ["market", "entry-only", "keywords", "sort-by"]) $(`#${name}`).addEventListener("input", invalidate);
textInput.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") { event.preventDefault(); form.requestSubmit(); }
});
const help = $("#help-dialog");
$("#help-button").addEventListener("click", () => help.showModal());
$("#close-help").addEventListener("click", () => help.close());
$("#help-done").addEventListener("click", () => { help.close(); textInput.focus(); });
help.addEventListener("click", (event) => {
  const rect = help.getBoundingClientRect();
  if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) help.close();
});

loadModels();
