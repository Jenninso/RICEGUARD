<?php
/**
 * RiceGuard AI frontend configuration.
 * Point this to the FastAPI backend (uvicorn) address.
 *
 * The API host follows the host the page was opened from, so a phone opening
 * http://<PC-LAN-IP>/MACHINELEARNING/frontend/ talks to http://<PC-LAN-IP>:8010.
 * On the PC itself (localhost / 127.0.0.1) it stays 127.0.0.1:8010.
 */
$apiHost = preg_replace('/:\d+$/', '', $_SERVER['HTTP_HOST'] ?? '127.0.0.1');
define('RICEGUARD_API', 'http://' . ($apiHost ?: '127.0.0.1') . ':8010');
