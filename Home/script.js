const API_URL = "http://127.0.0.1:8000";
const RESULTS_PAGE = "results.html";
const MAX_SIZE = 20 * 1024 * 1024;

const $ = id => document.getElementById(id);
const dropZone = $("dropZone"), fileInput = $("fileInput"), cameraInput = $("cameraInput");
const browseButton = $("browseButton"), fileStatus = $("fileStatus"), fileName = $("fileName"), fileSize = $("fileSize");
const removeFile = $("removeFile"), analyzeButton = $("analyzeButton"), agree = $("agree");
const processingSection = $("processingSection"), processingTitle = $("processingTitle"), processingStatus = $("processingStatus");
const progressFill = $("progressFill"), progressPercent = $("progressPercent"), toast = $("toast");

let selectedFile = null;
let isProcessing = false;
let allowNavigation = false;
let timers = [];
let redirectTimer = null;

function toastMessage(message, error = false) {
  toast.textContent = message;
  toast.classList.toggle("error", error);
  toast.classList.add("show");
  clearTimeout(toastMessage.timer);
  toastMessage.timer = setTimeout(() => toast.classList.remove("show"), 3500);
}

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function selectFile(file) {
  if (!file) return;
  const isPDF = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
  const isImage = ["image/jpeg", "image/png", "image/webp"].includes(file.type);
  if (!isPDF && !isImage) return toastMessage("Please choose a PDF, JPG, PNG or WEBP file.", true);
  if (file.size > MAX_SIZE) return toastMessage("File must be smaller than 20 MB.", true);

  selectedFile = file;
  fileName.textContent = file.name;
  fileSize.textContent = formatSize(file.size);
  $("fileIcon").textContent = isPDF ? "📄" : "🖼";
  fileStatus.classList.add("show");
  analyzeButton.disabled = !agree.checked;
  toastMessage("Contract selected successfully.");
}

browseButton.addEventListener("click", e => { e.preventDefault(); fileInput.click(); });
fileInput.addEventListener("change", e => selectFile(e.target.files[0]));
cameraInput.addEventListener("change", e => selectFile(e.target.files[0]));
agree.addEventListener("change", () => { analyzeButton.disabled = !selectedFile || !agree.checked || isProcessing; });

["dragover", "dragenter"].forEach(type => dropZone.addEventListener(type, e => { e.preventDefault(); dropZone.classList.add("dragover"); }));
["dragleave", "drop"].forEach(type => dropZone.addEventListener(type, e => { e.preventDefault(); dropZone.classList.remove("dragover"); }));
dropZone.addEventListener("drop", e => selectFile(e.dataTransfer.files[0]));
dropZone.addEventListener("dblclick", () => cameraInput.click());
dropZone.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); } });

removeFile.addEventListener("click", () => {
  if (isProcessing) return;
  selectedFile = null;
  fileInput.value = "";
  cameraInput.value = "";
  fileStatus.classList.remove("show");
  analyzeButton.disabled = true;
});

function clearTimers() { timers.forEach(clearTimeout); timers = []; }
function progress(value, message) {
  const v = Math.max(0, Math.min(100, value));
  progressFill.style.width = `${v}%`;
  progressPercent.textContent = `${Math.round(v)}%`;
  if (message) processingStatus.textContent = message;
}
function setStep(active) {
  document.querySelectorAll(".processing-step").forEach((el, i) => {
    el.classList.toggle("active", i === active);
    el.classList.toggle("completed", i < active);
  });
}
function showProcessing() {
  clearTimers(); clearTimeout(redirectTimer);
  processingSection.className = "processing-section glass show";
  processingSection.setAttribute("aria-hidden", "false");
  processingTitle.textContent = "Analyzing Your Contract";
  setStep(0); progress(8, "Reading your contract...");

  const stages = [
    [5000, 28, 1, "Extracting important text with OCR..."],
    [15000, 55, 2, "Understanding contract clauses..."],
    [30000, 80, 3, "Analyzing risks with Pramaan AI..."],
    [50000, 91, 3, "Preparing your contract intelligence..."]
  ];
  stages.forEach(([delay, value, step, message]) => timers.push(setTimeout(() => {
    if (!isProcessing) return;
    setStep(step); progress(value, message);
  }, delay)));
}

function showSuccess() {
  clearTimers();
  processingSection.classList.remove("error");
  processingSection.classList.add("show", "success");
  processingTitle.textContent = "Analysis Complete";
  setStep(3); progress(100, "Your contract intelligence is ready.");
  redirectTimer = setTimeout(() => {
    allowNavigation = true;
    window.location.assign(RESULTS_PAGE);
  }, 3000);
}

function showError(message) {
  clearTimers(); clearTimeout(redirectTimer);
  processingSection.classList.remove("success");
  processingSection.classList.add("show", "error");
  processingTitle.textContent = "Analysis Failed";
  progress(0, message);
  document.querySelectorAll(".processing-step").forEach(x => x.classList.remove("active", "completed"));
  isProcessing = false;
  analyzeButton.disabled = !selectedFile || !agree.checked;
  analyzeButton.innerHTML = "Analyze Contract with AI <span>→</span>";
}

async function analyzeContract(e) {
  if (e) { e.preventDefault(); e.stopPropagation(); }
  if (isProcessing) return;
  if (!selectedFile) return toastMessage("Please select a contract first.", true);
  if (!agree.checked) return toastMessage("Please accept the legal notice first.", true);

  const isPDF = selectedFile.type === "application/pdf" || selectedFile.name.toLowerCase().endsWith(".pdf");
  if (!isPDF) return toastMessage("PDF processing is currently active. JPG/PNG support is kept for the next phase.", true);

  isProcessing = true;
  allowNavigation = false;
  analyzeButton.disabled = true;
  analyzeButton.textContent = "Processing...";
  showProcessing();

  // Persist a frontend processing marker so diagnostics can distinguish a reload from normal navigation.
  sessionStorage.setItem("pramaanProcessing", "true");
  sessionStorage.setItem("pramaanPendingFile", selectedFile.name);
  console.log("[PRAMAAN] UPLOAD START", selectedFile.name);

  const formData = new FormData();
  formData.append("file", selectedFile);

  try {
    console.log("[PRAMAAN] FETCH START");
    const response = await fetch(`${API_URL}/upload`, { method: "POST", body: formData, cache: "no-store" });
    console.log("[PRAMAAN] FETCH RESPONSE", response.status);
    const data = await response.json();
    console.log("[PRAMAAN] RESPONSE JSON PARSED", data);

    if (!response.ok || !data.success || !data.analysis) {
      throw new Error(data.detail || data.message || "No contract analysis was returned.");
    }

    localStorage.setItem("pramaanGeminiResult", JSON.stringify(data.analysis));
    localStorage.setItem("pramaanContractName", data.filename || selectedFile.name);
    if (data.text_file) localStorage.setItem("pramaanTextFile", data.text_file);
    sessionStorage.removeItem("pramaanProcessing");
    sessionStorage.removeItem("pramaanPendingFile");

    console.log("[PRAMAAN] LOCALSTORAGE SAVED");
    showSuccess();
  } catch (error) {
    console.error("[PRAMAAN] UPLOAD ERROR", error);
    showError(error.message || "Unable to process this contract.");
    toastMessage(error.message || "Unable to process this contract.", true);
  }
}

analyzeButton.addEventListener("click", analyzeContract);
analyzeButton.addEventListener("pointerdown", e => e.stopPropagation());

// Critical diagnostic/guard: if a dev server tries to reload the page while OCR is writing files,
// prevent the unload. Normal navigation to results is explicitly allowed above.
window.addEventListener("beforeunload", e => {
  if (isProcessing && !allowNavigation) {
    console.warn("[PRAMAAN] BLOCKED UNEXPECTED PAGE UNLOAD WHILE PROCESSING");
    e.preventDefault();
    e.returnValue = "";
  }
});
window.addEventListener("pagehide", () => console.log("[PRAMAAN] PAGEHIDE", { isProcessing, allowNavigation }));
window.addEventListener("pageshow", () => console.log("[PRAMAAN] PAGESHOW"));

// Scroll reveal.
const observer = new IntersectionObserver(entries => entries.forEach(entry => {
  if (entry.isIntersecting) entry.target.classList.add("visible");
}), { threshold: .12 });
document.querySelectorAll(".reveal").forEach(el => observer.observe(el));

console.log("[PRAMAAN] ACTIVE FRONTEND BUILD: 2026-09-17");
