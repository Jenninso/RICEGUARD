const TOKEN_KEY = "riceguard_token";
const USER_KEY = "riceguard_user";
const API_ROOT = (window.RICEGUARD_API || "").replace(/\/$/, "");

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function currentUser() {
  const raw = localStorage.getItem(USER_KEY);
  return raw ? JSON.parse(raw) : null;
}

function syncUserCache(partial) {
  const current = currentUser() || {};
  const next = { ...current, ...partial };
  localStorage.setItem(USER_KEY, JSON.stringify(next));
  return next;
}

function avatarMarkup(user, className = "user-avatar") {
  const initials = (user.full_name || "U").split(" ").map((p) => p[0]).join("").slice(0, 2).toUpperCase();
  if (user.avatar_url) {
    return `<img class="${className}" src="${mediaUrl(user.avatar_url)}" alt="${user.full_name || "Profile"}" />`;
  }
  return `<span class="${className}-fallback avatar-fallback">${initials}</span>`;
}

function requireAuth() {
  if (!getToken()) {
    window.location.href = "login.php";
  }
}

function logout() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  window.location.href = "login.php";
}

function apiUrl(path) {
  return API_ROOT + path;
}

function mediaUrl(path) {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://") || path.startsWith("blob:")) return path;
  return API_ROOT + path;
}

async function api(path, options = {}) {
  const headers = options.headers || {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (!(options.body instanceof FormData) && options.json) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(options.json);
  }
  const res = await fetch(apiUrl(path), { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = data.detail || "Request failed.";
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

let esp32PreviewToken = 0;

function stopEsp32Preview() {
  esp32PreviewToken += 1;
}

function isCameraDevice(device) {
  if (!device || !device.device_code) return false;
  const code = String(device.device_code).toUpperCase();
  return code.includes("CAM") || device.has_stream === true;
}

function isSensorDevice(device) {
  if (!device || !device.device_code) return false;
  return String(device.device_code).toUpperCase().includes("SENSOR");
}

function pickCameraDevice(devices) {
  const list = Array.isArray(devices) ? devices : [];
  return (
    list.find((item) => isCameraDevice(item) && item.status === "ONLINE" && item.ip_address) ||
    list.find((item) => isCameraDevice(item)) ||
    null
  );
}

function pickSensorDevice(devices) {
  const list = Array.isArray(devices) ? devices : [];
  return (
    list.find((item) => isSensorDevice(item) && item.status === "ONLINE") ||
    list.find((item) => isSensorDevice(item)) ||
    null
  );
}

function startEsp32Preview(canvas, ip, onStatus) {
  const token = ++esp32PreviewToken;
  const ctx = canvas.getContext("2d", { alpha: false });
  ctx.imageSmoothingEnabled = false;
  let failCount = 0;
  const report = (message) => {
    if (typeof onStatus === "function") onStatus(message);
  };
  const join = (left, right) => {
    if (!left.length) return right;
    const out = new Uint8Array(left.length + right.length);
    out.set(left, 0);
    out.set(right, left.length);
    return out;
  };
  const latestJpeg = (buffer) => {
    let start = -1;
    let lastStart = -1;
    let lastEnd = -1;
    for (let i = 0; i < buffer.length - 1; i++) {
      if (buffer[i] === 0xff && buffer[i + 1] === 0xd8) start = i;
      if (start >= 0 && buffer[i] === 0xff && buffer[i + 1] === 0xd9) {
        lastStart = start;
        lastEnd = i + 2;
        start = -1;
      }
    }
    if (lastStart < 0) {
      const rest = buffer.length > 120000 ? buffer.subarray(buffer.length - 60000) : buffer;
      return { jpeg: null, rest };
    }
    return { jpeg: buffer.subarray(lastStart, lastEnd), rest: buffer.subarray(lastEnd) };
  };
  let newest = null;
  const drawSquare = async (jpeg) => {
    const bmp = await createImageBitmap(new Blob([jpeg], { type: "image/jpeg" }));
    const side = Math.min(bmp.width, bmp.height);
    const sx = Math.floor((bmp.width - side) / 2);
    const sy = Math.floor((bmp.height - side) / 2);
    if (canvas.width !== side || canvas.height !== side) {
      canvas.width = side;
      canvas.height = side;
    }
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(bmp, sx, sy, side, side, 0, 0, side, side);
    bmp.close();
  };
  (async () => {
    while (token === esp32PreviewToken) {
      const jpeg = newest;
      newest = null;
      if (!jpeg) {
        await new Promise((resolve) => setTimeout(resolve, 20));
        continue;
      }
      try {
        await drawSquare(jpeg);
      } catch (err) {}
    }
  })();
  report(`Connecting to http://${ip}:81/stream …`);
  (async () => {
    while (token === esp32PreviewToken) {
      let reader = null;
      try {
        const res = await fetch(`http://${ip}:81/stream`, { cache: "no-store" });
        if (!res.ok || !res.body || token !== esp32PreviewToken) throw new Error("stream");
        failCount = 0;
        report(`Live stream connected (${ip}:81)`);
        reader = res.body.getReader();
        let carry = new Uint8Array(0);
        while (token === esp32PreviewToken) {
          const chunk = await reader.read();
          if (chunk.done) break;
          carry = join(carry, chunk.value);
          const frame = latestJpeg(carry);
          carry = frame.rest;
          if (frame.jpeg) newest = frame.jpeg;
        }
      } catch (err) {
        if (token !== esp32PreviewToken) return;
        failCount += 1;
        if (failCount === 1 || failCount % 8 === 0) {
          report(
            `Cannot reach camera stream at ${ip}:81. Power the ESP32-CAM board and flash esp32_camera.ino (sensor board has no live view).`
          );
        }
        await new Promise((resolve) => setTimeout(resolve, 800));
      } finally {
        if (reader) reader.cancel().catch(() => {});
      }
    }
  })();
}

function toast(message) {
  let el = document.querySelector(".toast");
  if (!el) {
    el = document.createElement("div");
    el.className = "toast";
    document.body.appendChild(el);
  }
  el.textContent = message;
  el.style.display = "block";
  setTimeout(() => { el.style.display = "none"; }, 3200);
}

function navItems(role) {
  const all = [
    { href: "dashboard.php", label: "Dashboard", icon: "🏠", roles: ["ADMIN", "AGRICULTURAL_STAFF", "FARMER"] },
    { href: "detection.php", label: "Identify Rice", icon: "📷", roles: ["ADMIN", "AGRICULTURAL_STAFF", "FARMER"] },
    { href: "monitoring.php", label: "Live Monitor", icon: "📡", roles: ["ADMIN", "AGRICULTURAL_STAFF", "FARMER"] },
    { href: "history.php", label: "History", icon: "🗂️", roles: ["ADMIN", "AGRICULTURAL_STAFF", "FARMER"] },
    { href: "knowledge.php", label: "Knowledge Base", icon: "📚", roles: ["ADMIN", "AGRICULTURAL_STAFF", "FARMER"] },
    { href: "devices.php", label: "Devices", icon: "📟", roles: ["ADMIN"] },
    { href: "reports.php", label: "Reports", icon: "📈", roles: ["ADMIN", "AGRICULTURAL_STAFF"] },
    { href: "users.php", label: "Users", icon: "👥", roles: ["ADMIN"] },
    { href: "settings.php", label: "Settings", icon: "⚙️", roles: ["ADMIN"] },
    { href: "profile.php", label: "Profile", icon: "👤", roles: ["ADMIN", "AGRICULTURAL_STAFF", "FARMER"] },
    { href: "install.php", label: "Install on phone", icon: "📱", roles: ["ADMIN", "AGRICULTURAL_STAFF", "FARMER"] },
  ];
  return all.filter((item) => item.roles.includes(role));
}

function toggleSidebar(force) {
  const sidebar = document.getElementById("sidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  if (!sidebar) return;
  const open = force === undefined ? !sidebar.classList.contains("open") : force;
  sidebar.classList.toggle("open", open);
  if (backdrop) backdrop.classList.toggle("show", open);
}

function renderLayout(pageTitle) {
  requireAuth();
  document.body.classList.add("app-body");
  const user = currentUser() || { full_name: "User", role: "FARMER" };
  const file = location.pathname.split("/").pop();
  const links = navItems(user.role).map((item) => {
    const active = file === item.href;
    return `<a class="${active ? "active" : ""}" href="${item.href}"><span class="nav-ico">${item.icon}</span>${item.label}</a>`;
  }).join("");
  const shell = document.getElementById("app");
  const initials = (user.full_name || "U").split(" ").map((p) => p[0]).join("").slice(0, 2).toUpperCase();
  shell.innerHTML = `
    <div class="sidebar-backdrop" id="sidebarBackdrop" onclick="toggleSidebar(false)"></div>
    <aside class="sidebar" id="sidebar">
      <div class="brand">
        <img class="brand-logo" src="assets/logo.png" alt="RiceGuard AI logo" />
        <div class="brand-text">RiceGuard <span>AI</span></div>
      </div>
      <div class="nav-section">MENU</div>
      ${links}
      <div class="nav-section">ACCOUNT</div>
      <a class="logout-link" href="#" onclick="logout(); return false;"><span class="nav-ico">🚪</span>Logout</a>
    </aside>
    <main class="content">
      <div class="topbar">
        <button class="icon-btn menu-toggle" onclick="toggleSidebar()">☰</button>
        <img class="topbar-logo" src="assets/logo.png" alt="RiceGuard AI logo" />
        <h2>${pageTitle}</h2>
        <div class="topbar-actions" id="topbarActions">
          <button class="icon-btn" id="alertBell" title="Alerts">🔔</button>
          <a class="user-chip" href="profile.php" title="Open profile">
            ${user.avatar_url
              ? `<img class="user-avatar" src="${mediaUrl(user.avatar_url)}" alt="" />`
              : `<span class="user-avatar-fallback">${initials}</span>`}
            <span>${initials} · ${String(user.role || "FARMER").replace("_", " ")}</span>
          </a>
        </div>
      </div>
      <div id="page" class="page-stack"></div>
    </main>
    <nav class="mobile-nav">
      <a class="${file === "dashboard.php" ? "active" : ""}" href="dashboard.php">🏠 Home</a>
      <a class="${file === "detection.php" ? "active" : ""}" href="detection.php">📷 Identify</a>
      <a class="${file === "history.php" ? "active" : ""}" href="history.php">📊 History</a>
      <a class="${file === "profile.php" ? "active" : ""}" href="profile.php">👤 Profile</a>
    </nav>
  `;
  const mountTheme = () => {
    if (window.RiceGuardTheme) {
      window.RiceGuardTheme.mountTopbarTheme(document.getElementById("topbarActions"));
    }
  };
  mountTheme();
  if (!window.RiceGuardTheme) {
    window.addEventListener("load", mountTheme, { once: true });
  }
}

function renderAppearanceSection(target) {
  const el = typeof target === "string" ? document.querySelector(target) : target;
  if (!el || !window.RiceGuardTheme) return;
  el.insertAdjacentHTML("beforeend", window.RiceGuardTheme.appearancePanelHTML());
  window.RiceGuardTheme.bindThemePanel(el);
}

async function loadAlerts() {
  try {
    const alerts = await api("/api/alerts?unread_only=true");
    if (alerts.length) toast(`${alerts.length} unread alert(s)`);
  } catch (err) {
    console.warn(err);
  }
}

function badge(category) {
  const map = { DISEASE: "badge-disease", INSECT: "badge-insect", HEALTHY: "badge-healthy", UNKNOWN: "badge-unknown" };
  return `<span class="badge ${map[category] || ""}">${category}</span>`;
}
