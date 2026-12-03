<?php
$pageTitle = 'Rice Image Identification · RiceGuard AI';
require __DIR__ . '/includes/header.php';
?>
<body>
  <div class="app-shell" id="app"></div>
  <script src="js/app.js?v=8"></script>
  <script>
    renderLayout("Rice Image Identification");
    const page = document.getElementById("page");
    page.innerHTML = `
      <div class="grid two">
        <div class="card">
          <p class="chart-title">Capture or upload a close-up leaf photo</p>
          <div class="preview-box" id="preview"><p class="muted">Your rice image will appear here</p></div>
          <div class="dropzone" id="drop">Drag and drop a rice leaf image, or tap to browse</div>
          <input type="file" id="file" accept=".jpg,.jpeg,.png,image/jpeg,image/png" hidden />
          <input type="file" id="phoneFile" accept="image/*" capture="environment" hidden />
          <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap">
            <button class="btn btn-outline" id="browse">Upload image</button>
            <button class="btn btn-outline" id="phoneCamBtn">Phone camera</button>
            <button class="btn btn-outline" id="camBtn">ESP32 camera</button>
            <button class="btn btn-outline" id="remove">Remove</button>
          </div>
          <video id="cam" autoplay playsinline style="display:none;width:100%;border-radius:16px;margin-top:12px"></video>
          <canvas id="snap" hidden></canvas>
          <button class="btn btn-primary btn-lg" id="analyze" style="margin-top:14px">Analyze image</button>
        </div>
        <div class="card result-card" id="result">
          <p class="result-kicker">RESULT</p>
          <h2>Waiting for analysis</h2>
          <p class="muted">After you analyze an image, confidence, category, severity, and management guidance appear here.</p>
        </div>
      </div>
    `;
    let blob = null;
    let source = "UPLOAD";
    const fileInput = document.getElementById("file");
    const preview = document.getElementById("preview");
    let phoneStream = null;
    let phoneFacing = "environment";
    function stopPhoneCamera() {
      if (phoneStream) {
        phoneStream.getTracks().forEach((track) => track.stop());
        phoneStream = null;
      }
    }
    function showFile(file) {
      blob = file;
      stopPhoneCamera();
      stopEsp32Preview();
      preview.innerHTML = `<img src="${URL.createObjectURL(file)}" alt="Selected rice image" />`;
    }
    document.getElementById("drop").onclick = () => fileInput.click();
    document.getElementById("browse").onclick = () => fileInput.click();
    document.getElementById("drop").addEventListener("dragover", (e) => e.preventDefault());
    document.getElementById("drop").addEventListener("drop", (e) => {
      e.preventDefault();
      if (e.dataTransfer.files[0]) showFile(e.dataTransfer.files[0]);
    });
    fileInput.onchange = () => { if (fileInput.files[0]) { source = "UPLOAD"; showFile(fileInput.files[0]); } };

    // ---- Phone / device camera (uses the browser camera, not the ESP32) ----
    const phoneFile = document.getElementById("phoneFile");

    // Shrink to max 1600px and re-encode as JPEG so phone photos stay small and in a supported format.
    async function normalizePhoto(file) {
      try {
        const bmp = await createImageBitmap(file);
        const scale = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
        const canvas = document.getElementById("snap");
        canvas.width = Math.round(bmp.width * scale);
        canvas.height = Math.round(bmp.height * scale);
        canvas.getContext("2d").drawImage(bmp, 0, 0, canvas.width, canvas.height);
        bmp.close();
        const out = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
        return out ? new File([out], "phone.jpg", { type: "image/jpeg" }) : file;
      } catch (err) {
        return file;
      }
    }

    async function takePhoto() {
      const video = document.getElementById("phoneVideo");
      if (!video || !video.videoWidth) return toast("Camera is not ready yet. Try again in a moment.");
      const canvas = document.getElementById("snap");
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      canvas.getContext("2d").drawImage(video, 0, 0);
      const jpeg = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
      if (!jpeg) return toast("Could not capture the photo.");
      source = "WEBCAM";
      showFile(await normalizePhoto(new File([jpeg], "phone.jpg", { type: "image/jpeg" })));
    }

    async function startPhoneCamera(facing) {
      stopEsp32Preview();
      stopPhoneCamera();
      phoneStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: facing }, width: { ideal: 1280 }, height: { ideal: 1280 } },
        audio: false,
      });
      phoneFacing = facing;
      source = "WEBCAM";
      blob = null;
      liveDeviceCode = "";
      preview.innerHTML = `
        <video id="phoneVideo" autoplay playsinline muted style="width:min(100%,520px);border-radius:16px;background:#111;display:block;margin:0 auto"></video>
        <div style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin-top:10px">
          <button class="btn btn-primary" id="snapBtn">Take photo</button>
          <button class="btn btn-outline" id="flipBtn">Switch camera</button>
        </div>`;
      const video = document.getElementById("phoneVideo");
      video.srcObject = phoneStream;
      video.play().catch(() => {});
      document.getElementById("snapBtn").onclick = takePhoto;
      document.getElementById("flipBtn").onclick = () => {
        startPhoneCamera(phoneFacing === "environment" ? "user" : "environment")
          .catch(() => toast("Could not switch camera."));
      };
    }

    phoneFile.onchange = async () => {
      const file = phoneFile.files[0];
      if (!file) return;
      source = "WEBCAM";
      liveDeviceCode = "";
      showFile(await normalizePhoto(file));
      phoneFile.value = "";
    };

    document.getElementById("phoneCamBtn").onclick = async () => {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        // Browsers only allow live camera on HTTPS/localhost; fall back to the phone's camera app.
        toast("Live camera needs HTTPS. Opening your phone's camera app instead.");
        phoneFile.click();
        return;
      }
      try {
        await startPhoneCamera("environment");
        toast("Camera is on. Tap Take photo, then Analyze image.");
      } catch (err) {
        if (err && err.name === "NotAllowedError") {
          toast("Camera permission was denied. Allow camera access in your browser, then try again.");
        } else {
          toast("Could not start the camera. Opening camera app / file picker instead.");
          phoneFile.click();
        }
      }
    };
    let liveDeviceCode = "";
    async function captureEsp32Photo(deviceCode) {
      const devices = await api("/api/devices");
      const device = devices.find((item) => item.device_code === deviceCode);
      const previous = device && device.latest_image ? device.latest_image : "";
      await api("/api/monitoring/command", {
        method: "POST",
        json: { device_code: deviceCode, command: "CAPTURE" },
      });
      for (let attempt = 0; attempt < 15; attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 1000));
        const latest = await api("/api/devices");
        const current = latest.find((item) => item.device_code === deviceCode);
        if (current && current.latest_image && current.latest_image !== previous) return current.latest_image;
      }
      return "";
    }
    document.getElementById("camBtn").onclick = async () => {
      const devices = await api("/api/devices");
      const device = pickCameraDevice(devices);
      if (!device || device.status !== "ONLINE" || !device.ip_address) {
        const sensor = pickSensorDevice(devices);
        toast(
          sensor && sensor.status === "ONLINE"
            ? "Sensor is online, but ESP32-CAM is offline. Power/flash the camera board for live view."
            : "ESP32 camera is offline. Connect the camera board, then try again."
        );
        return;
      }
      stopPhoneCamera();
      liveDeviceCode = device.device_code;
      source = "ESP32_LIVE";
      blob = null;
      preview.innerHTML = `
        <canvas id="esp32Live" style="width:min(100%,520px);height:auto;border-radius:16px;background:#111;display:block;margin:0 auto"></canvas>
        <p id="esp32Hint" class="muted" style="margin-top:8px"></p>
      `;
      startEsp32Preview(document.getElementById("esp32Live"), device.ip_address, (message) => {
        const hint = document.getElementById("esp32Hint");
        if (hint) hint.textContent = message;
      });
      toast("Live view is on. Nothing is saved until you tap Analyze.");
    };
    document.getElementById("remove").onclick = () => {
      blob = null;
      liveDeviceCode = "";
      source = "UPLOAD";
      stopEsp32Preview();
      stopPhoneCamera();
      preview.innerHTML = '<p class="muted">Your rice image will appear here</p>';
    };
    document.getElementById("analyze").onclick = async () => {
      // Phone camera still live and no photo taken yet: grab the current frame.
      if (source === "WEBCAM" && phoneStream && !blob) await takePhoto();
      if (source === "ESP32_LIVE" && liveDeviceCode) {
        toast("Saving one photo from the live view...");
        const imagePath = await captureEsp32Photo(liveDeviceCode);
        if (!imagePath) return toast("The ESP32 did not send a photo. Try again.");
        const image = await fetch(mediaUrl(imagePath));
        if (!image.ok) return toast("Could not load the ESP32 photo.");
        blob = new File([await image.blob()], "esp32.jpg", { type: "image/jpeg" });
      }
      if (!blob) return toast("Please upload an image or turn on the live camera.");
      const imageSource = source === "ESP32_LIVE" ? "ESP32_CAMERA" : source;
      document.getElementById("result").innerHTML = '<div class="spinner"></div><p class="muted" style="text-align:center">Analyzing image...</p>';
      const fd = new FormData();
      fd.append("file", blob, "rice.jpg");
      fd.append("image_source", imageSource);
      try {
        const data = await api("/api/detection/analyze", { method: "POST", body: fd });
        document.getElementById("result").innerHTML = `
          <p class="result-kicker">RESULT</p>
          <h2>${data.prediction}</h2>
          <p>Confidence <strong>${data.confidence}%</strong></p>
          <div class="confidence"><span style="width:${Math.min(data.confidence,100)}%"></span></div>
          <div class="meta-row">
            ${badge(data.category)}
            <span class="badge badge-unknown">Severity ${data.severity || "—"}</span>
            <span class="badge badge-unknown">${data.model_version}</span>
          </div>
          <h3>${data.suggested_treatment ? "Suggested treatment" : "Recommendation"}</h3>
          ${data.suggested_class ? `<p>Closest match: <strong>${data.suggested_class}</strong></p>` : ""}
          <p>${data.recommendation.replaceAll("\n", "<br/>")}</p>
          ${data.warning ? `<div class="notice">${data.warning}</div>` : ""}
          <p style="margin-top:16px"><a class="btn btn-outline" href="history.php">View detection history</a></p>
        `;
      } catch (err) {
        document.getElementById("result").innerHTML = `<p class="error-text">${err.message}</p>`;
      }
    };
  </script>
</body>
</html>
