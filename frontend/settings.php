<?php
$pageTitle = 'Settings · RiceGuard AI';
require __DIR__ . '/includes/header.php';
?>
<body>
  <div class="app-shell" id="app"></div>
  <script src="js/app.js"></script>
  <script>
    renderLayout("Settings");
    document.getElementById("page").innerHTML = `
      <div class="page-hero reveal">
        <div>
          <h3>Workspace settings</h3>
          <p>Tune appearance on this device, and review server runtime configuration notes.</p>
        </div>
      </div>
      <div id="appearanceMount"></div>
      <div class="card reveal">
        <h3>Server configuration</h3>
        <p class="muted">Runtime settings are stored in <code>.env</code> on the server.</p>
        <ul class="settings-list">
          <li>ML confidence threshold</li>
          <li>Maximum image size</li>
          <li>Database URL</li>
          <li>Device API key</li>
        </ul>
        <p class="disclaimer">Do not commit production secrets. Rotate ADMIN_PASSWORD and DEVICE_API_KEY before deployment.</p>
      </div>`;
    renderAppearanceSection("#appearanceMount");
  </script>
</body>
</html>
