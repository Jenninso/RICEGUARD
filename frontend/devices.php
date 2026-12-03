<?php
$pageTitle = 'Devices · RiceGuard AI';
require __DIR__ . '/includes/header.php';
?>
<body>
  <div class="app-shell" id="app"></div>
  <script src="js/app.js"></script>
  <script>
    renderLayout("Devices");
    (async () => {
      const items = await api("/api/devices");
      document.getElementById("page").innerHTML = `
        <div class="card">
          <form id="devForm" class="grid cards-3">
            <input name="device_code" placeholder="ESP32-CAM-002" required style="padding:10px;border-radius:10px;border:1px solid #d1d5db" />
            <input name="device_name" placeholder="Device name" required style="padding:10px;border-radius:10px;border:1px solid #d1d5db" />
            <input name="location" placeholder="Location" style="padding:10px;border-radius:10px;border:1px solid #d1d5db" />
            <button class="btn btn-primary">Register Device</button>
          </form>
          <div class="table-wrap" style="margin-top:16px"><table>
            <thead><tr><th>Code</th><th>Name</th><th>Status</th><th>Last seen</th></tr></thead>
            <tbody>${items.map(d => `<tr><td>${d.device_code}</td><td>${d.device_name}</td><td>${d.status}</td><td>${d.last_seen || "—"}</td></tr>`).join("")}</tbody>
          </table></div>
        </div>`;
      document.getElementById("devForm").onsubmit = async (e) => {
        e.preventDefault();
        const json = Object.fromEntries(new FormData(e.target).entries());
        try {
          await api("/api/devices", { method: "POST", json });
          location.reload();
        } catch (err) { toast(err.message); }
      };
    })();
  </script>
</body>
</html>
