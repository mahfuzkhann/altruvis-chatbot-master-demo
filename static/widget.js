/*
 * static/widget.js - the floating chat assistant. ONE file, no libraries.
 *   On a page:   <script src="http://localhost:8000/widget.js"></script>
 *   Overlay:     see overlay/bookmarklet.txt        Optional: ?autoopen=1 opens it automatically.
 * Page API: window.altruvisChat.open() / .ask("question")
 */
(function () {
  if (window.__altruvisChatLoaded) return;          // never load twice on one page
  window.__altruvisChatLoaded = true;

  var scriptUrl = new URL(document.currentScript.src, location.href);
  var API = scriptUrl.origin, AUTO_OPEN = scriptUrl.searchParams.get("autoopen") === "1";
  var history = [], busy = false;

  function textOn(hex) {                              // black or white text, whichever is readable on the brand colour
    var h = hex.replace("#", ""); if (h.length === 3) h = h.split("").map(function (c) { return c + c; }).join("");
    var r = parseInt(h.substr(0, 2), 16), g = parseInt(h.substr(2, 2), 16), b = parseInt(h.substr(4, 2), 16);
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.62 ? "#111" : "#fff";
  }

  fetch(API + "/api/config").then(function (r) { return r.json(); }).then(build)
    .catch(function (e) { console.error("[chat widget] cannot reach server:", e); });

  // Logo: a speech bubble with a sparkle (AI), drawn as SVG so it stays sharp at any size.
  var MARK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#fff" d="M5 3.5h14a3 3 0 0 1 3 3v8.5a3 3 0 0 1-3 3h-7.6L6.8 21.5V18H5a3 3 0 0 1-3-3V6.5a3 3 0 0 1 3-3z"/>' +
             '<path class="sp" d="M12 6.6l1.15 2.85 2.85 1.15-2.85 1.15L12 14.6l-1.15-2.85L8 10.6l2.85-1.15z"/></svg>';
  var SPARK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#fff" d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9zM18.5 15l.9 2.1 2.1.9-2.1.9-.9 2.1-.9-2.1-2.1-.9 2.1-.9z"/></svg>';

  function build(cfg) {
    var host = document.createElement("div");
    host.style.cssText = "all:initial;position:fixed;z-index:2147483647;bottom:0;right:0;";
    var root = host.attachShadow({ mode: "open" });   // Shadow DOM: the host site's CSS cannot touch the widget
    root.innerHTML = '<style>' +
      ':host{--b:' + cfg.brand_color + ';--on:' + textOn(cfg.brand_color) + ';}' +
      '*{box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Roboto,Helvetica,Arial,sans-serif;}' +
      'button{font:inherit;cursor:pointer;border:0;}' +
      '.grad{background:var(--b);background:linear-gradient(145deg,var(--b),color-mix(in srgb,var(--b) 68%,#000));}' +
      '.sp{fill:var(--b)}' +
      '.fab{position:fixed;right:22px;bottom:22px;display:flex;align-items:center;gap:10px;height:58px;padding:0 6px 0 6px;border-radius:29px;color:var(--on);' +
      'box-shadow:0 10px 30px rgba(0,0,0,.22),0 2px 6px rgba(0,0,0,.12);transition:transform .2s;animation:pop .5s cubic-bezier(.2,.9,.3,1.2);}' +
      '.fab:hover{transform:translateY(-2px) scale(1.02);}' +
      '.fab svg{width:46px;height:46px;padding:9px;flex:none}.fab .lbl{font-size:14px;font-weight:600;padding-right:16px;white-space:nowrap}' +
      '.fab.open .lbl{display:none}.fab.open{padding:0;width:58px;justify-content:center}' +
      '.panel{position:fixed;right:22px;bottom:96px;width:min(392px,calc(100vw - 24px));height:min(620px,calc(100vh - 124px));background:#fff;border-radius:22px;' +
      'box-shadow:0 24px 70px rgba(0,0,0,.28),0 0 0 1px rgba(0,0,0,.05);display:none;flex-direction:column;overflow:hidden;}' +
      '.panel.open{display:flex;animation:rise .28s cubic-bezier(.2,.8,.2,1);}' +
      '.head{display:flex;align-items:center;gap:12px;padding:14px 14px 14px 16px;border-bottom:1px solid #eee;background:rgba(255,255,255,.92);}' +
      '.av{width:38px;height:38px;border-radius:12px;flex:none;display:flex;align-items:center;justify-content:center}.av svg{width:22px;height:22px}' +
      '.ti{flex:1;min-width:0}.ti b{display:block;font-size:15px;color:#1d1d1f;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
      '.ti span{font-size:12px;color:#6e6e73;display:flex;align-items:center;gap:6px}.ti i{width:7px;height:7px;border-radius:50%;background:#30d158;display:inline-block}' +
      '.ib{width:32px;height:32px;border-radius:50%;background:#f2f2f4;color:#515154;display:flex;align-items:center;justify-content:center;font-size:16px}.ib:hover{background:#e6e6ea}' +
      '.msgs{flex:1;overflow-y:auto;padding:18px 16px 8px;display:flex;flex-direction:column;gap:10px;scroll-behavior:smooth}' +
      '.m{max-width:84%;padding:10px 14px;border-radius:18px;font-size:14.5px;line-height:1.5;white-space:pre-wrap;word-wrap:break-word;animation:fade .25s ease}' +
      '.m.bot{background:#f2f2f4;color:#1d1d1f;align-self:flex-start;border-bottom-left-radius:6px}' +
      '.m.user{color:var(--on);align-self:flex-end;border-bottom-right-radius:6px}.m a{color:inherit;text-decoration:underline}' +
      '.dots{display:flex;gap:4px;padding:14px 16px}.dots u{width:7px;height:7px;border-radius:50%;background:#a1a1a6;animation:blink 1.2s infinite}' +
      '.dots u:nth-child(2){animation-delay:.2s}.dots u:nth-child(3){animation-delay:.4s}' +
      '.starters{display:flex;flex-wrap:wrap;gap:8px;padding:2px 16px 12px}' +
      '.st{background:#fff;border:1px solid #d2d2d7;color:#1d1d1f;border-radius:16px;padding:8px 13px;font-size:13px}.st:hover{border-color:var(--b);color:var(--b)}' +
      '.foot{padding:10px 14px 12px;border-top:1px solid #eee}.row{display:flex;gap:8px;align-items:center;background:#f2f2f4;border-radius:24px;padding:4px 4px 4px 16px}' +
      'input{flex:1;border:0;background:transparent;font-size:15px;outline:none;color:#1d1d1f;min-width:0;padding:8px 0}' +
      '.send{width:36px;height:36px;border-radius:50%;color:var(--on);display:flex;align-items:center;justify-content:center;font-size:18px;flex:none}.send:disabled{opacity:.35;cursor:default}' +
      '.note{font-size:11px;color:#86868b;margin-top:8px;text-align:center}' +
      'button:focus-visible{outline:2px solid var(--b);outline-offset:2px}input:focus-visible{outline:none}.row:focus-within{box-shadow:0 0 0 2px var(--b)}' +
      '@keyframes pop{from{transform:scale(.6);opacity:0}}@keyframes rise{from{transform:translateY(14px) scale(.98);opacity:0}}' +
      '@keyframes fade{from{opacity:0;transform:translateY(6px)}}@keyframes blink{0%,60%,100%{opacity:.25}30%{opacity:1}}' +
      '@media(max-width:480px){.panel{right:12px;bottom:90px;height:calc(100vh - 110px)}.fab{right:14px;bottom:14px}}' +
      '@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;scroll-behavior:auto!important}}' +
      '</style>' +
      '<button class="fab grad" aria-label="Open chat">' + MARK + '<span class="lbl"></span></button>' +
      '<div class="panel" role="dialog" aria-label="Chat assistant"><div class="head"><div class="av grad">' + SPARK + '</div>' +
      '<div class="ti"><b></b><span><i></i>AI assistant, online</span></div>' +
      '<button class="ib rs" aria-label="Start a new chat" title="New chat">&#8635;</button><button class="ib cl" aria-label="Close chat">&#10005;</button></div>' +
      '<div class="msgs" aria-live="polite"></div>' +
      '<div class="foot"><div class="row"><input type="text" maxlength="1000" placeholder="Message" aria-label="Your message"/>' +
      '<button class="send grad" aria-label="Send">&#8593;</button></div><div class="note"></div></div></div>';

    var $ = function (s) { return root.querySelector(s); };
    var fab = $(".fab"), panel = $(".panel"), msgs = $(".msgs"), input = $("input"), send = $(".send");
    $(".lbl").textContent = cfg.launcher_label || "Ask a question";
    $(".ti b").textContent = cfg.bot_name;           // textContent, never innerHTML: nobody can inject HTML
    $(".note").textContent = cfg.privacy_note;

    function linkify(el, text) {                       // turn emails and links into safe <a> elements
      var re = /(https?:\/\/[^\s]+|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})/g, last = 0, m;
      while ((m = re.exec(text))) {
        var t = m[0].replace(/[.,;:!?)]+$/, ""), a = document.createElement("a");
        el.appendChild(document.createTextNode(text.slice(last, m.index)));
        a.textContent = t; a.href = t.indexOf("@") > 0 && t.indexOf("http") !== 0 ? "mailto:" + t : t;
        a.target = "_blank"; a.rel = "noopener"; el.appendChild(a); last = m.index + t.length; re.lastIndex = last;
      }
      el.appendChild(document.createTextNode(text.slice(last)));
    }
    function add(text, who) {
      var d = document.createElement("div"); d.className = "m " + who;
      if (who === "user") d.classList.add("grad");
      linkify(d, text); msgs.appendChild(d); msgs.scrollTop = msgs.scrollHeight; return d;
    }
    function typing() {
      var d = document.createElement("div"); d.className = "m bot dots"; d.innerHTML = "<u></u><u></u><u></u>";
      msgs.appendChild(d); msgs.scrollTop = msgs.scrollHeight; return d;
    }
    var starters = null;
    function start() {
      msgs.innerHTML = ""; history = []; add(cfg.welcome_message, "bot");
      if (cfg.starter_questions && cfg.starter_questions.length) {
        starters = document.createElement("div"); starters.className = "starters";
        cfg.starter_questions.forEach(function (q) {
          var b = document.createElement("button"); b.className = "st"; b.textContent = q;
          b.addEventListener("click", function () { ask(q); }); starters.appendChild(b);
        });
        msgs.appendChild(starters);
      }
    }
    function toggle(open) {
      panel.classList.toggle("open", open); fab.classList.toggle("open", open);
      fab.setAttribute("aria-label", open ? "Close chat" : "Open chat"); if (open) input.focus();
    }
    function ask(text) {
      if (busy || !text.trim()) return;
      busy = true; send.disabled = true; input.value = "";
      if (starters) { starters.remove(); starters = null; }
      add(text, "user"); history.push({ role: "user", content: text });
      var t = typing();
      fetch(API + "/api/chat", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ messages: history.slice(-20), page_url: location.href }) })
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function (d) { t.remove(); add(d.reply, "bot"); history.push({ role: "assistant", content: d.reply }); })
        .catch(function () { t.remove(); add("Sorry, something went wrong. Please try again.", "bot"); history.pop(); })
        .finally(function () { busy = false; send.disabled = false; input.focus(); });
    }

    fab.addEventListener("click", function () { toggle(!panel.classList.contains("open")); });
    $(".cl").addEventListener("click", function () { toggle(false); });
    $(".rs").addEventListener("click", function () { if (!busy) start(); });
    send.addEventListener("click", function () { ask(input.value); });
    input.addEventListener("keydown", function (e) { if (e.key === "Enter") ask(input.value); });
    root.addEventListener("keydown", function (e) { if (e.key === "Escape") toggle(false); });

    window.altruvisChat = { open: function () { toggle(true); }, ask: function (q) { toggle(true); ask(q); } };
    start(); document.body.appendChild(host);
    if (AUTO_OPEN) setTimeout(function () { toggle(true); }, 1200);
  }
})();