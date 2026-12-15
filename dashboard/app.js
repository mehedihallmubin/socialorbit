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

function setSummary(id, text) {
  const el = $(id); if (el) el.textContent = text;
  /* Mirror card summaries into the filled detail zone footer. */
  if (id.indexOf("sum-") === 0) {
    const st = document.querySelector('[data-state="' + id.slice(4) + '"]');
    if (st) st.textContent = text;
  }
}
function count(n, one, many) { return n + " " + (n === 1 ? one : many); }

/* Shared state - declared before refreshAll() first runs. */
let brainData = { global: {}, accounts: {} };
let accountCache = [];

/* Theme picker: CSS variables do the rest; choice is remembered. */
function applyTheme(name) {
  document.documentElement.dataset.theme = name;
  try { localStorage.setItem("socialorbit_theme", name); } catch (e) {}
  document.querySelectorAll("[data-theme-pick]").forEach((b) =>
    b.setAttribute("aria-pressed", b.dataset.themePick === name ? "true" : "false"));
}
document.querySelectorAll("[data-theme-pick]").forEach((b) =>
  b.addEventListener("click", () => applyTheme(b.dataset.themePick)));
applyTheme(document.documentElement.dataset.theme || "midnight-gold");

/* Compact cards: edit forms stay hidden until Open/Edit is clicked.
   ?open=brain,queue opens cards by link (handy for previews). */
const openParam = (new URLSearchParams(location.search).get("open") || "").split(",");
document.querySelectorAll(".card").forEach((card) => {
  const btn = card.querySelector(".toggle");
  const body = card.querySelector(".card-body");
  const label = btn.textContent;
  function setOpen(open) {
    card.classList.toggle("open", open);
    body.hidden = !open;
    btn.setAttribute("aria-expanded", open ? "true" : "false");
    btn.textContent = open ? "Close" : label;
  }
  btn.addEventListener("click", () => setOpen(body.hidden));
  if (openParam.indexOf(card.dataset.card) >= 0) setOpen(true);
});

/* Fill a <ul>: empty message when there are no items, otherwise one
   <li> per item built by buildItem. Returns false when empty. */
function renderList(list, items, emptyText, buildItem) {
  list.innerHTML = "";
  if (!items.length) {
    list.innerHTML = "<li class=\"empty\">" + emptyText + "</li>";
    return false;
  }
  items.forEach((item) => list.appendChild(buildItem(item)));
  return true;
}

async function refreshStatus() {
  try {
    const s = await api("/api/status");
    /* Stats strip mirrors the same real status numbers. */
    setSummary("stat-accounts", s.accounts);
    setSummary("stat-enabled", s.enabled + " on");
    setSummary("stat-autopilot", s.autopilot ? "ON" : "OFF");
    setSummary("stat-queued", s.queued_posts);
    setSummary("stat-scheduled", s.scheduled_items);
    setSummary("stat-unseen", s.unseen);
    if (!s.accounts) {
      $("status").textContent =
        "No accounts yet — add your first account below to get started.";
      return;
    }
    $("status").textContent =
      s.accounts + " account" + (s.accounts === 1 ? "" : "s") + " · " +
      s.enabled + " on · " +
      s.queued_posts + " post" + (s.queued_posts === 1 ? "" : "s") + " waiting · " +
      s.unseen + " unseen · autopilot " + (s.autopilot ? "ON" : "OFF") +
      " · " + s.scheduled_items + " scheduled";
  } catch (e) {
    $("status").textContent = "Could not reach the app.";
  }
}

async function refreshAccounts() {
  const accounts = await api("/api/accounts");
  accountCache = accounts;
  const list = $("accounts");
  list.innerHTML = "";
  const picks = $("post-accounts");
  picks.innerHTML = "";
  setSummary("sum-accounts", accounts.length
    ? count(accounts.length, "account", "accounts") + " · " +
      accounts.filter((a) => a.enabled).length + " on"
    : "No accounts yet — open to add one");
  setSummary("sum-compose", accounts.length
    ? "Post now to " + count(accounts.filter((a) => a.enabled).length, "account", "accounts")
    : "Add an account first");
  if (!accounts.length) {
    list.innerHTML = "<li class=\"empty\">No accounts yet. Add a site above, " +
      "then click Open and log in once.</li>";
    return;
  }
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
  setSummary("sum-notifications", items.length
    ? count(items.length, "notification", "notifications")
    : "None yet — open to collect");
  const list = $("notifications");
  const shown = renderList(list, items.slice(0, 50),
    "No notifications yet — click “Collect now” to check your accounts.", (n) => {
    const li = document.createElement("li");
    li.style.display = "block";
    li.innerHTML =
      "<div>" + esc(n.text) + "</div>" +
      "<div><span class='tag'>" + esc(n.created_at) + "</span> " +
      (n.url ? "<a href='" + esc(n.url) + "' target='_blank'>Open</a> " : "") +
      "<button class='small' data-seen='" + n.id + "'>Mark seen</button></div>" +
      "<div class='reply-box'><input placeholder='Reply…' data-reply-input='" + n.id + "'>" +
      "<button class='small' data-reply='" + n.id + "'>Reply</button></div>";
    return li;
  });
  if (!shown) return;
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
  setSummary("sum-posts", posts.length
    ? count(posts.length, "post", "posts") + " · latest " + posts[0].status
    : "Nothing sent yet");
  renderList($("posts"), posts.slice(0, 30), "No posts yet. Write a post above and pick an account to send it.", (p) => {
    const li = document.createElement("li");
    li.style.display = "block";
    li.innerHTML =
      "<div>" + esc(p.text) + "</div>" +
      "<div><span class='tag'>" + esc(p.status) + "</span> " +
      "<span class='tag'>" + esc(p.created_at) + "</span>" +
      (p.error ? " <span class='tag'>" + esc(p.error) + "</span>" : "") +
      "</div>";
    return li;
  });
}

async function refreshActivity() {
  const items = await api("/api/activity");
  setSummary("sum-activity", items.length ? items[0].message : "No activity yet");
  renderList($("activity"), items.slice(0, 50), "No activity yet. Your posts, collections and replies will show up here.", (a) => {
    const li = document.createElement("li");
    li.style.display = "block";
    li.innerHTML = "<div>" + esc(a.message) + "</div>" +
      "<div><span class='tag'>" + esc(a.created_at) + "</span></div>";
    return li;
  });
}

async function refreshAll() {
  // The sections are independent - load them at the same time.
  // One section failing must not reject the whole refresh: the
  // others already ran, and the next refresh retries.
  try {
    await Promise.all([
      refreshStatus(),
      refreshAccounts(),
      refreshNotifications(),
      refreshPosts(),
      refreshActivity(),
      refreshSettings(),
      refreshBrain(),
      refreshTopics(),
      refreshContent(),
      refreshAnalytics(),
    ]);
  } catch (e) {
    // A section already showed its own error state; keep going.
  }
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

/* ---- v2 autopilot dashboard ---- */

async function refreshSettings() {
  const s = await api("/api/settings");
  const on = s.autopilot_enabled === "1";
  const btn = $("autopilot-toggle");
  btn.textContent = "Autopilot: " + (on ? "ON" : "OFF");
  btn.className = on ? "" : "danger";
  setSummary("sum-autopilot", (on ? "ON" : "OFF") + " · gap " +
    s.min_gap_minutes + " min · max " + s.max_per_day_per_account + "/day");
  $("set-gap").value = s.min_gap_minutes;
  $("set-maxday").value = s.max_per_day_per_account;
}

async function refreshBrain() {
  brainData = await api("/api/brain");
  const scope = $("brain-scope");
  const current = scope.value;
  scope.innerHTML = "<option value=''>Global (all accounts)</option>";
  accountCache.forEach((a) => {
    const opt = document.createElement("option");
    opt.value = a.id;
    opt.textContent = a.name;
    scope.appendChild(opt);
  });
  scope.value = current;
  const g = brainData.global || {};
  setSummary("sum-brain", g.niche
    ? g.niche.split("\n")[0].slice(0, 60)
    : "Not set yet — open to write your rules");
  fillBrain();
}

function fillBrain() {
  const scope = $("brain-scope").value;
  const brain = scope ? (brainData.accounts[scope] || {}) : brainData.global;
  ["niche", "hooks", "banned", "windows", "notes"].forEach((f) => {
    $("brain-" + f).value = brain[f] || "";
  });
}

async function refreshTopics() {
  const feeds = await api("/api/feeds");
  renderList($("feeds"), feeds,
    "No feeds yet. Add an RSS feed you follow, then fetch topics from it.",
    (f) => {
      const li = document.createElement("li");
      li.innerHTML = "<span>" + esc(f.name) + " <span class='tag'>" +
        esc(f.url) + "</span></span><span>" +
        "<button class='small' data-fetch='" + f.id + "'>Fetch topics</button>" +
        "<button class='small' data-feed-del='" + f.id + "'>Delete</button></span>";
      return li;
    });
  $("feeds").querySelectorAll("[data-fetch]").forEach((b) =>
    b.addEventListener("click", async () => {
      const r = await api("/api/feeds/" + b.dataset.fetch + "/fetch", "POST");
      alert(r.added + " new topic(s) added.");
      refreshAll();
    }));
  $("feeds").querySelectorAll("[data-feed-del]").forEach((b) =>
    b.addEventListener("click", async () => {
      await api("/api/feeds/" + b.dataset.feedDel + "/delete", "POST");
      refreshAll();
    }));
  const topics = await api("/api/topics");
  setSummary("sum-research", topics.length
    ? count(topics.length, "topic", "topics") + " · " +
      count(feeds.length, "feed", "feeds")
    : "No topics yet — open to add");
  renderList($("topics"), topics.slice(0, 50),
    "No topics yet. Add one above or fetch from a feed.", (t) => {
      const li = document.createElement("li");
      li.style.display = "block";
      li.innerHTML = "<div>" + esc(t.title) + "</div><div>" +
        "<span class='tag'>score " + t.score + "</span> " +
        "<span class='tag'>" + esc(t.state) + "</span> " +
        "<span class='tag'>" + esc(t.source) + "</span> " +
        (t.url ? "<a href='" + esc(t.url) + "' target='_blank'>Open</a> " : "") +
        "<button class='small' data-t-content='" + t.id + "'>Make content</button>" +
        "<button class='small' data-t-reject='" + t.id + "'>Reject</button></div>";
      return li;
    });
  $("topics").querySelectorAll("[data-t-content]").forEach((b) =>
    b.addEventListener("click", async () => {
      await api("/api/topics/" + b.dataset.tContent + "/to-content", "POST");
      refreshAll();
    }));
  $("topics").querySelectorAll("[data-t-reject]").forEach((b) =>
    b.addEventListener("click", async () => {
      await api("/api/topics/" + b.dataset.tReject + "/reject", "POST");
      refreshAll();
    }));
}

function accountChecks(containerId) {
  const box = $(containerId);
  box.innerHTML = "";
  accountCache.forEach((a) => {
    const label = document.createElement("label");
    label.innerHTML = "<input type='checkbox' value='" + a.id + "'" +
      (a.enabled ? " checked" : "") + "> " + esc(a.name);
    box.appendChild(label);
  });
}

async function refreshContent() {
  accountChecks("content-accounts");
  const items = await api("/api/content");
  setSummary("sum-pipeline", items.length
    ? count(items.length, "item", "items") + " · " +
      items.filter((i) => i.stage === "scheduled").length + " scheduled"
    : "Empty — open to add an idea");
  renderList($("content"), items.slice(0, 50),
    "Pipeline is empty. Add an idea above, or make content from a topic.",
    (it) => {
      const li = document.createElement("li");
      li.style.display = "block";
      const qc = it.qc
        ? "<div class='qc'>" + it.qc.map((c) =>
            "<div>" + (c.ok ? "PASS" : "FAIL") + " — " + esc(c.check) +
            " <span class='tag'>" + esc(c.detail) + "</span></div>").join("") +
          "</div>"
        : "";
      li.innerHTML =
        "<div><strong>" + esc(it.title || "(no title)") + "</strong> " +
        "<span class='tag'>" + esc(it.stage) + "</span>" +
        (it.scheduled_at ? " <span class='tag'>" + esc(it.scheduled_at) + "</span>" : "") +
        (it.qc_override ? " <span class='tag'>QC overridden</span>" : "") +
        "</div>" +
        "<textarea rows='3' data-text='" + it.id + "'>" + esc(it.text) + "</textarea>" +
        qc +
        "<div class='row'><input type='datetime-local' data-when='" + it.id + "'>" +
        "<label><input type='checkbox' data-override='" + it.id + "'> Override QC</label></div>" +
        "<div>" +
        "<button class='small' data-save='" + it.id + "'>Save draft</button>" +
        "<button class='small' data-qc='" + it.id + "'>Run QC</button>" +
        "<button class='small' data-schedule='" + it.id + "'>Schedule</button>" +
        "<button class='small' data-reject-item='" + it.id + "'>Reject</button>" +
        "</div>";
      return li;
    });
  const box = $("content");
  box.querySelectorAll("[data-save]").forEach((b) =>
    b.addEventListener("click", async () => {
      const id = b.dataset.save;
      const checked = Array.from(
        document.querySelectorAll("#content-accounts input:checked")
      ).map((c) => parseInt(c.value, 10));
      await api("/api/content/" + id + "/update", "POST", {
        text: box.querySelector("[data-text='" + id + "']").value,
        account_ids: checked,
      });
      await api("/api/content/" + id + "/stage", "POST", { stage: "draft" });
      refreshAll();
    }));
  box.querySelectorAll("[data-qc]").forEach((b) =>
    b.addEventListener("click", async () => {
      const r = await api("/api/content/" + b.dataset.qc + "/qc", "POST", {});
      alert(r.passed ? "QC passed." : "QC failed - see the checks.");
      refreshAll();
    }));
  box.querySelectorAll("[data-schedule]").forEach((b) =>
    b.addEventListener("click", async () => {
      const id = b.dataset.schedule;
      const when = box.querySelector("[data-when='" + id + "']").value;
      if (!when) { alert("Pick a date and time first."); return; }
      try {
        await api("/api/content/" + id + "/schedule", "POST", {
          scheduled_at: when.replace("T", " "),
          override: box.querySelector("[data-override='" + id + "']").checked,
        });
        alert("Scheduled. It posts only while Autopilot is ON.");
      } catch (e) {
        alert(e.message);
      }
      refreshAll();
    }));
  box.querySelectorAll("[data-reject-item]").forEach((b) =>
    b.addEventListener("click", async () => {
      await api("/api/content/" + b.dataset.rejectItem + "/delete", "POST");
      refreshAll();
    }));
  const queue = await api("/api/queue");
  setSummary("sum-queue", queue.length
    ? count(queue.length, "post", "posts") + " waiting · next " + queue[0].scheduled_at
    : "Nothing scheduled");
  renderList($("queue"), queue,
    "Nothing scheduled. Schedule a QC-passed item from the pipeline.",
    (it) => {
      const li = document.createElement("li");
      li.innerHTML = "<span>" + esc(it.title || it.text.slice(0, 60)) +
        "</span><span class='tag'>" + esc(it.scheduled_at) + "</span>";
      return li;
    });
}

async function refreshAnalytics() {
  const data = await api("/api/analytics");
  const s = data.summary;
  setSummary("sum-analytics", s.entries
    ? "7 days: " + s.views_7d + " views · " + s.likes_7d + " likes"
    : "No numbers logged yet");
  $("analytics-summary").textContent = s.entries
    ? "Last 7 days: " + s.views_7d + " views, " + s.likes_7d + " likes, " +
      s.comments_7d + " comments (" + s.entries + " entries)." +
      (s.best_block
        ? " Best posting block: " + s.best_block.start_hour + ":00-" +
          s.best_block.end_hour + ":00 (avg " + s.best_block.avg_views +
          " views, " + s.best_block.samples + " samples)."
        : " Log views against posted items to learn your best posting block.")
    : "No analytics logged yet. Log real view counts after posting - " +
      "nothing here is estimated or invented.";
  renderList($("analytics"), data.rows.slice(0, 20),
    "No entries yet.", (r) => {
      const li = document.createElement("li");
      li.innerHTML = "<span>Post #" + (r.post_id || "-") + " — " + r.views +
        " views, " + r.likes + " likes, " + r.comments + " comments</span>" +
        "<span class='tag'>" + esc(r.recorded_at) + "</span>";
      return li;
    });
}

$("autopilot-toggle").addEventListener("click", async () => {
  const s = await api("/api/settings");
  const on = s.autopilot_enabled === "1";
  if (!on && !confirm("Turn autopilot ON? Due QC-passed items will post " +
      "by themselves, slowly, inside your posting windows.")) return;
  await api("/api/settings", "POST", { autopilot_enabled: on ? 0 : 1 });
  refreshAll();
});
$("save-settings").addEventListener("click", async () => {
  await api("/api/settings", "POST", {
    min_gap_minutes: parseInt($("set-gap").value, 10) || 0,
    max_per_day_per_account: parseInt($("set-maxday").value, 10) || 0,
  });
  alert("Pacing saved.");
});
$("brain-scope").addEventListener("change", fillBrain);
$("save-brain").addEventListener("click", async () => {
  const scope = $("brain-scope").value;
  const body = { account_id: scope ? parseInt(scope, 10) : null };
  ["niche", "hooks", "banned", "windows", "notes"].forEach((f) => {
    body[f] = $("brain-" + f).value;
  });
  await api("/api/brain", "POST", body);
  alert("Brain saved.");
  refreshAll();
});
$("add-topic").addEventListener("submit", async (e) => {
  e.preventDefault();
  await api("/api/topics", "POST", {
    title: $("topic-title").value.trim(),
    summary: $("topic-summary").value.trim(),
  });
  $("topic-title").value = "";
  $("topic-summary").value = "";
  refreshAll();
});
$("add-feed").addEventListener("submit", async (e) => {
  e.preventDefault();
  await api("/api/feeds", "POST", {
    name: $("feed-name").value.trim(),
    url: $("feed-url").value.trim(),
  });
  $("feed-name").value = "";
  $("feed-url").value = "";
  refreshAll();
});
$("add-content").addEventListener("click", async () => {
  const checked = Array.from(
    document.querySelectorAll("#content-accounts input:checked")
  ).map((c) => parseInt(c.value, 10));
  await api("/api/content", "POST", {
    title: $("content-title").value.trim(),
    text: $("content-text").value.trim(),
    account_ids: checked,
  });
  $("content-title").value = "";
  $("content-text").value = "";
  refreshAll();
});
$("add-analytics").addEventListener("click", async () => {
  await api("/api/analytics", "POST", {
    post_id: parseInt($("an-post").value, 10) || null,
    views: parseInt($("an-views").value, 10) || 0,
    likes: parseInt($("an-likes").value, 10) || 0,
    comments: parseInt($("an-comments").value, 10) || 0,
  });
  refreshAll();
});
$("import-analytics").addEventListener("click", async () => {
  const r = await api("/api/analytics/import", "POST",
    { csv: $("an-csv").value });
  alert(r.added + " added, " + r.skipped + " skipped.");
  refreshAll();
});
