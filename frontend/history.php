<?php
$pageTitle = 'Detection History · RiceGuard AI';
require __DIR__ . '/includes/header.php';
?>
<body>
  <div class="app-shell" id="app"></div>
  <script src="js/app.js"></script>
  <script>
    renderLayout("Detection History");
    const PAGE_SIZE = 10;
    let currentPage = 1;
    let totalItems = 0;

    const page = document.getElementById("page");
    page.innerHTML = `
      <div class="card" id="historyCard">
        <div class="grid cards-3">
          <input id="q" class="form-control" placeholder="Search result" />
          <select id="category" class="form-control">
            <option value="">All categories</option>
            <option>DISEASE</option><option>INSECT</option><option>HEALTHY</option><option>UNKNOWN</option>
          </select>
          <input id="start" class="form-control" type="date" />
        </div>
        <div class="table-wrap" style="margin-top:8px"><table>
          <thead><tr><th>ID</th><th>Image</th><th>Result</th><th>Category</th><th>Confidence</th><th>Device</th><th>Date</th><th>Action</th></tr></thead>
          <tbody id="rows"></tbody>
        </table></div>
        <div id="pager" style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-top:12px"></div>
      </div>
    `;

    // Returns the page numbers to show, with "…" where pages are skipped.
    function pageSequence(current, total) {
      if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);
      const pages = new Set([1, total, current - 1, current, current + 1]);
      if (current <= 3) [2, 3, 4].forEach((p) => pages.add(p));
      if (current >= total - 2) [total - 3, total - 2, total - 1].forEach((p) => pages.add(p));
      const sorted = [...pages].filter((p) => p >= 1 && p <= total).sort((a, b) => a - b);
      const out = [];
      sorted.forEach((p, i) => {
        if (i > 0 && p - sorted[i - 1] > 1) out.push("…");
        out.push(p);
      });
      return out;
    }

    function renderPager(totalPages) {
      const pager = document.getElementById("pager");
      if (totalItems === 0) {
        pager.innerHTML = "";
        return;
      }
      const buttons = pageSequence(currentPage, totalPages).map((p) =>
        p === "…"
          ? `<span style="padding:0 4px">…</span>`
          : `<button class="btn ${p === currentPage ? "btn-primary" : "btn-outline"}" data-page="${p}" style="min-width:42px;padding:8px 12px">${p}</button>`
      ).join("");
      pager.innerHTML = `
        <span>${totalItems} record(s)</span>
        <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">${buttons}</div>`;
      pager.onclick = (e) => {
        const btn = e.target.closest("[data-page]");
        if (btn && Number(btn.dataset.page) !== currentPage) goToPage(Number(btn.dataset.page));
      };
    }

    function goToPage(n) {
      currentPage = n;
      load().then(() => {
        document.getElementById("historyCard").scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }

    async function load() {
      const params = new URLSearchParams({
        q: document.getElementById("q").value,
        category: document.getElementById("category").value,
        start: document.getElementById("start").value,
        page: currentPage,
        page_size: PAGE_SIZE,
      });
      const data = await api("/api/detection/history?" + params.toString());
      totalItems = data.total;
      const totalPages = Math.max(1, Math.ceil(totalItems / PAGE_SIZE));
      if (currentPage > totalPages) {
        currentPage = totalPages;
        return load();
      }
      document.getElementById("rows").innerHTML = data.items.map((item) => `
        <tr>
          <td>${item.id}</td>
          <td>${item.image_url ? `<img class="thumb" src="${mediaUrl(item.image_url)}" alt="">` : ""}</td>
          <td>${item.prediction}</td>
          <td>${badge(item.category)}</td>
          <td>${item.confidence}%</td>
          <td>${item.device}</td>
          <td>${(item.date||"").slice(0,16)}</td>
          <td><a class="link-action" href="knowledge.php?type=treatments&detection=${item.id}">View</a></td>
        </tr>
      `).join("") || '<tr><td colspan="8">No records.</td></tr>';
      renderPager(totalPages);
    }

    ["q","category","start"].forEach((id) => document.getElementById(id).addEventListener("input", () => {
      currentPage = 1;
      load();
    }));
    load();
  </script>
</body>
</html>
