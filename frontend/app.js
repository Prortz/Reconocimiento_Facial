// Smart Access Control Frontend Client App
const API_BASE = "";

// DOM Elements
const video = document.getElementById("video");
const canvasOverlay = document.getElementById("canvas-overlay");
const ctxOverlay = canvasOverlay.getContext("2d");
const toggleCamBtn = document.getElementById("toggle-cam-btn");
const unlockBtn = document.getElementById("unlock-btn");
const doorStatusPill = document.getElementById("door-status-pill");
const doorStatusText = document.getElementById("door-status-text");

// Glow Overlay
const accessLightOverlay = document.getElementById("access-light-overlay");
const recognizedUserName = document.getElementById("recognized-user-name");

// Keypad
const pinInput = document.getElementById("pin-input");
const keyButtons = document.querySelectorAll(".key-btn");
const clearPinBtn = document.getElementById("clear-pin-btn");
const submitPinBtn = document.getElementById("submit-pin-btn");

// Tabs
const tabButtons = document.querySelectorAll(".tab-btn");
const tabPanes = document.querySelectorAll(".tab-pane");

// Modals
const registerModal = document.getElementById("register-modal");
const passcodeModal = document.getElementById("passcode-modal");
const editUserModal = document.getElementById("edit-user-modal");
const openRegisterModalBtn = document.getElementById("open-register-modal-btn");
const openPasscodeModalBtn = document.getElementById("open-passcode-modal-btn");
const closeModalButtons = document.querySelectorAll(".close-modal-btn");

// Registration Form Elements
const registerForm = document.getElementById("register-form");
const captureRegPhotoBtn = document.getElementById("capture-reg-photo-btn");
const regSnapshotCanvas = document.getElementById("register-snapshot-canvas");
const regSnapshotLiveBadge = document.getElementById("snapshot-live-badge");

// Edit User Form Elements
const editUserForm = document.getElementById("edit-user-form");
const editUserIdInput = document.getElementById("edit-user-id");
const editUserNameInput = document.getElementById("edit-user-name");
const editUserRoleInput = document.getElementById("edit-user-role");
const captureEditPhotoBtn = document.getElementById("capture-edit-photo-btn");
const editSnapshotCanvas = document.getElementById("edit-snapshot-canvas");
const editSnapshotLiveBadge = document.getElementById("edit-snapshot-live-badge");

// Logs Filter Elements
const logFilterEvent = document.getElementById("log-filter-event");
const logSearchName = document.getElementById("log-search-name");
const cleanupLogsBtn = document.getElementById("cleanup-logs-btn");

// AI Chat
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const chatMessages = document.getElementById("chat-messages");
const chatChips = document.querySelectorAll(".chat-chip");

// Application State
let isCameraActive = false;
let mediaStream = null;
let recognitionInterval = null;
let currentRegisterSnapshotBase64 = null;
let currentEditSnapshotBase64 = null;
let isRegisterSnapshotCaptured = false;
let isEditSnapshotCaptured = false;
let currentEnteredPin = "";
let modalStreamInterval = null;

// Initialize Camera with mobile constraint fallbacks
async function startCamera() {
    toggleCamBtn.disabled = true;
    toggleCamBtn.textContent = "⏳ Iniciando...";
    try {
        const constraints = {
            video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
            audio: false
        };
        try {
            mediaStream = await navigator.mediaDevices.getUserMedia(constraints);
        } catch (e) {
            mediaStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
        }
        video.srcObject = mediaStream;
        isCameraActive = true;
        toggleCamBtn.textContent = "⏹️ Detener";

        // Resize overlay canvas to match video
        video.onloadedmetadata = () => {
            canvasOverlay.width = video.videoWidth || 640;
            canvasOverlay.height = video.videoHeight || 480;
        };

        // Start frame capture loop (every 600ms)
        if (recognitionInterval) clearInterval(recognitionInterval);
        recognitionInterval = setInterval(processFrame, 600);
    } catch (err) {
        console.error("Camera access error:", err);
        isCameraActive = false;
        toggleCamBtn.textContent = "▶️ Iniciar Cámara";
        // Mostrar error en el area de video en lugar de un alert bloqueante
        const videoContainer = video.parentElement;
        let errMsg = videoContainer.querySelector('.camera-error-msg');
        if (!errMsg) {
            errMsg = document.createElement('div');
            errMsg.className = 'camera-error-msg';
            errMsg.style.cssText = 'position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);color:#ef4444;text-align:center;padding:1rem;font-size:0.9rem;';
            videoContainer.style.position = 'relative';
            videoContainer.appendChild(errMsg);
        }
        errMsg.innerHTML = '⚠️ No se pudo acceder a la cámara.<br><small>Verifica los permisos del navegador.</small>';
        setTimeout(() => { if (errMsg) errMsg.remove(); }, 5000);
    } finally {
        toggleCamBtn.disabled = false;
    }
}

function stopCamera() {
    if (mediaStream) {
        mediaStream.getTracks().forEach(track => track.stop());
        video.srcObject = null;
    }
    if (recognitionInterval) {
        clearInterval(recognitionInterval);
    }
    isCameraActive = false;
    toggleCamBtn.textContent = "▶️ Iniciar Cámara";
    ctxOverlay.clearRect(0, 0, canvasOverlay.width, canvasOverlay.height);
}

toggleCamBtn.addEventListener("click", () => {
    if (isCameraActive) stopCamera();
    else startCamera();
});

// Process Frame & Send to API
async function processFrame() {
    if (!isCameraActive || video.paused || video.ended) return;

    // Capture frame to offscreen canvas
    const offCanvas = document.createElement("canvas");
    offCanvas.width = video.videoWidth || 640;
    offCanvas.height = video.videoHeight || 480;
    const offCtx = offCanvas.getContext("2d");
    offCtx.drawImage(video, 0, 0, offCanvas.width, offCanvas.height);

    const frameBase64 = offCanvas.toDataURL("image/jpeg", 0.7);

    try {
        const response = await fetch(`${API_BASE}/api/recognize`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ image: frameBase64 })
        });
        const data = await response.json();

        // Draw Bounding Boxes
        drawOverlay(data.faces || []);

        // Door Unlocked Trigger Event
        if (data.door_unlocked) {
            triggerGreenLightAlert(data.recognized_name || "Acceso Concedido");
            refreshLogs();
        }

        updateDoorStatusPill(data.lock_status);
    } catch (err) {
        console.error("Recognition API error:", err);
    }
}

// Draw Face Bounding Boxes
function drawOverlay(faces) {
    ctxOverlay.clearRect(0, 0, canvasOverlay.width, canvasOverlay.height);

    faces.forEach(face => {
        const { x, y, w, h } = face.box;
        const color = face.status === "AUTHORIZED" ? "#10b981" : "#ef4444";

        // Draw Box
        ctxOverlay.strokeStyle = color;
        ctxOverlay.lineWidth = 3;
        ctxOverlay.strokeRect(x, y, w, h);

        // Draw Name Badge
        ctxOverlay.fillStyle = color;
        const labelText = `${face.name} (${face.confidence}%)`;
        ctxOverlay.font = "bold 14px Outfit, sans-serif";
        const textWidth = ctxOverlay.measureText(labelText).width;

        ctxOverlay.fillRect(x, y - 24, textWidth + 12, 24);
        ctxOverlay.fillStyle = "#ffffff";
        ctxOverlay.fillText(labelText, x + 6, y - 7);
    });
}

// Trigger Green Glow Overlay
function triggerGreenLightAlert(name) {
    recognizedUserName.textContent = name;
    accessLightOverlay.classList.remove("hidden");

    // Play Audio Tone
    try {
        const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(587.33, audioCtx.currentTime); // D5
        osc.frequency.setValueAtTime(880, audioCtx.currentTime + 0.15); // A5
        gain.gain.setValueAtTime(0.15, audioCtx.currentTime);
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start();
        osc.stop(audioCtx.currentTime + 0.4);
    } catch (e) { }

    setTimeout(() => {
        accessLightOverlay.classList.add("hidden");
    }, 4000);
}

// Door Lock Pill Update
function updateDoorStatusPill(status) {
    if (status === "UNLOCKED") {
        doorStatusPill.className = "status-pill unlocked";
        doorStatusText.textContent = "🔓 PUERTA ABIERTA";
    } else {
        doorStatusPill.className = "status-pill locked";
        doorStatusText.textContent = "🔒 PUERTA BLOQUEADA";
    }
}

// Manual Unlock Button
unlockBtn.addEventListener("click", async () => {
    try {
        const res = await fetch(`${API_BASE}/api/hardware/unlock`, { method: "POST" });
        const data = await res.json();
        triggerGreenLightAlert("Apertura Manual");
        refreshLogs();
    } catch (err) {
        alert("Error al intentar abrir la puerta");
    }
});

// Digital PIN Keypad Handler
keyButtons.forEach(btn => {
    btn.addEventListener("click", () => {
        const key = btn.dataset.key;
        if (!key) return;

        if (key === "C") {
            currentEnteredPin = "";
        } else if (key === "OK") {
            submitPinCode();
            return;
        } else {
            if (currentEnteredPin.length < 6) {
                currentEnteredPin += key;
            }
        }
        pinInput.value = currentEnteredPin;
    });
});

clearPinBtn.addEventListener("click", () => {
    currentEnteredPin = "";
    pinInput.value = "";
});

submitPinBtn.addEventListener("click", submitPinCode);

async function submitPinCode() {
    if (!currentEnteredPin) return;

    try {
        const res = await fetch(`${API_BASE}/api/verify-pin`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ pin: currentEnteredPin })
        });
        const data = await res.json();

        if (res.ok) {
            triggerGreenLightAlert(`Visita: ${data.guest_name}`);
            currentEnteredPin = "";
            pinInput.value = "";
            refreshLogs();
        } else {
            alert(`⛔ ${data.detail || 'PIN Incorrecto'}`);
        }
    } catch (err) {
        alert("Error al verificar código PIN");
    }
}

// Tabs Navigation
tabButtons.forEach(btn => {
    btn.addEventListener("click", () => {
        tabButtons.forEach(b => b.classList.remove("active"));
        tabPanes.forEach(p => p.classList.remove("active"));

        btn.classList.add("active");
        document.getElementById(btn.dataset.tab).classList.add("active");

        if (btn.dataset.tab === "logs-tab") refreshLogs();
        if (btn.dataset.tab === "users-tab") refreshUsers();
        if (btn.dataset.tab === "pins-tab") refreshPasscodes();
    });
});

// Modal Live Camera Stream Manager
function startModalLiveStream(targetCanvas, badge, btn) {
    if (modalStreamInterval) clearInterval(modalStreamInterval);

    if (badge) {
        badge.textContent = "🔴 EN VIVO";
        badge.classList.remove("captured");
    }

    if (btn) {
        btn.textContent = "📷 Capturar Foto";
        btn.className = "btn btn-secondary btn-block";
    }

    modalStreamInterval = setInterval(() => {
        if (isCameraActive && video && video.readyState >= 2 && video.videoWidth > 0 && targetCanvas) {
            targetCanvas.width = 320;
            targetCanvas.height = 240;
            const ctx = targetCanvas.getContext("2d");
            ctx.drawImage(video, 0, 0, 320, 240);
        }
    }, 33);
}

function stopModalLiveStream() {
    if (modalStreamInterval) {
        clearInterval(modalStreamInterval);
        modalStreamInterval = null;
    }
}

// Modals Management
openRegisterModalBtn.addEventListener("click", () => {
    registerModal.classList.remove("hidden");
    isRegisterSnapshotCaptured = false;
    currentRegisterSnapshotBase64 = null;
    startModalLiveStream(regSnapshotCanvas, regSnapshotLiveBadge, captureRegPhotoBtn);
});

openPasscodeModalBtn.addEventListener("click", () => passcodeModal.classList.remove("hidden"));

closeModalButtons.forEach(b => b.addEventListener("click", () => {
    registerModal.classList.add("hidden");
    passcodeModal.classList.add("hidden");
    if (editUserModal) editUserModal.classList.add("hidden");
    stopModalLiveStream();
}));

// Capture / Retake Photo for Resident Registration
captureRegPhotoBtn.addEventListener("click", () => {
    if (!isCameraActive) {
        alert("Inicie la cámara primero.");
        return;
    }

    if (!isRegisterSnapshotCaptured) {
        stopModalLiveStream();
        currentRegisterSnapshotBase64 = regSnapshotCanvas.toDataURL("image/jpeg", 0.9);
        isRegisterSnapshotCaptured = true;

        if (regSnapshotLiveBadge) {
            regSnapshotLiveBadge.textContent = "✅ FOTO CAPTURADA";
            regSnapshotLiveBadge.classList.add("captured");
        }
        captureRegPhotoBtn.textContent = "🔄 Tomar Otra Foto";
        captureRegPhotoBtn.className = "btn btn-emerald btn-block";
    } else {
        isRegisterSnapshotCaptured = false;
        currentRegisterSnapshotBase64 = null;
        startModalLiveStream(regSnapshotCanvas, regSnapshotLiveBadge, captureRegPhotoBtn);
    }
});

// Save Resident Registration Form
registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = document.getElementById("reg-name").value;
    const role = document.getElementById("reg-role").value;

    if (!currentRegisterSnapshotBase64) {
        alert("Por favor captura la foto de rostro primero.");
        return;
    }

    const formData = new FormData();
    formData.append("name", name);
    formData.append("role", role);
    formData.append("image", currentRegisterSnapshotBase64);

    try {
        const res = await fetch(`${API_BASE}/api/register-face`, {
            method: "POST",
            body: formData
        });
        if (res.ok) {
            alert(`✅ Residente ${name} registrado con éxito.`);
            registerModal.classList.add("hidden");
            registerForm.reset();
            currentRegisterSnapshotBase64 = null;
            stopModalLiveStream();
            refreshUsers();
        } else {
            alert("Error al registrar rostro.");
        }
    } catch (err) {
        alert("Error de conexión al registrar.");
    }
});

// Edit User Functions
function openEditUserModal(id, name, role) {
    editUserIdInput.value = id;
    editUserNameInput.value = name;
    editUserRoleInput.value = role;
    currentEditSnapshotBase64 = null;
    isEditSnapshotCaptured = false;
    editUserModal.classList.remove("hidden");
    startModalLiveStream(editSnapshotCanvas, editSnapshotLiveBadge, captureEditPhotoBtn);
}

if (captureEditPhotoBtn) {
    captureEditPhotoBtn.addEventListener("click", () => {
        if (!isCameraActive) {
            alert("Inicie la cámara primero.");
            return;
        }

        if (!isEditSnapshotCaptured) {
            stopModalLiveStream();
            currentEditSnapshotBase64 = editSnapshotCanvas.toDataURL("image/jpeg", 0.9);
            isEditSnapshotCaptured = true;

            if (editSnapshotLiveBadge) {
                editSnapshotLiveBadge.textContent = "✅ FOTO CAPTURADA";
                editSnapshotLiveBadge.classList.add("captured");
            }
            captureEditPhotoBtn.textContent = "🔄 Tomar Otra Foto";
            captureEditPhotoBtn.className = "btn btn-emerald btn-block";
        } else {
            isEditSnapshotCaptured = false;
            currentEditSnapshotBase64 = null;
            startModalLiveStream(editSnapshotCanvas, editSnapshotLiveBadge, captureEditPhotoBtn);
        }
    });
}

if (editUserForm) {
    editUserForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const id = editUserIdInput.value;
        const name = editUserNameInput.value;
        const role = editUserRoleInput.value;

        const payload = { name, role };
        if (currentEditSnapshotBase64) {
            payload.image = currentEditSnapshotBase64;
        }

        try {
            const res = await fetch(`${API_BASE}/api/users/${id}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            if (res.ok) {
                alert(`✅ Residente ${name} actualizado con éxito.`);
                editUserModal.classList.add("hidden");
                stopModalLiveStream();
                refreshUsers();
            } else {
                alert("Error al actualizar residente.");
            }
        } catch (err) {
            alert("Error de conexión al actualizar.");
        }
    });
}

// Save Passcode Form
passcodeForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const guest_name = document.getElementById("guest-name").value;
    const hours = parseFloat(document.getElementById("guest-hours").value);

    try {
        const res = await fetch(`${API_BASE}/api/passcodes`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ guest_name, duration_hours: hours })
        });
        const data = await res.json();
        if (res.ok) {
            alert(`🎟️ Clave generada para ${data.guest_name}:\nPIN: ${data.pin_code}`);
            passcodeModal.classList.add("hidden");
            passcodeForm.reset();
            refreshPasscodes();
        }
    } catch (err) {
        alert("Error al crear clave de visita.");
    }
});

// AI Assistant Chat Form
async function sendChatMessage(msg) {
    if (!msg) return;
    appendChatMessage("user", msg);
    if (chatInput) chatInput.value = "";

    // Show typing indicator
    const typingId = "typing-" + Date.now();
    const typingDiv = document.createElement("div");
    typingDiv.className = "chat-bubble bot-bubble";
    typingDiv.id = typingId;
    typingDiv.innerHTML = "<span class='typing-dots'>⏳ Procesando...</span>";
    if (chatMessages) {
        chatMessages.appendChild(typingDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    try {
        const res = await fetch(`${API_BASE}/api/assistant`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: msg })
        });
        const data = await res.json();
        const typingEl = document.getElementById(typingId);
        if (typingEl) typingEl.remove();

        const responseText = data.response || "No se obtuvo respuesta.";
        appendChatMessage("bot", responseText);

        // Auto-refresh state if assistant unlocked door or created passcode
        if (responseText.includes("Mecanismo de Puerta Activado") || responseText.includes("Puerta desbloqueada")) {
            triggerGreenLightAlert("Apertura por Asistente IA");
            refreshLogs();
        } else if (responseText.includes("Clave Temporal") || responseText.includes("Código PIN")) {
            refreshPasscodes();
        }
    } catch (err) {
        const typingEl = document.getElementById(typingId);
        if (typingEl) typingEl.remove();
        appendChatMessage("bot", "Lo siento, ocurrió un problema al procesar tu solicitud.");
    }
}

if (chatForm) {
    chatForm.addEventListener("submit", (e) => {
        e.preventDefault();
        e.stopPropagation();
        const msg = chatInput ? chatInput.value.trim() : "";
        if (msg) {
            sendChatMessage(msg);
        }
        return false;
    });
}

// Delegate events for preset message chips to prevent form submits or tab redirects
const chatChipsContainer = document.getElementById("chat-chips-container");
if (chatChipsContainer) {
    chatChipsContainer.addEventListener("click", (e) => {
        const chip = e.target.closest(".chat-chip");
        if (!chip) return;
        e.preventDefault();
        e.stopPropagation();
        const query = chip.dataset.query || chip.getAttribute("data-query");
        if (query) {
            if (chatInput) chatInput.value = query;
            sendChatMessage(query);
        }
    });
}

function appendChatMessage(sender, text) {
    if (!chatMessages) return;
    const div = document.createElement("div");
    div.className = `chat-bubble ${sender === 'user' ? 'user-bubble' : 'bot-bubble'}`;

    let formatted = String(text || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.*?)\*/g, "<em>$1</em>")
        .replace(/`([^`]+)`/g, "<code>$1</code>")
        .replace(/\n/g, "<br>");

    div.innerHTML = formatted;
    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}


// Logs Filtering & Cleanup Listeners
// FIX: Debounce en búsqueda de texto para no hacer request por cada tecla
let logSearchDebounceTimer = null;
function debounceRefreshLogs() {
    if (logSearchDebounceTimer) clearTimeout(logSearchDebounceTimer);
    logSearchDebounceTimer = setTimeout(refreshLogs, 350);
}
if (logFilterEvent) logFilterEvent.addEventListener("change", refreshLogs);
if (logSearchName) logSearchName.addEventListener("input", debounceRefreshLogs);

if (cleanupLogsBtn) {
    cleanupLogsBtn.addEventListener("click", async () => {
        if (!confirm("¿Desea depurar registros antiguos de más de 30 días?")) return;
        try {
            const res = await fetch(`${API_BASE}/api/logs/cleanup`, { method: "POST" });
            const data = await res.json();
            alert(`🧹 Historial depurado con éxito. Registros eliminados: ${data.deleted_logs}`);
            refreshLogs();
        } catch (e) {
            alert("Error al depurar historial.");
        }
    });
}

// Fetch & Render Access Logs Table with Filter Support
async function refreshLogs() {
    try {
        const eventVal = logFilterEvent ? logFilterEvent.value : "ALL";
        const searchVal = logSearchName ? logSearchName.value.trim() : "";
        const url = new URL(`${window.location.origin}${API_BASE}/api/logs`);
        if (eventVal && eventVal !== "ALL") url.searchParams.append("event_type", eventVal);
        if (searchVal) url.searchParams.append("search", searchVal);

        const res = await fetch(url);
        const logs = await res.json();
        const tbody = document.getElementById("logs-tbody");
        tbody.innerHTML = "";

        if (!logs || logs.length === 0) {
            tbody.innerHTML = `<tr><td colspan="5" class="text-center">Sin registros coincidentes.</td></tr>`;
            return;
        }

        logs.forEach(l => {
            const tr = document.createElement("tr");
            const badgeClass = l.event_type === "ENTRY" ? "badge-green" : (l.event_type === "EXIT" ? "badge-blue" : "badge-red");
            tr.innerHTML = `
                <td>${l.timestamp}</td>
                <td><strong>${l.user_name}</strong></td>
                <td>${l.access_type}</td>
                <td><span class="badge ${badgeClass}">${l.event_type}</span></td>
                <td>${l.confidence}%</td>
            `;
            tbody.appendChild(tr);
        });
    } catch (e) { }
}

// Fetch & Render Users Grid with Cache Busting & Actions
async function refreshUsers() {
    try {
        const res = await fetch(`${API_BASE}/api/users`);
        const users = await res.json();
        const grid = document.getElementById("users-grid");
        grid.innerHTML = "";

        if (!users || users.length === 0) {
            grid.innerHTML = `<p class="text-center">No hay residentes registrados aún.</p>`;
            return;
        }

        const cacheBuster = Date.now();
        users.forEach(u => {
            const card = document.createElement("div");
            card.className = "user-card glass-card";
            const avatarUrl = u.photo_path ? `${u.photo_path}?t=${cacheBuster}` : 'https://img.icons8.com/color/96/user-male-circle.png';
            const safeName = (u.name || "").replace(/'/g, "\\'").replace(/"/g, "&quot;");
            const safeRole = (u.role || "").replace(/'/g, "\\'").replace(/"/g, "&quot;");
            card.innerHTML = `
                <img src="${avatarUrl}" class="user-avatar" alt="${u.name}">
                <h4>${u.name}</h4>
                <p class="user-role">${u.role}</p>
                <div class="user-card-actions">
                    <button onclick="openEditUserModal(${u.id}, '${safeName}', '${safeRole}')" class="btn btn-secondary btn-sm">✏️ Editar</button>
                    <button onclick="deleteUser(${u.id})" class="btn btn-secondary btn-sm danger">🗑️ Eliminar</button>
                </div>
            `;
            grid.appendChild(card);
        });
    } catch (e) { }
}

async function deleteUser(id) {
    if (!confirm("¿Eliminar este residente y borrar su foto de referencia del sistema?")) return;
    try {
        await fetch(`${API_BASE}/api/users/${id}`, { method: "DELETE" });
        refreshUsers();
    } catch (e) {
        alert("Error al eliminar residente.");
    }
}

// Fetch & Render Passcodes Table with Revoke Action
async function refreshPasscodes() {
    try {
        const res = await fetch(`${API_BASE}/api/passcodes`);
        const pins = await res.json();
        const tbody = document.getElementById("pins-tbody");
        tbody.innerHTML = "";

        if (!pins || pins.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" class="text-center">No hay claves temporales generadas.</td></tr>`;
            return;
        }

        pins.forEach(p => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><strong>${p.guest_name}</strong></td>
                <td><code>${p.pin_code}</code></td>
                <td>${new Date(p.valid_until).toLocaleString('es-ES')}</td>
                <td>${p.is_active ? '🟢 Activo' : '🔴 Expirado'}</td>
                <td>${p.usage_count} usos</td>
                <td><button onclick="deletePasscode(${p.id})" class="btn btn-secondary btn-sm danger">🗑️ Revocar</button></td>
            `;
            tbody.appendChild(tr);
        });
    } catch (e) { }
}

async function deletePasscode(id) {
    if (!confirm("¿Revocar esta clave temporal de visita?")) return;
    try {
        const res = await fetch(`${API_BASE}/api/passcodes/${id}`, { method: "DELETE" });
        if (res.ok) {
            refreshPasscodes();
        } else {
            alert("No se pudo revocar la clave.");
        }
    } catch (e) {
        alert("Error de conexión al eliminar la clave.");
    }
}

// Start App
// FIX: startCamera solo al inicio, refreshLogs ya lo llama el tab activo por defecto
startCamera().catch(err => console.warn("[Camera] No se pudo iniciar automáticamente:", err));
refreshLogs();

// PWA Service Worker Registration & Installation Manager
if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
        navigator.serviceWorker.register("/sw.js")
            .then(reg => console.log("[PWA] Service Worker registrado:", reg.scope))
            .catch(err => console.error("[PWA] Error en Service Worker:", err));
    });
}

const installPwaBtn = document.getElementById("install-pwa-btn");
const iosInstallModal = document.getElementById("ios-install-modal");
const closeIosModalBtn = document.getElementById("close-ios-modal-btn");

let deferredPrompt = null;

const isIosDevice = () => {
    const ua = window.navigator.userAgent.toLowerCase();
    return /iphone|ipad|ipod/.test(ua);
};

const isStandaloneMode = window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone;

if (!isStandaloneMode) {
    if (isIosDevice()) {
        if (installPwaBtn) installPwaBtn.classList.remove("hidden");
    } else {
        window.addEventListener("beforeinstallprompt", (e) => {
            e.preventDefault();
            deferredPrompt = e;
            if (installPwaBtn) installPwaBtn.classList.remove("hidden");
        });
    }
}

if (installPwaBtn) {
    installPwaBtn.addEventListener("click", async () => {
        if (isIosDevice()) {
            if (iosInstallModal) iosInstallModal.classList.remove("hidden");
        } else if (deferredPrompt) {
            deferredPrompt.prompt();
            const { outcome } = await deferredPrompt.userChoice;
            console.log(`[PWA] Elección de instalación: ${outcome}`);
            deferredPrompt = null;
            installPwaBtn.classList.add("hidden");
        }
    });
}

if (closeIosModalBtn && iosInstallModal) {
    closeIosModalBtn.addEventListener("click", () => {
        iosInstallModal.classList.add("hidden");
    });
}
