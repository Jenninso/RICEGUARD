<?php
$pageTitle = 'Login · RiceGuard AI';
$navPage = 'login';
require __DIR__ . '/includes/header.php';
?>
<body class="public-body">
<?php require __DIR__ . '/includes/public-nav.php'; ?>
<main class="public-main">
  <div class="auth-layout">
    <aside class="auth-panel">
      <p class="kicker">Account</p>
      <h1>Sign in</h1>
      <p>Use RiceGuard AI after you have reviewed the homepage and terms. New users should read the system details first.</p>
      <a class="panel-link" href="index.php">View homepage</a>
      <a class="panel-link" href="terms.php">Terms and Conditions</a>
    </aside>
    <form class="auth-card" id="loginForm">
      <h2>Welcome back</h2>
      <p class="muted">Enter your email or username and password.</p>
      <label for="username">Email / Username</label>
      <input class="form-control" id="username" name="username" autocomplete="username" required />
      <label for="password">Password</label>
      <input class="form-control" id="password" type="password" name="password" autocomplete="current-password" required />
      <label class="form-check"><input type="checkbox" name="remember_me" /> Remember me</label>
      <button class="btn btn-primary btn-lg" type="submit">Login</button>
      <p class="auth-links"><a href="register.php">Create an account</a></p>
      <p class="error-text" id="error"></p>
    </form>
  </div>
</main>
<?php require __DIR__ . '/includes/public-footer.php'; ?>
<script src="js/app.js"></script>
<script>
  document.getElementById("loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = new FormData(e.target);
    try {
      const data = await api("/api/auth/login", {
        method: "POST",
        json: {
          username: form.get("username"),
          password: form.get("password"),
          remember_me: form.get("remember_me") === "on",
        },
      });
      localStorage.setItem(TOKEN_KEY, data.access_token);
      localStorage.setItem(USER_KEY, JSON.stringify(data));
      location.href = "dashboard.php";
    } catch (err) {
      document.getElementById("error").textContent = err.message;
    }
  });
</script>
</body>
</html>
