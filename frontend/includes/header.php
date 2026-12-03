<?php
require_once __DIR__ . '/../config.php';
$pageTitle = $pageTitle ?? 'RiceGuard AI';
$extraHead = $extraHead ?? '';
?>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title><?= htmlspecialchars($pageTitle, ENT_QUOTES, 'UTF-8') ?></title>
  <link rel="icon" type="image/png" href="assets/favicon.png" />
  <script>
    (function () {
      try {
        var mode = localStorage.getItem("riceguard_color_mode") || "system";
        var bg = localStorage.getItem("riceguard_bg_theme") || "field";
        var custom = localStorage.getItem("riceguard_bg_color") || "#eef6ef";
        var dark = mode === "dark" || (mode === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
        var theme = dark ? "dark" : "light";
        var root = document.documentElement;
        root.setAttribute("data-color-mode", mode);
        root.setAttribute("data-theme", theme);
        root.setAttribute("data-bg", bg);
        root.style.colorScheme = theme;
        if (bg === "custom") root.style.setProperty("--custom-bg", custom);
      } catch (e) {}
    })();
  </script>
  <link rel="stylesheet" href="css/app.css?v=8" />
  <link rel="manifest" href="manifest.json" />
  <meta name="theme-color" content="#2e7d32" />
  <meta name="mobile-web-app-capable" content="yes" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="apple-mobile-web-app-title" content="RiceGuard" />
  <link rel="apple-touch-icon" href="assets/icon-192.png" />
  <script>
    if ("serviceWorker" in navigator) {
      window.addEventListener("load", () => navigator.serviceWorker.register("sw.js").catch(() => {}));
    }
  </script>
  <?= $extraHead ?>
  <script>window.RICEGUARD_API = <?= json_encode(RICEGUARD_API, JSON_UNESCAPED_SLASHES) ?>;</script>
  <script src="js/theme.js"></script>
</head>
