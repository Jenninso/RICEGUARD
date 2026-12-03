<?php
$pageTitle = 'Reports · RiceGuard AI';
require __DIR__ . '/includes/header.php';
?>
<body>
  <div class="app-shell" id="app"></div>
  <script src="js/app.js"></script>
  <script>
    renderLayout("Reports");
    (async () => {
      const s = await api("/api/reports/summary");
      document.getElementById("page").innerHTML = `
        <div class="card">
          <p>Healthy count: ${s.healthy_count} · Average confidence: ${s.average_confidence}%</p>
          <p>Devices: ${s.device_count} · Sensor readings: ${s.sensor_reading_count}</p>
          <h3>Top diseases</h3>
          <ul>${s.top_diseases.map(([n,c]) => `<li>${n}: ${c}</li>`).join("") || "<li>None yet</li>"}</ul>
          <h3>Top insect damage</h3>
          <ul>${s.top_insects.map(([n,c]) => `<li>${n}: ${c}</li>`).join("") || "<li>None yet</li>"}</ul>
          <button class="btn btn-outline" id="csv">Export CSV</button>
          <button class="btn btn-outline" id="pdf">Export PDF</button>
        </div>
      `;
      async function download(path, name) {
        const res = await fetch(path, { headers: { Authorization: "Bearer " + getToken() } });
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url; a.download = name; a.click();
      }
      document.getElementById("csv").onclick = () => download(apiUrl("/api/reports/export.csv"), "riceguard_report.csv");
      document.getElementById("pdf").onclick = () => download(apiUrl("/api/reports/export.pdf"), "riceguard_report.pdf");
    })();
  </script>
</body>
</html>
