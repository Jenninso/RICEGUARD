<?php
$pageTitle = 'Dashboard · RiceGuard AI';
$extraHead = '<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>';
require __DIR__ . '/includes/header.php';
?>
<body>
  <div class="app-shell" id="app"></div>
  <script src="js/app.js"></script>
  <script>
    renderLayout("Dashboard");
    (async () => {
      const page = document.getElementById("page");
      page.innerHTML = '<div class="spinner"></div>';
      try {
        const s = await api("/api/dashboard/statistics");
        const user = currentUser();
        page.innerHTML = `
          <section class="page-hero">
            <div>
              <h3>Welcome back, ${user.full_name}</h3>
              <p>Monitor detections, field devices, and management guidance in one place.</p>
            </div>
            <a class="btn btn-gold" href="detection.php">Identify rice now</a>
          </section>
          <div class="grid stats">
            <div class="card stat total"><div class="stat-icon">📊</div><div><p>Total Detections</p><h3>${s.total_detections}</h3></div></div>
            <div class="card stat healthy"><div class="stat-icon">🌱</div><div><p>Healthy</p><h3>${s.healthy}</h3></div></div>
            <div class="card stat disease"><div class="stat-icon">🦠</div><div><p>Disease</p><h3>${s.disease}</h3></div></div>
            <div class="card stat insect"><div class="stat-icon">🐛</div><div><p>Insect Damage</p><h3>${s.insect}</h3></div></div>
          </div>
          <div class="grid two" style="margin-top:16px">
            <div class="card">
              <p class="chart-title">Monthly detection trend</p>
              <canvas id="trend"></canvas>
            </div>
            <div class="card">
              <p class="chart-title">Field snapshot · ${s.active_devices} online devices · ${s.sensor_alerts} alerts</p>
              <canvas id="diseaseChart"></canvas>
              <p class="chart-title" style="margin-top:16px">Insect damage distribution</p>
              <canvas id="insectChart"></canvas>
            </div>
          </div>
          <div class="card" style="margin-top:16px">
            <h3>Recent detections</h3>
            <div class="table-wrap"><table>
              <thead><tr><th>Result</th><th>Category</th><th>Confidence</th><th>Date</th></tr></thead>
              <tbody>${s.recent.map(r => `<tr><td>${r.result}</td><td>${badge(r.category)}</td><td>${r.confidence}%</td><td>${(r.date||'').slice(0,16)}</td></tr>`).join("") || '<tr><td colspan="4">No detections yet. Analyze a rice image to get started.</td></tr>'}</tbody>
            </table></div>
          </div>
          <p class="disclaimer">Charts reflect stored detections. Train and evaluate the CNN before reporting scientific accuracy.</p>
        `;
        const grid = { color: "rgba(20,108,58,0.08)" };
        new Chart(document.getElementById("trend"), {
          type: "line",
          data: {
            labels: s.monthly_trend.map(m => m.month),
            datasets: [
              { label: "Healthy", data: s.monthly_trend.map(m => m.healthy), borderColor: "#16803c", backgroundColor: "rgba(22,128,60,.15)", fill: true, tension: .35 },
              { label: "Disease", data: s.monthly_trend.map(m => m.disease), borderColor: "#e0a106", backgroundColor: "rgba(224,161,6,.12)", fill: true, tension: .35 },
              { label: "Insect", data: s.monthly_trend.map(m => m.insect), borderColor: "#6d28d9", backgroundColor: "rgba(109,40,217,.1)", fill: true, tension: .35 },
            ],
          },
          options: { plugins: { legend: { position: "bottom" } }, scales: { x: { grid }, y: { beginAtZero: true, grid } } },
        });
        new Chart(document.getElementById("diseaseChart"), {
          type: "doughnut",
          data: { labels: Object.keys(s.disease_distribution).length ? Object.keys(s.disease_distribution) : ["No disease data"], datasets: [{ data: Object.values(s.disease_distribution).length ? Object.values(s.disease_distribution) : [1], backgroundColor: ["#e0a106","#146c3a","#5a9a1a","#a16207"] }] },
          options: { plugins: { legend: { position: "bottom" } } },
        });
        new Chart(document.getElementById("insectChart"), {
          type: "bar",
          data: { labels: Object.keys(s.insect_distribution), datasets: [{ label: "Insect detections", data: Object.values(s.insect_distribution), backgroundColor: "#6d28d9", borderRadius: 8 }] },
          options: { plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, grid } } },
        });
        loadAlerts();
      } catch (err) {
        page.innerHTML = `<div class="card">${err.message}</div>`;
      }
    })();
  </script>
</body>
</html>
