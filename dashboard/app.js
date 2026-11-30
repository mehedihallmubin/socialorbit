/* SocialOrbit dashboard - vanilla JS, no framework. */
const $ = (id) => document.getElementById(id);

async function api(path, method, body) {
  const res = await fetch(path, {
    method: method || "GET",
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "request failed");
  return data;
}

function esc(text) {
  const div = document.createElement("div");
  div.textContent = text || "";
  return div.innerHTML;
}

async function refreshStatus() {
  try {
    const s = await api("/api/status");
    $("status").textContent =
      s.accounts + " accounts (" + s.enabled + " on) - " +
      s.queued_posts + " posts waiting - " + s.unseen + " unseen items";
  } catch (e) {
    $("status").textContent = "Could not reach the app.";
  }
}

async function refreshAccounts() {
  const accounts = await api("/api/accounts");
  const list = $("accounts");
  list.innerHTML = "";
  const picks = $("post-accounts");
  picks.innerHTML = "";
  accounts.forEach((a) => {
    const li = document.createElement("li");
    li.innerHTML =
      "<span class='" + (a.enabled ? "" : "off") + "'>" + esc(a.name) +
      " <span class='tag'>" + esc(a.url) + "</span></span>" +
      "<span>" +
      "<button class='small' data-open='" + a.id + "'>Open</button>" +
      "<button class='small' data-toggle='" + a.id + "'>" +
      (a.enabled ? "Turn off" : "Turn on") + "</button>" +
      "<button class='small' data-del='" + a.id + "'>Delete</button>" +
      "</span>";
    list.appendChild(li);
    const label = document.createElement("label");
    label.innerHTML =
      "<input type='checkbox' value='" + a.id + "'" +
      (a.enabled ? " checked" : "") + "> " + esc(a.name);
    picks.appendChild(label);
  });
  list.querySelectorAll("[data-open]").forEach((b) =>
    b.addEventListener("click", () => api("/api/accounts/" + b.dataset.open + "/open", "POST"))
  );
  list.querySelectorAll("[data-toggle]").forEach((b) =>
    b.addEventListener("click", async () => {
      await api("/api/accounts/" + b.dataset.toggle + "/toggle", "POST");
      refreshAll();
    })
  );
  list.querySelectorAll("[data-del]").forEach((b) =>
    b.addEventListener("click", async () => {
      if (confirm("Delete this account?")) {
        await api("/api/accounts/" + b.dataset.del + "/delete", "POST");
        refreshAll();
      }
    })
  );
}

async function refreshNotifications() {
  const items = await api("/api/notifications");
  const list = $("notifications");
  list.innerHTML = "";
  if (!items.length) {
    list.innerHTML = "<li>No notifications collected yet. Click “Collect now”.</li>";
    return;
  }
  items.slice(0, 50).forEach((n) => {
    const li = document.createElement("li");
    li.style.display = "block";
    li.innerHTML =
      "<div>" + esc(n.text) + "</div>" +
      "<div><span class='tag'>" + esc(n.created_at) + "</span> " +
      (n.url ? "<a href='" + esc(n.url) + "' target='_blank'>Open</a> " : "") +
      "<button class='small' data-seen='" + n.id + "'>Mark seen</button></div>" +
      "<div class='reply-box'><input placeholder='Reply…' data-reply-input='" + n.id + "'>" +
      "<button class='small' data-reply='" + n.id + "'>Reply</button></div>";
    list.appendChild(li);
  });
  list.querySelectorAll("[data-seen]").forEach((b) =>
    b.addEventListener("click", async () => {
      await api("/api/notifications/" + b.dataset.seen + "/seen", "POST");
      refreshNotifications();
      refreshStatus();
    })
  );
  list.querySelectorAll("[data-reply]").forEach((b) =>
    b.addEventListener("click", async () => {
      const input = list.querySelector(
        "[data-reply-input='" + b.dataset.reply + "']"
      );
      if (!input.value.trim()) return;
      await api("/api/notifications/" + b.dataset.reply + "/reply", "POST", {
        text: input.value.trim(),
      });
      input.value = "";
      alert("Reply queued - the worker will send it slowly, like a person.");
    })
  );
}

async function refreshPosts() {
  const posts = await api("/api/posts");
  const list = $("posts");
  list.innerHTML = "";
  if (!posts.length) {
    list.innerHTML = "<li>No posts yet.</li>";
    return;
  }
  posts.slice(0, 30).forEach((p) => {
    const li = document.createElement("li");
    li.style.display = "block";
    li.innerHTML =
      "<div>" + esc(p.text) + "</div>" +
      "<div><span class='tag'>" + esc(p.status) + "</span> " +
      "<span class='tag'>" + esc(p.created_at) + "</span>" +
      (p.error ? " <span class='tag'>" + esc(p.error) + "</span>" : "") +
      "</div>";
    list.appendChild(li);
  });
}

async function refreshActivity() {
  const items = await api("/api/activity");
  const list = $("activity");
  list.innerHTML = "";
  items.slice(0, 50).forEach((a) => {
    const li = document.createElement("li");
    li.style.display = "block";
    li.innerHTML = "<div>" + esc(a.message) + "</div>" +
      "<div><span class='tag'>" + esc(a.created_at) + "</span></div>";
    list.appendChild(li);
  });
}

async function refreshAll() {
  await refreshStatus();
  await refreshAccounts();
  await refreshNotifications();
  await refreshPosts();
  await refreshActivity();
}

$("add-account").addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = $("acc-name").value.trim();
  const url = $("acc-url").value.trim();
  if (!name || !url) return;
  await api("/api/accounts", "POST", { name, url });
  $("acc-name").value = "";
  $("acc-url").value = "";
  refreshAll();
});

$("send-post").addEventListener("click", async () => {
  const text = $("post-text").value.trim();
  const checked = Array.from(
    document.querySelectorAll("#post-accounts input:checked")
  ).map((c) => parseInt(c.value, 10));
  if (!text || !checked.length) {
    alert("Write the post and pick at least one account.");
    return;
  }
  let mediaPath = null;
  const file = $("post-media").files[0];
  if (file) {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch("/api/upload", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) {
      alert("Upload failed: " + (data.error || "unknown error"));
      return;
    }
    mediaPath = data.path;
  }
  await api("/api/posts", "POST", {
    text,
    media_path: mediaPath,
    account_ids: checked,
  });
  $("post-text").value = "";
  $("post-media").value = "";
  alert("Post queued - it will go out shortly, one account at a time.");
  refreshAll();
});

$("collect-now").addEventListener("click", async () => {
  await api("/api/collect", "POST");
  alert("Collection started - it visits each account slowly. Check the activity log.");
});

refreshAll();
setInterval(refreshAll, 60000);
