<?php
$pageTitle = 'Register · RiceGuard AI';
$navPage = 'register';
require __DIR__ . '/includes/header.php';
?>
<body class="public-body">
<?php require __DIR__ . '/includes/public-nav.php'; ?>
<main class="public-main">
  <div class="auth-layout auth-layout-wide">
    <aside class="auth-panel">
      <p class="kicker">New account</p>
      <h1>Register</h1>
      <p>Please read the homepage and Terms and Conditions before you create an account.</p>
      <a class="panel-link" href="index.php">View homepage</a>
      <a class="panel-link" href="terms.php">Terms and Conditions</a>
    </aside>
    <form class="auth-card auth-card-wide" id="regForm">
      <h2>Create account</h2>
      <p class="muted">All fields are required. Choose the role that matches how you will use the system.</p>
      <div class="form-grid">
        <div>
          <label for="full_name">Full name</label>
          <input class="form-control" id="full_name" name="full_name" autocomplete="name" required />
        </div>
        <div>
          <label for="username">Username</label>
          <input class="form-control" id="username" name="username" autocomplete="username" required />
        </div>
        <div>
          <label for="email">Email</label>
          <input class="form-control" id="email" name="email" type="email" autocomplete="email" required />
        </div>
        <div>
          <label for="role">Role</label>
          <select class="form-control" id="role" name="role">
            <option value="FARMER">Farmer / User</option>
            <option value="AGRICULTURAL_STAFF">Agricultural Staff</option>
          </select>
        </div>
        <div>
          <label for="password">Password</label>
          <input class="form-control" id="password" name="password" type="password" minlength="8" autocomplete="new-password" required />
        </div>
        <div>
          <label for="confirm_password">Confirm password</label>
          <input class="form-control" id="confirm_password" name="confirm_password" type="password" minlength="8" autocomplete="new-password" required />
        </div>
      </div>
      <label class="form-check">
        <input type="checkbox" name="agree_terms" id="agree_terms" required />
        I have read the homepage and I agree to the <a class="link-action" href="terms.php" target="_blank" rel="noopener">Terms and Conditions</a>
      </label>
      <button class="btn btn-primary btn-lg" type="submit">Register</button>
      <p class="auth-links"><a href="login.php">Already have an account? Login</a></p>
      <p class="error-text" id="error"></p>
    </form>
  </div>
</main>
<?php require __DIR__ . '/includes/public-footer.php'; ?>
<script src="js/app.js"></script>
<script>
  document.getElementById("regForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!document.getElementById("agree_terms").checked) {
      document.getElementById("error").textContent = "Please read and accept the Terms and Conditions.";
      return;
    }
    const form = Object.fromEntries(new FormData(e.target).entries());
    delete form.agree_terms;
    try {
      await api("/api/auth/register", { method: "POST", json: form });
      location.href = "login.php";
    } catch (err) {
      document.getElementById("error").textContent = err.message;
    }
  });
</script>
</body>
</html>
