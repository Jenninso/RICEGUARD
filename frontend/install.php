<?php
$pageTitle = 'Install on phone · RiceGuard AI';
$navPage = 'install';
require __DIR__ . '/includes/header.php';
?>
<body class="public-body">
<?php require __DIR__ . '/includes/public-nav.php'; ?>
<main class="public-main">
  <div class="auth-layout">
    <aside class="auth-panel">
      <p class="kicker">Phone</p>
      <h1>Install RiceGuard on a phone</h1>
      <p>Plug the phone into this computer, or scan the QR code with the phone camera. The phone and this computer must be on the same Wi-Fi.</p>
      <a class="panel-link" href="login.php">Sign in</a>
      <a class="panel-link" href="index.php">Back to homepage</a>
    </aside>
    <div class="auth-card" id="panel">
      <p class="muted">Checking this computer…</p>
    </div>
  </div>
</main>
<?php require __DIR__ . '/includes/public-footer.php'; ?>
<script src="js/app.js"></script>
<script>
  const panel = document.getElementById("panel");
  const isPhone = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);

  function esc(value) {
    return String(value).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  function phonePageUrl(ip) {
    const here = new URL(location.href);
    const host = ip || here.hostname;
    const port = here.port ? ":" + here.port : "";
    return here.protocol + "//" + host + port + here.pathname;
  }

  function renderPhone() {
    panel.innerHTML = `
      <h2>Add RiceGuard to this phone</h2>
      <p class="muted">This installs a home-screen icon. You still sign in inside the app.</p>
      <button class="btn btn-primary btn-lg" id="installBtn" hidden>Install app</button>
      <ol>
        <li><strong>Android (Chrome):</strong> open the browser menu (⋮) and tap <em>Install app</em> or <em>Add to Home screen</em>.</li>
        <li><strong>iPhone (Safari):</strong> tap Share, then <em>Add to Home Screen</em>.</li>
      </ol>
      <p style="margin-top:16px"><a class="btn btn-outline" href="login.php">Continue to sign in</a></p>
    `;
    let deferred = null;
    window.addEventListener("beforeinstallprompt", (event) => {
      event.preventDefault();
      deferred = event;
      const button = document.getElementById("installBtn");
      button.hidden = false;
      button.onclick = async () => {
        deferred.prompt();
        await deferred.userChoice;
        deferred = null;
        button.hidden = true;
      };
    });
  }

  function deviceRows(data, url) {
    if (data.devices.length) {
      return data.devices.map((device) => {
        if (device.state === "device") {
          return `<p><button class="btn btn-primary" data-serial="${esc(device.serial)}">Open RiceGuard on this phone</button></p>`;
        }
        const hint = device.state === "unauthorized"
          ? "The phone is plugged in. Tap Allow on the USB debugging prompt, then scan again."
          : "The phone is plugged in but not ready (" + esc(device.state) + ").";
        return `<p class="notice">${hint}</p>`;
      }).join("");
    }
    if (data.usb_phones.length) {
      const names = data.usb_phones.map(esc).join(", ");
      return `<p class="notice">A phone is plugged in (${names}), but this computer cannot open it yet. On the phone, turn on Developer options and USB debugging, then tap Scan again. Or scan the QR code.</p>`;
    }
    if (!data.adb) {
      return `<p class="muted">No phone with USB debugging was found. Scan the QR code with the phone camera. To open it straight from the cable, install Android platform-tools (adb) and turn on USB debugging.</p>`;
    }
    return `<p class="muted">No phone is plugged in. Connect the phone with a cable and tap Scan again, or scan the QR code.</p>`;
  }

  async function renderLaptop() {
    let data;
    try {
      data = await api("/api/install/status");
    } catch (err) {
      panel.innerHTML = `<p class="error-text">${esc(err.message)}</p>`;
      return;
    }
    const url = phonePageUrl(data.ip);
    const qr = data.ip
      ? `<img alt="QR code that opens RiceGuard on a phone" src="${apiUrl("/api/install/qr?url=" + encodeURIComponent(url))}" style="width:240px;height:240px;background:#fff;border-radius:12px" />`
      : `<p class="notice">This computer has no Wi-Fi address yet. Connect it to the same Wi-Fi as the phone, then tap Scan again.</p>`;
    panel.innerHTML = `
      <h2>Phone on this computer</h2>
      <p class="muted">Address the phone will open: <strong>${esc(url)}</strong></p>
      ${deviceRows(data, url)}
      <p><button class="btn btn-outline" id="rescan">Scan again</button></p>
      <h3 style="margin-top:18px">Or scan this QR code</h3>
      ${qr}
      <p class="muted">On the phone, use the browser menu and choose Install app or Add to Home screen. If the page does not load, allow ports 80 and 8010 in Windows Firewall.</p>
      <p class="error-text" id="openError"></p>
    `;
    document.getElementById("rescan").onclick = renderLaptop;
    panel.querySelectorAll("[data-serial]").forEach((button) => {
      button.onclick = async () => {
        button.disabled = true;
        try {
          await api("/api/install/open", { method: "POST", json: { serial: button.dataset.serial, url } });
          document.getElementById("openError").textContent = "";
          toast("Opened on the phone. Use the phone browser menu, then Install app or Add to Home screen.");
        } catch (err) {
          document.getElementById("openError").textContent = err.message;
        } finally {
          button.disabled = false;
        }
      };
    });
  }

  if (isPhone) renderPhone();
  else renderLaptop();
</script>
</body>
</html>
