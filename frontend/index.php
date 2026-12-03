<?php
$pageTitle = 'Homepage · RiceGuard AI';
$navPage = 'home';
require __DIR__ . '/includes/header.php';
?>
<body class="public-body">
<?php require __DIR__ . '/includes/public-nav.php'; ?>
<main class="public-main home-wrap">
  <section class="home-hero">
    <div class="home-hero-copy">
      <p class="kicker">Agricultural decision-support</p>
      <h1>Identify rice disease and insect damage from images</h1>
      <p class="lede">RiceGuard AI helps farmers, agricultural staff, and administrators review leaf conditions, confidence scores, and management guidance before taking field action.</p>
      <div class="auth-actions">
        <a class="btn btn-primary" href="register.php">Create an account</a>
        <a class="btn btn-outline" href="terms.php">Read the terms</a>
        <a class="btn btn-ghost" href="#about">Learn more</a>
        <a class="btn btn-outline" href="install.php">Install on phone</a>
      </div>
      <ul class="hero-pills">
        <li>Image identification</li>
        <li>Confidence scores</li>
        <li>Management guidance</li>
        <li>ESP32 field devices</li>
      </ul>
    </div>
    <div class="home-hero-visual">
      <img class="hero-logo" src="assets/logo.png" alt="RiceGuard AI logo" />
      <p class="hero-caption">ML-based rice monitoring for school, research, and farm use</p>
    </div>
  </section>

  <section id="about" class="home-block">
    <header class="section-head">
      <p class="kicker">About</p>
      <h2>What this system is for</h2>
      <p>RiceGuard AI is an agricultural <strong>decision-support and monitoring</strong> website. Upload or capture a rice leaf image, receive a machine-learning identification, and view treatment and management recommendations stored in the database. Classification runs on the server, not on the microcontroller.</p>
    </header>
    <div class="feature-grid">
      <article class="feature-card">
        <span class="feature-ico" aria-hidden="true">01</span>
        <h3>What it identifies</h3>
        <ul>
          <li>Healthy rice</li>
          <li>Diseases such as blast, bacterial leaf blight, brown spot, and sheath blight</li>
          <li>Insect damage such as rice bug, leaf folder, stem borer, planthopper, and armyworm</li>
          <li>Unknown or low-confidence images that should not receive a confident recommendation</li>
        </ul>
      </article>
      <article class="feature-card">
        <span class="feature-ico" aria-hidden="true">02</span>
        <h3>Who can use it</h3>
        <ul>
          <li><strong>Farmer / User</strong> — upload images, view results, history, and monitoring</li>
          <li><strong>Agricultural Staff</strong> — review detections, maintain crop information, generate reports</li>
          <li><strong>Administrator</strong> — manage users, devices, diseases, insects, and treatments</li>
        </ul>
      </article>
    </div>
  </section>

  <section id="how-it-works" class="home-block">
    <header class="section-head">
      <p class="kicker">Process</p>
      <h2>How it works</h2>
    </header>
    <ol class="step-grid">
      <li>
        <strong>Read first</strong>
        <span>Review this homepage and the Terms and Conditions.</span>
      </li>
      <li>
        <strong>Create an account</strong>
        <span>Register, then sign in with your role.</span>
      </li>
      <li>
        <strong>Capture a leaf</strong>
        <span>Upload a clear rice leaf photo or use a camera.</span>
      </li>
      <li>
        <strong>Review the result</strong>
        <span>See the class, category, and confidence score.</span>
      </li>
      <li>
        <strong>Read guidance</strong>
        <span>If confidence is high enough, matching management text is shown.</span>
      </li>
      <li>
        <strong>Keep records</strong>
        <span>History, reports, and device alerts stay available for review.</span>
      </li>
    </ol>
    <div class="notice">
      Recommendations are management guidance only. RiceGuard AI does not replace a licensed agronomist, and it does not prescribe pesticides. Follow locally approved agricultural guidance.
    </div>
  </section>

  <section class="cta-band">
    <div>
      <p class="kicker">Ready to start</p>
      <h2>Read the terms before you register</h2>
      <p>Understand how the system should be used, what it can and cannot do, and how uploaded images and account information are handled.</p>
    </div>
    <div class="auth-actions">
      <a class="btn btn-outline" href="terms.php">Terms and Conditions</a>
      <a class="btn btn-gold" href="register.php">Register</a>
      <a class="btn btn-primary" href="login.php">Login</a>
    </div>
  </section>
</main>
<?php require __DIR__ . '/includes/public-footer.php'; ?>
</body>
</html>
