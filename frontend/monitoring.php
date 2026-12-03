<?php
$pageTitle = 'Live Monitoring · RiceGuard AI';
require __DIR__ . '/includes/header.php';
?>
<body>
  <div class="app-shell" id="app"></div>
  <script src="js/app.js?v=9"></script>
  <script>
    renderLayout("Live Hardware Monitoring");
    const page = document.getElementById("page");
    let streamSrc = "";
    let activeCameraCode = "";
    let activeSensorCode = "";
    let sensorIp = "";
    let uiServoAngle = 90;
    async function pushServoDirect(angleOrSweep) {
      if (!sensorIp) throw new Error("Sensor has no IP yet");
      const url =
        angleOrSweep === "sweep"
          ? `http://${sensorIp}:82/sweep`
          : `http://${sensorIp}:82/servo?angle=${angleOrSweep}`;
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), 2500);
      try {
        const res = await fetch(url, { signal: ctrl.signal, cache: "no-store" });
        clearTimeout(t);
        if (!res.ok) throw new Error("HTTP " + res.status);
        return await res.text();
      } catch (err) {
        clearTimeout(t);
        throw err;
      }
    }
    async function refresh() {
      const devices = await api("/api/devices");
      const camera = pickCameraDevice(devices);
      const sensor = pickSensorDevice(devices);
      if (!camera && !sensor) {
        page.innerHTML = '<div class="card"><h3>No devices registered</h3><p class="muted">Add an ESP32 device from the Devices page.</p></div>';
        streamSrc = "";
        return;
      }
      const primary = camera || sensor;
      const online = primary && primary.status === "ONLINE";
      if (!document.getElementById("liveView")) {
        page.innerHTML = `
          <div class="page-hero">
            <div>
              <h3 id="deviceCode"></h3>
              <p id="deviceMeta"></p>
            </div>
            <span id="deviceBadge" class="badge"></span>
          </div>
          <div class="card">
            <div class="status-grid">
              <div class="status-item"><strong>Camera</strong><span id="stCamera"></span></div>
              <div class="status-item"><strong>Wi-Fi</strong><span id="stWifi"></span></div>
              <div class="status-item"><strong>Insect sensor</strong><span id="stInsect"></span></div>
              <div class="status-item"><strong>PIR sensor</strong><span id="stPir"></span></div>
              <div class="status-item"><strong>Buzzer</strong><span id="stBuzzer"></span></div>
              <div class="status-item"><strong>LED</strong><span id="stLed"></span></div>
              <div class="status-item"><strong>Servo</strong><span id="stServo"></span></div>
            </div>
            <p>Insect activity: <strong id="insectEvents"></strong> events</p>
            <p id="streamHint" class="muted"></p>
            <canvas id="liveView" style="display:none;width:min(100%,520px);height:auto;border-radius:16px;background:#111;margin:12px auto 0"></canvas>
            <img id="lastCapture" alt="Last captured photo" style="display:none;width:min(100%,520px);border-radius:16px;margin:12px auto 0">
            <p class="muted">Live view comes from the ESP32-CAM only. The sensor board triggers capture and alarms.</p>
            <div class="servo-controls">
              <span class="servo-label">Pan servo (signal G4)</span>
              <button type="button" class="btn btn-outline servo-btn" data-cmd="SERVO_LEFT" data-target="sensor" title="Pan left (←)">&#8592; Left</button>
              <button type="button" class="btn btn-outline servo-btn" data-cmd="SERVO_CENTER" data-target="sensor" title="Center">Center</button>
              <button type="button" class="btn btn-outline servo-btn" data-cmd="SERVO_RIGHT" data-target="sensor" title="Pan right (→)">Right &#8594;</button>
              <button type="button" class="btn btn-gold servo-btn" data-cmd="TEST_SERVO" data-target="sensor" title="Sweep test">Test servo</button>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:14px">
              <button class="btn btn-primary" data-cmd="CAPTURE" data-target="camera">Capture image</button>
              <button class="btn btn-gold" data-cmd="START_MONITORING" data-target="sensor">Start monitoring</button>
              <button class="btn btn-outline" data-cmd="STOP_MONITORING" data-target="sensor">Stop monitoring</button>
              <button class="btn btn-outline" data-cmd="TEST_BUZZER" data-target="sensor">Test buzzer</button>
              <button class="btn btn-outline" data-cmd="TEST_LED" data-target="sensor">Test LED</button>
            </div>
          </div>
        `;
        async function sendCommand(cmd, targetType) {
          const code =
            targetType === "camera"
              ? activeCameraCode || activeSensorCode
              : activeSensorCode || activeCameraCode;
          if (!code) return toast("No device available for that command.");
          if (targetType === "sensor" && !activeSensorCode) {
            return toast("Sensor ESP32 is offline — servo cannot move.");
          }

          // Servo: drive ESP directly on :82 (instant). Also update API angle for UI.
          if (cmd === "SERVO_LEFT" || cmd === "SERVO_RIGHT" || cmd === "SERVO_CENTER" || cmd === "TEST_SERVO") {
            if (cmd === "SERVO_LEFT") uiServoAngle = Math.max(0, uiServoAngle - 30);
            if (cmd === "SERVO_RIGHT") uiServoAngle = Math.min(180, uiServoAngle + 30);
            if (cmd === "SERVO_CENTER") uiServoAngle = 90;
            try {
              if (cmd === "TEST_SERVO") {
                await pushServoDirect("sweep");
                uiServoAngle = 90;
                toast("Servo sweep sent to " + sensorIp + ":82");
              } else {
                await pushServoDirect(uiServoAngle);
                toast("Servo → " + uiServoAngle + "° via " + sensorIp + ":82");
              }
              const servoEl = document.getElementById("stServo");
              if (servoEl) servoEl.textContent = uiServoAngle + "°";
              api("/api/monitoring/command", { method: "POST", json: { device_code: code, command: cmd } }).catch(() => {});
            } catch (err) {
              toast("Direct servo failed (" + (sensorIp || "no IP") + ":82). Upload latest sketch. Falling back…");
              const res = await api("/api/monitoring/command", { method: "POST", json: { device_code: code, command: cmd } });
              if (res && res.servo_angle != null) {
                uiServoAngle = res.servo_angle;
                const servoEl = document.getElementById("stServo");
                if (servoEl) servoEl.textContent = uiServoAngle + "°";
              }
            }
            return;
          }

          const res = await api("/api/monitoring/command", { method: "POST", json: { device_code: code, command: cmd } });
          if (cmd === "CAPTURE") toast("Saving one photo from the camera.");
          else toast("Command queued for " + code);
        }
        page.querySelectorAll("[data-cmd]").forEach((btn) => {
          btn.onclick = async () => sendCommand(btn.dataset.cmd, btn.dataset.target);
        });
        if (!window.__riceguardServoKeys) {
          window.__riceguardServoKeys = true;
          document.addEventListener("keydown", (e) => {
            if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || e.target.isContentEditable)) return;
            if (e.key === "ArrowLeft") {
              e.preventDefault();
              sendCommand("SERVO_LEFT", "sensor");
            } else if (e.key === "ArrowRight") {
              e.preventDefault();
              sendCommand("SERVO_RIGHT", "sensor");
            }
          });
        }
      }
      activeCameraCode = camera ? camera.device_code : "";
      activeSensorCode = sensor ? sensor.device_code : "";
      sensorIp = sensor && sensor.ip_address ? sensor.ip_address : "";
      if (sensor && sensor.servo_angle != null) uiServoAngle = sensor.servo_angle;
      const camOnline = camera && camera.status === "ONLINE";
      const sensorOnline = sensor && sensor.status === "ONLINE";
      document.getElementById("deviceCode").textContent = [
        camera ? camera.device_code : null,
        sensor ? sensor.device_code : null,
      ].filter(Boolean).join(" + ");
      document.getElementById("deviceMeta").textContent = [
        camera ? `${camera.device_name} (${camera.ip_address || "no IP"})` : null,
        sensor ? `${sensor.device_name} (${sensor.ip_address || "no IP"})` : null,
        `Last seen ${ (camera && camera.last_seen) || (sensor && sensor.last_seen) || "Never" }`,
      ].filter(Boolean).join(" · ");
      const badge = document.getElementById("deviceBadge");
      badge.textContent = camOnline || sensorOnline ? "ONLINE" : "OFFLINE";
      badge.className = `badge ${camOnline || sensorOnline ? "badge-healthy" : "badge-unknown"}`;
      document.getElementById("stCamera").textContent = camera ? camera.camera_status : "No camera device";
      document.getElementById("stWifi").textContent = (camera && camera.wifi_status) || (sensor && sensor.wifi_status) || "UNKNOWN";
      document.getElementById("stInsect").textContent = (sensor && sensor.insect_sensor_status) || (camera && camera.insect_sensor_status) || "NORMAL";
      document.getElementById("stPir").textContent = (sensor && sensor.pir_sensor_status) || (camera && camera.pir_sensor_status) || "NORMAL";
      document.getElementById("stBuzzer").textContent = (sensor && sensor.buzzer_status) || "STANDBY";
      document.getElementById("stLed").textContent = (sensor && sensor.led_status) || "STANDBY";
      const servoEl = document.getElementById("stServo");
      if (servoEl) {
        const angle = sensor && sensor.servo_angle != null ? sensor.servo_angle : 90;
        servoEl.textContent = angle + "°";
      }
      document.getElementById("insectEvents").textContent = (sensor && sensor.insect_events) || (camera && camera.insect_events) || 0;
      const shot = document.getElementById("lastCapture");
      const latestImage = (camera && camera.latest_image) || (sensor && sensor.latest_image);
      if (shot && latestImage) {
        if (shot.dataset.path !== latestImage) {
          shot.dataset.path = latestImage;
          shot.src = latestImage + "?t=" + Date.now();
        }
        shot.style.display = "block";
      }
      const hint = document.getElementById("streamHint");
      const nextSrc = camOnline && camera.ip_address ? camera.ip_address : "";
      const live = document.getElementById("liveView");
      if (!nextSrc) {
        hint.textContent = sensorOnline && !camOnline
          ? "Sensor is online, but the ESP32-CAM is offline. Flash/power the camera board for live view at :81/stream."
          : "Waiting for ESP32-CAM to come online.";
        if (streamSrc) {
          streamSrc = "";
          stopEsp32Preview();
          live.style.display = "none";
        }
        return;
      }
      if (nextSrc !== streamSrc) {
        streamSrc = nextSrc;
        live.style.display = "block";
        startEsp32Preview(live, nextSrc, (message) => {
          hint.textContent = message;
        });
      }
    }
    refresh();
    setInterval(refresh, 5000);
  </script>
</body>
</html>
