<?php
$pageTitle = 'Profile · RiceGuard AI';
require __DIR__ . '/includes/header.php';
?>
<body>
  <div class="app-shell" id="app"></div>
  <script src="js/app.js"></script>
  <script>
    renderLayout("Profile");

    function renderProfile(me) {
      syncUserCache({
        full_name: me.full_name,
        username: me.username,
        role: me.role,
        avatar_url: me.avatar_url || null,
      });
      const initials = me.full_name.split(" ").map((p) => p[0]).join("").slice(0, 2).toUpperCase();
      document.getElementById("page").innerHTML = `
        <div class="page-hero reveal">
          <div>
            <h3>${me.full_name}</h3>
            <p>Update your profile picture, account details, and appearance preferences.</p>
          </div>
        </div>
        <div class="grid two">
          <div class="card reveal">
            <h3>Profile picture</h3>
            <div class="avatar-editor">
              ${me.avatar_url
                ? `<img class="avatar-preview" id="avatarPreview" src="${mediaUrl(me.avatar_url)}" alt="Profile picture" />`
                : `<div class="avatar-preview avatar-fallback" id="avatarPreview">${initials}</div>`}
              <div class="avatar-actions">
                <label class="btn btn-primary">
                  Upload photo
                  <input type="file" id="avatarFile" accept="image/jpeg,image/png,image/webp" />
                </label>
                ${me.avatar_url ? `<button type="button" class="btn btn-outline" id="removeAvatar">Remove</button>` : ""}
                <p class="muted" style="margin:0;font-size:.8rem">JPG, PNG, or WEBP. Shown in the top bar after upload.</p>
              </div>
            </div>
            <h3>Account</h3>
            <form id="profileForm">
              <label for="full_name">Full name</label>
              <input class="form-control" id="full_name" name="full_name" value="${me.full_name}" required />
              <label for="email">Email</label>
              <input class="form-control" id="email" name="email" type="email" value="${me.email}" required />
              <div class="profile-meta">
                <div><span>Username</span><strong>${me.username}</strong></div>
                <div><span>Role</span><strong>${me.role.replace("_", " ")}</strong></div>
                <div><span>Status</span><strong>${me.status}</strong></div>
              </div>
              <p class="error-text" id="profileError"></p>
              <div class="auth-actions">
                <button class="btn btn-primary" type="submit">Save changes</button>
                <button class="btn btn-danger" type="button" onclick="logout()">Logout</button>
              </div>
            </form>
          </div>
          <div id="appearanceMount"></div>
        </div>
      `;
      renderAppearanceSection("#appearanceMount");

      document.getElementById("avatarFile").addEventListener("change", async (e) => {
        const file = e.target.files?.[0];
        if (!file) return;
        const body = new FormData();
        body.append("file", file);
        try {
          const updated = await api("/api/auth/avatar", { method: "POST", body });
          toast("Profile picture updated.");
          renderLayout("Profile");
          renderProfile(updated);
        } catch (err) {
          toast(err.message);
        }
      });

      const removeBtn = document.getElementById("removeAvatar");
      if (removeBtn) {
        removeBtn.addEventListener("click", async () => {
          try {
            const updated = await api("/api/auth/avatar", { method: "DELETE" });
            toast("Profile picture removed.");
            renderLayout("Profile");
            renderProfile(updated);
          } catch (err) {
            toast(err.message);
          }
        });
      }

      document.getElementById("profileForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          const updated = await api("/api/auth/profile", {
            method: "PUT",
            json: {
              full_name: document.getElementById("full_name").value,
              email: document.getElementById("email").value,
            },
          });
          toast("Profile saved.");
          renderLayout("Profile");
          renderProfile(updated);
        } catch (err) {
          document.getElementById("profileError").textContent = err.message;
        }
      });
    }

    (async () => {
      try {
        const me = await api("/api/auth/me");
        renderProfile(me);
      } catch (err) {
        document.getElementById("page").innerHTML = `<div class="card">${err.message}</div>`;
      }
    })();
  </script>
</body>
</html>
