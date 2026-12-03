<?php
$navPage = $navPage ?? '';
?>
<header class="site-header">
  <div class="site-header-inner">
    <a class="brand site-brand" href="index.php">
      <img class="brand-logo" src="assets/logo.png" alt="RiceGuard AI logo" />
      <div class="brand-text">RiceGuard <span>AI</span></div>
    </a>
    <nav class="site-nav" id="publicNav" aria-label="Main">
      <a class="<?= $navPage === 'home' ? 'active' : '' ?>" href="index.php">Home</a>
      <a href="index.php#about">About</a>
      <a href="index.php#how-it-works">How it works</a>
      <a class="<?= $navPage === 'terms' ? 'active' : '' ?>" href="terms.php">Terms</a>
      <a class="<?= $navPage === 'install' ? 'active' : '' ?>" href="install.php">Install app</a>
    </nav>
    <div class="site-auth">
      <a class="nav-login <?= $navPage === 'login' ? 'active' : '' ?>" href="login.php">Login</a>
      <a class="btn btn-gold nav-register <?= $navPage === 'register' ? 'active' : '' ?>" href="register.php">Register</a>
    </div>
  </div>
</header>
