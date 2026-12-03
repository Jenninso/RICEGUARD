<?php
$pageTitle = 'Knowledge Base · RiceGuard AI';
require __DIR__ . '/includes/header.php';
?>
<body>
  <div class="app-shell" id="app"></div>
  <script src="js/app.js"></script>
  <script>
    renderLayout("Knowledge Base");

    const GUIDE_TYPES = {
      diseases: "Diseases",
      insects: "Insects",
      treatments: "Treatments",
    };

    function guideTypeSelect(current) {
      const options = Object.entries(GUIDE_TYPES)
        .map(([key, label]) => `<option value="${key}" ${key === current ? "selected" : ""}>${label}</option>`)
        .join("");
      return `
        <div class="card" style="margin-bottom:12px">
          <label for="guideType"><strong>Topic</strong></label>
          <select id="guideType" class="form-control" style="max-width:320px;margin-top:6px">${options}</select>
        </div>`;
    }

    function diseaseCards(items) {
      return items.map((d) => `
        <div class="card" style="margin-bottom:12px">
          <h3>${d.name}</h3>
          <p>${d.description || ""}</p>
          <p><strong>Symptoms:</strong> ${d.symptoms || ""}</p>
          <p><strong>Prevention:</strong> ${d.prevention || ""}</p>
        </div>
      `).join("");
    }

    function insectCards(items) {
      return items.map((d) => `
        <div class="card" style="margin-bottom:12px">
          <h3>${d.name}</h3>
          <p>${d.description || ""}</p>
          <p><strong>Damage symptoms:</strong> ${d.damage_symptoms || ""}</p>
          <p><strong>Prevention:</strong> ${d.prevention || ""}</p>
        </div>
      `).join("");
    }

    async function treatmentContent(detectionId) {
      let extra = "";
      if (detectionId) {
        const det = await api("/api/detection/" + encodeURIComponent(detectionId));
        extra = `<div class="card" style="margin-bottom:12px">
          <h3>${det.prediction}</h3>
          <p>Category: ${badge(det.category)} · Confidence ${det.confidence}% · Severity ${det.severity || "—"}</p>
          ${det.image_url ? `<img src="${mediaUrl(det.image_url)}" style="max-height:180px;border-radius:12px">` : ""}
          <p>${det.recommendation.replaceAll("\n", "<br/>")}</p>
        </div>`;
      }
      const items = await api("/api/treatments");
      return extra + `<div class="notice">These records are decision-support information. Follow locally approved agricultural guidance and professional advice when necessary.</div>` +
        items.map((t) => `
          <div class="card" style="margin-top:12px">
            <h3>${t.title}</h3>
            <p><strong>Type:</strong> ${t.target_type}</p>
            <p>${t.description || ""}</p>
            <p><strong>Management:</strong> ${t.management || ""}</p>
            <p><strong>Prevention:</strong> ${t.prevention || ""}</p>
            <div class="notice">${t.warning || ""}</div>
          </div>
        `).join("");
    }

    async function renderGuide(type, detectionId) {
      const page = document.getElementById("page");
      let body = "";
      if (type === "diseases") {
        body = diseaseCards(await api("/api/diseases"));
      } else if (type === "insects") {
        body = insectCards(await api("/api/insects"));
      } else {
        body = await treatmentContent(detectionId);
      }
      page.innerHTML = guideTypeSelect(type) + body;
      document.getElementById("guideType").addEventListener("change", (e) => {
        const next = e.target.value;
        history.replaceState(null, "", "knowledge.php?type=" + encodeURIComponent(next));
        renderGuide(next, null).catch((err) => toast(err.message));
      });
    }

    (async () => {
      const params = new URLSearchParams(location.search);
      let type = params.get("type") || "diseases";
      if (!GUIDE_TYPES[type]) type = "diseases";
      try {
        await renderGuide(type, params.get("detection"));
      } catch (err) {
        document.getElementById("page").innerHTML = `<div class="notice">${err.message}</div>`;
      }
    })();
  </script>
</body>
</html>
