<?php
$pageTitle = 'Users · RiceGuard AI';
require __DIR__ . '/includes/header.php';
?>
<body>
  <div class="app-shell" id="app"></div>
  <script src="js/app.js"></script>
  <script>
    renderLayout("Users");
    (async () => {
      try {
        const users = await api("/api/users");
        document.getElementById("page").innerHTML = `<div class="card table-wrap"><table>
          <thead><tr><th>Name</th><th>Username</th><th>Email</th><th>Role</th><th>Status</th></tr></thead>
          <tbody>${users.map(u => `<tr><td>${u.full_name}</td><td>${u.username}</td><td>${u.email}</td><td>${u.role}</td><td>${u.status}</td></tr>`).join("")}</tbody>
        </table></div>`;
      } catch (err) {
        document.getElementById("page").innerHTML = `<div class="card">${err.message}</div>`;
      }
    })();
  </script>
</body>
</html>
