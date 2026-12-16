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
  renderV5().catch(() => {});
}

$("add-account").addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = $("acc-name").value.trim();
  const url = $("acc-url").value.trim();
  if (!name || !url) return;
  await api("/api/accounts", "POST", { name, url, category: $("acc-category").value.trim() });
  $("acc-category").value = "";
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

/* ---- v5: sidebar pages, panels, compose extras ---- */
const PAGE_CARDS = {
  home: null, dashboard: null,
  accounts: ["accounts"],
  content: ["compose", "pipeline", "research"],
  analytics: ["analytics", "posts", "notifications"],
  automation: ["autopilot", "brain", "queue", "activity"],
  settings: [], help: [],
};
let currentPage = new URLSearchParams(location.search).get("page") || "home";
if (!(currentPage in PAGE_CARDS)) currentPage = "home";

function openCard(name) {
  const card = document.querySelector('[data-card="' + name + '"]');
  if (!card) return;
  const body = card.querySelector(".card-body");
  if (body.hidden) card.querySelector(".toggle").click();
  card.scrollIntoView({ behavior: "smooth", block: "center" });
}
function showPage(page) {
  currentPage = page;
  document.querySelectorAll(".nav-item").forEach((b) =>
    b.classList.toggle("active", b.dataset.page === page));
  const cards = PAGE_CARDS[page];
  document.querySelectorAll(".card").forEach((c) => {
    c.style.display = (!cards || cards.indexOf(c.dataset.card) >= 0) ? "" : "none";
  });
  document.querySelectorAll("[data-home-only]").forEach((el) => {
    el.style.display = (page === "home" || page === "dashboard") ? "" : "none";
  });
  document.querySelector(".stats").style.display =
    (page === "home" || page === "dashboard") ? "" : "none";
  document.querySelectorAll("[data-panel]").forEach((el) => {
    el.hidden = el.dataset.panel !== page;
  });
  document.querySelector(".content").scrollTop = 0;
}
document.querySelectorAll(".nav-item").forEach((b) =>
  b.addEventListener("click", () => showPage(b.dataset.page)));
document.querySelectorAll("[data-goto]").forEach((b) =>
  b.addEventListener("click", () => {
    showPage(b.dataset.goto);
    if (b.dataset.openCard) setTimeout(() => openCard(b.dataset.openCard), 60);
  }));
$("bell-btn").addEventListener("click", () => { showPage("analytics"); openCard("notifications"); });
$("profile-btn").addEventListener("click", () => showPage("settings"));
$("create-first-post").addEventListener("click", () => { showPage("content"); openCard("compose"); });

const PLATFORMS = [
  ["Facebook", "https://www.facebook.com"], ["Instagram", "https://www.instagram.com"],
  ["X / Twitter", "https://x.com"], ["LinkedIn", "https://www.linkedin.com"],
  ["YouTube", "https://www.youtube.com"], ["TikTok", "https://www.tiktok.com"],
  ["Reddit", "https://www.reddit.com"], ["Pinterest", "https://www.pinterest.com"],
  ["Threads", "https://www.threads.net"], ["Custom site", "https://"],
];
PLATFORMS.forEach(([name, url]) => {
  const b = document.createElement("button");
  b.type = "button"; b.className = "platform-btn"; b.textContent = "+ " + name;
  b.addEventListener("click", () => {
    openCard("accounts");
    $("acc-name").value = name === "Custom site" ? "" : name;
    $("acc-url").value = url;
    $("acc-name").focus();
  });
  $("platform-row").appendChild(b);
});

/* Compose extras: toolbar, char count, hashtags, preview, drag-drop */
function brainWords() {
  const g = brainData.global || {};
  const tags = [];
  (g.niche || "").split(/[\s,]+/).forEach((w) => {
    w = w.replace(/[^A-Za-z0-9]/g, "");
    if (w.length > 3) tags.push("#" + w);
  });
  return [...new Set(tags)].slice(0, 8);
}
function hookScore(text) {
  if (!text.trim()) return 0;
  const first = text.trim().split("\n")[0];
  let score = 30;
  if (first.length <= 80) score += 25;
  if (/[?0-9]/.test(first)) score += 25;
  const banned = ((brainData.global || {}).banned || "").split("\n")
    .map((w) => w.trim().toLowerCase()).filter(Boolean);
  if (banned.some((w) => text.toLowerCase().includes(w))) score -= 40;
  return Math.max(0, Math.min(100, score));
}
function renderCompose() {
  const text = $("post-text").value;
  $("char-count").textContent = text.length + " characters";
  $("char-meter").style.width = Math.min(100, text.length / 2.8) + "%";
  $("hook-meter").style.width = hookScore(text) + "%";
  $("post-preview").textContent = text.trim() || "Start writing in Compose to preview your post.";
  const chips = $("hashtag-chips");
  chips.innerHTML = "";
  brainWords().forEach((t) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "hashtag"; b.textContent = t;
    b.addEventListener("click", () => {
      $("post-text").value = ($("post-text").value + " " + t).trim();
      renderCompose();
    });
    chips.appendChild(b);
  });
}
$("post-text").addEventListener("input", renderCompose);
document.querySelectorAll("[data-fmt]").forEach((b) =>
  b.addEventListener("click", () => {
    const ta = $("post-text"), f = b.dataset.fmt;
    const sel = ta.value.slice(ta.selectionStart, ta.selectionEnd) || "text";
    ta.setRangeText(f + sel + (f.length > 1 ? f : ""), ta.selectionStart, ta.selectionEnd, "end");
    ta.focus(); renderCompose();
  }));
const dz = $("dropzone");
["dragover", "dragenter"].forEach((e) => dz.addEventListener(e, (ev) => {
  ev.preventDefault(); dz.classList.add("over");
}));
["dragleave", "drop"].forEach((e) => dz.addEventListener(e, (ev) => {
  ev.preventDefault(); dz.classList.remove("over");
}));
dz.addEventListener("drop", (ev) => {
  const file = ev.dataTransfer.files[0];
  if (!file) return;
  const dt = new DataTransfer(); dt.items.add(file);
  $("post-media").files = dt.files;
  dz.textContent = "Media ready: " + file.name;
});

/* Panels fed by the same real API data */
async function renderV5() {
  const [status, posts, activity, queue, settings] = await Promise.all([
    api("/api/status"), api("/api/posts"), api("/api/activity"),
    api("/api/queue"), api("/api/settings"),
  ]);
  $("stat-autopilot").textContent = status.autopilot ? "Active" : "Inactive";
  $("welcome-sub").textContent = status.accounts
    ? status.accounts + " account(s) connected · autopilot " +
      (status.autopilot ? "ON" : "OFF") + " · " + queue.length + " scheduled."
    : "No accounts yet — add your first account below to get started.";
  const badge = $("bell-badge");
  badge.hidden = !status.unseen; badge.textContent = status.unseen;
  const brainSet = !!((brainData.global || {}).niche || "").trim();
  $("stat-brain").textContent = brainSet ? "Ready" : "Not set";
  $("step-1").textContent = status.accounts ? "Done" : "";
  $("step-2").textContent = brainSet ? "Done" : "";
  $("step-3").textContent = posts.length ? "Done" : "";
  renderList($("recent-activity"), activity.slice(0, 6), "No activity yet.", (a) => {
    const li = document.createElement("li");
    li.innerHTML = "<div>" + esc(a.message) + "</div><span class='tag'>" + esc(a.created_at) + "</span>";
    return li;
  });
  renderList($("auto-log"), activity.slice(0, 6), "No automated activity yet.", (a) => {
    const li = document.createElement("li");
    li.innerHTML = "<div>" + esc(a.message) + "</div><span class='tag'>" + esc(a.created_at) + "</span>";
    return li;
  });
  $("queue-preview-body").innerHTML = queue.length
    ? queue.slice(0, 3).map((q) =>
        "<div><strong>" + esc(q.title || q.text.slice(0, 50)) + "</strong> · " +
        esc(q.scheduled_at) + "</div>").join("")
    : "Queue is empty. Schedule a QC-passed post and it will preview here.";
  /* Accounts table */
  const sent = {};
  posts.forEach((p) => (p.account_ids || []).forEach((id) => sent[id] = (sent[id] || 0) + 1));
  const maxSent = Math.max(1, ...Object.values(sent));
  const q = ($("acc-search").value || "").toLowerCase();
  const rows = accountCache.filter((a) =>
    !q || (a.name + " " + a.url + " " + (a.category || "")).toLowerCase().includes(q));
  $("acc-table-body").innerHTML = rows.length ? rows.map((a) =>
    "<tr><td><strong>" + esc(a.name) + "</strong><br><span class='tag'>" + esc(a.url) + "</span></td>" +
    "<td><span class='dot" + (a.enabled ? "" : " off") + "'></span>" + (a.enabled ? "Connected" : "Off") + "</td>" +
    "<td>—</td><td>" + esc(a.category || "—") + "</td>" +
    "<td><button class='small' data-t-toggle='" + a.id + "'>" + (a.enabled ? "Turn off" : "Turn on") + "</button></td>" +
    "<td><button class='small' data-t-open='" + a.id + "'>Open</button>" +
    "<button class='small' data-t-cat='" + a.id + "'>Category</button>" +
    "<button class='small danger' data-t-del='" + a.id + "'>Remove</button></td>" +
    "<td>" + (sent[a.id] || 0) + "<div class='usage'><i style='width:" +
      Math.round((sent[a.id] || 0) / maxSent * 100) + "%'></i></div></td></tr>").join("")
    : "<tr><td colspan='7' class='off'>No accounts yet — connect your first account above.</td></tr>";
  const tb = $("acc-table-body");
  tb.querySelectorAll("[data-t-toggle]").forEach((b) => b.addEventListener("click", async () => {
    await api("/api/accounts/" + b.dataset.tToggle + "/toggle", "POST"); refreshAll();
  }));
  tb.querySelectorAll("[data-t-open]").forEach((b) => b.addEventListener("click", () =>
    api("/api/accounts/" + b.dataset.tOpen + "/open", "POST")));
  tb.querySelectorAll("[data-t-cat]").forEach((b) => b.addEventListener("click", async () => {
    const cat = prompt("Category for this account:");
    if (cat === null) return;
    await api("/api/accounts/" + b.dataset.tCat + "/category", "POST", { category: cat });
    refreshAll();
  }));
  tb.querySelectorAll("[data-t-del]").forEach((b) => b.addEventListener("click", async () => {
    if (confirm("Delete this account?")) {
      await api("/api/accounts/" + b.dataset.tDel + "/delete", "POST"); refreshAll();
    }
  }));
  $("acc-health").textContent = accountCache.length
    ? accountCache.filter((a) => a.enabled).length + " of " + accountCache.length +
      " accounts on · " + posts.length + " posts recorded"
    : "No accounts connected yet.";
  /* Content assist */
  const g = brainData.global || {};
  $("assist-niche").textContent = g.niche
    ? "Brain niche: " + g.niche.split("\n")[0]
    : "Set your Brain niche to get on-topic suggestions.";
  const hooks = $("assist-hooks"); hooks.innerHTML = "";
  (g.hooks || "").split("\n").map((h) => h.trim()).filter(Boolean).slice(0, 6)
    .forEach((h) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "hashtag"; b.textContent = h;
      b.addEventListener("click", () => {
        $("post-text").value = h + "\n" + $("post-text").value;
        renderCompose(); openCard("compose");
      });
      hooks.appendChild(b);
    });
  renderCompose();
  /* Automation */
  $("autopilot-switch").checked = settings.autopilot_enabled === "1";
  $("rule-summary").textContent = "Max " + settings.max_per_day_per_account +
    " posts/day per account · min gap " + settings.min_gap_minutes + " min";
  ["creativity", "formality", "tone"].forEach((k) => {
    const el = $("persona-" + k);
    if (document.activeElement !== el) el.value = settings["persona_" + k] || 50;
  });
  $("timeline").innerHTML = queue.length ? queue.map((it) =>
    "<div class='tl-item'><span class='tl-time'>" + esc(it.scheduled_at) + "</span>" +
    "<span>" + esc(it.title || it.text.slice(0, 70)) + "</span>" +
    "<span class='tag'>" + esc(it.stage) + "</span></div>").join("")
    : "<p class='hint'>Nothing scheduled yet — the timeline fills from your queue.</p>";
  $("set-gap-2").value = settings.min_gap_minutes;
  $("set-maxday-2").value = settings.max_per_day_per_account;
}
$("acc-search").addEventListener("input", () => renderV5().catch(() => {}));
$("autopilot-switch").addEventListener("change", async (e) => {
  if (e.target.checked && !confirm("Turn autopilot ON? Due QC-passed items will post by themselves, slowly, inside your posting windows.")) {
    e.target.checked = false; return;
  }
  await api("/api/settings", "POST", { autopilot_enabled: e.target.checked ? 1 : 0 });
  refreshAll();
});
$("save-persona").addEventListener("click", async () => {
  await api("/api/settings", "POST", {
    persona_creativity: parseInt($("persona-creativity").value, 10),
    persona_formality: parseInt($("persona-formality").value, 10),
    persona_tone: parseInt($("persona-tone").value, 10),
  });
  alert("Persona saved.");
});
$("save-settings-2").addEventListener("click", async () => {
  await api("/api/settings", "POST", {
    min_gap_minutes: parseInt($("set-gap-2").value, 10) || 0,
    max_per_day_per_account: parseInt($("set-maxday-2").value, 10) || 0,
  });
  alert("Pacing saved."); refreshAll();
});
showPage(currentPage);
