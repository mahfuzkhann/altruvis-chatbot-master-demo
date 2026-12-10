/*
 * static/widget.js - the floating chat bubble. ONE file, no libraries.
 *
 * Works in two ways:
 *   1) On your own page:   <script src="http://localhost:8000/widget.js"></script>
 *   2) As an overlay on ANY website (bookmarklet) - see overlay/bookmarklet.txt
 *
 * Optional: add ?autoopen=1 to the script URL to open the chat automatically (nice for Loom).
 */
(function () {
  // Guard: never load twice on the same page (clicking the bookmarklet twice would duplicate it).
  if (window.__altruvisChatLoaded) return;
  window.__altruvisChatLoaded = true;

  // Find the server address from this script's own URL, so the same file works anywhere.
  var scriptEl = document.currentScript;
  var scriptUrl = new URL(scriptEl.src, location.href);
  var API_BASE = scriptUrl.origin;
  var AUTO_OPEN = scriptUrl.searchParams.get("autoopen") === "1";

  var history = [];      // the conversation so far: [{role:"user"|"assistant", content:"..."}]
  var busy = false;      // true while we wait for the server (prevents double-sending)

  // Pick black or white text depending on how dark the brand colour is.
  function textOn(hex) {
    var h = hex.replace("#", "");
    if (h.length === 3) h = h.split("").map(function (c) { return c + c; }).join("");
    var r = parseInt(h.substr(0, 2), 16), g = parseInt(h.substr(2, 2), 16), b = parseInt(h.substr(4, 2), 16);
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.62 ? "#111111" : "#ffffff";
  }

  fetch(API_BASE + "/api/config")
    .then(function (r) { return r.json(); })
    .then(build)
    .catch(function (e) { console.error("[Altruvis widget] cannot reach server:", e); });

  function build(cfg) {
    // SHADOW DOM: a private bubble the host website's CSS cannot touch (and ours cannot leak out).
    // This is why the widget looks identical on every prospect's site.
    var host = document.createElement("div");
    host.style.cssText = "all:initial;position:fixed;z-index:2147483647;bottom:0;right:0;";
    var root = host.attachShadow({ mode: "open" });

    root.innerHTML =
      "<style>" +
      ":host{--brand:" + cfg.brand_color + ";--on-brand:" + textOn(cfg.brand_color) + ";}" +
      "*{box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;}" +
      ".fab{position:fixed;bottom:20px;right:20px;width:60px;height:60px;border-radius:50%;border:none;cursor:pointer;" +
      "background:var(--brand);color:var(--on-brand);box-shadow:0 6px 20px rgba(0,0,0,.25);display:flex;align-items:center;justify-content:center;transition:transform .15s;}" +
      ".fab:hover{transform:scale(1.07);}" +
      ".panel{position:fixed;bottom:92px;right:20px;width:min(380px,calc(100vw - 32px));height:min(560px,calc(100vh - 120px));" +
      "background:#fff;border-radius:16px;box-shadow:0 12px 40px rgba(0,0,0,.28);display:none;flex-direction:column;overflow:hidden;}" +
      ".panel.open{display:flex;}" +
      ".head{background:var(--brand);color:var(--on-brand);padding:14px 16px;}" +
      ".head b{display:block;font-size:16px;}" +
      ".head span{font-size:12px;opacity:.85;}" +
      ".msgs{flex:1;overflow-y:auto;padding:14px;background:#f5f6f8;display:flex;flex-direction:column;gap:8px;}" +
      ".m{max-width:82%;padding:9px 13px;border-radius:14px;font-size:14px;line-height:1.45;white-space:pre-wrap;word-wrap:break-word;}" +
      ".m.bot{background:#fff;color:#1f2430;align-self:flex-start;border-bottom-left-radius:4px;box-shadow:0 1px 2px rgba(0,0,0,.08);}" +
      ".m.user{background:var(--brand);color:var(--on-brand);align-self:flex-end;border-bottom-right-radius:4px;}" +
      ".typing{color:#7a8090;font-style:italic;}" +
      ".foot{padding:10px;background:#fff;border-top:1px solid #e6e8ee;}" +
      ".row{display:flex;gap:8px;}" +
      "input{flex:1;border:1px solid #d5d8e0;border-radius:22px;padding:10px 14px;font-size:14px;outline:none;color:#111;background:#fff;}" +
      "input:focus{border-color:var(--brand);}" +
      ".send{border:none;background:var(--brand);color:var(--on-brand);border-radius:22px;padding:0 16px;font-size:14px;cursor:pointer;}" +
      ".send:disabled{opacity:.5;cursor:default;}" +
      ".note{font-size:11px;color:#8a8fa0;margin-top:6px;text-align:center;}" +
      "</style>" +
      '<button class="fab" aria-label="Open chat">' +
      '<svg width="28" height="28" viewBox="0 0 24 24" fill="currentColor"><path d="M4 4h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H8l-4 4V6a2 2 0 0 1 2-2z"/></svg></button>' +
      '<div class="panel"><div class="head"><b></b><span>Online 24/7 &middot; AI assistant</span></div>' +
      '<div class="msgs"></div>' +
      '<div class="foot"><div class="row"><input type="text" maxlength="1000" placeholder="Type your message..." />' +
      '<button class="send">Send</button></div><div class="note"></div></div></div>';

    // textContent (not innerHTML) for all text from the server: stops anyone injecting HTML/scripts.
    root.querySelector(".head b").textContent = cfg.bot_name + " \u00b7 " + cfg.business_name;
    root.querySelector(".note").textContent = cfg.privacy_note;

    var fab = root.querySelector(".fab"), panel = root.querySelector(".panel");
    var msgs = root.querySelector(".msgs"), input = root.querySelector("input"), sendBtn = root.querySelector(".send");

    function addMsg(text, who) {
      var d = document.createElement("div");
      d.className = "m " + who;
      d.textContent = text;
      msgs.appendChild(d);
      msgs.scrollTop = msgs.scrollHeight;
      return d;
    }

    function toggle(open) {
      panel.classList.toggle("open", open);
      if (open) input.focus();
    }

    function send() {
      var text = input.value.trim();
      if (!text || busy) return;
      busy = true; sendBtn.disabled = true; input.value = "";
      addMsg(text, "user");
      history.push({ role: "user", content: text });
      var typing = addMsg("typing...", "bot typing");

      fetch(API_BASE + "/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ messages: history.slice(-20), page_url: location.href })
      })
        .then(function (r) {
          if (!r.ok) throw new Error("HTTP " + r.status);
          return r.json();
        })
        .then(function (data) {
          typing.remove();
          addMsg(data.reply, "bot");
          history.push({ role: "assistant", content: data.reply });
        })
        .catch(function () {
          typing.remove();
          addMsg("Sorry, something went wrong. Please try again.", "bot");
          history.pop();   // remove the unanswered question so history stays valid
        })
        .finally(function () { busy = false; sendBtn.disabled = false; input.focus(); });
    }

    fab.addEventListener("click", function () { toggle(!panel.classList.contains("open")); });
    sendBtn.addEventListener("click", send);
    input.addEventListener("keydown", function (e) { if (e.key === "Enter") send(); });

    addMsg(cfg.welcome_message, "bot");      // shown only; not sent to the server as history
    document.body.appendChild(host);
    if (AUTO_OPEN) setTimeout(function () { toggle(true); }, 1200);
  }
})();