(function () {
  "use strict";

  const scriptEl = document.currentScript || (function () {
    const scripts = document.getElementsByTagName("script");
    return scripts[scripts.length - 1];
  })();

  const apiUrl = (scriptEl && scriptEl.getAttribute("data-api-url")) || window.location.origin;
  const tokenUrl = scriptEl && scriptEl.getAttribute("data-token-url");
  const titleText = (scriptEl && scriptEl.getAttribute("data-title")) || "HR & IT Helpdesk";
  const accentColor = (scriptEl && scriptEl.getAttribute("data-accent")) || "#2563eb";
  const autoOpen = (scriptEl && scriptEl.getAttribute("data-open")) === "true";

  // Token is held strictly in JS memory (never persisted to browser web storage).
  let activeToken = null;
  let activePersonaLabel = "Not signed in";
  let activeTokenProvider = null;
  let sessionGeneration = 0;

  const style = document.createElement("style");
  style.textContent = `
    .hd-widget-root { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; position: fixed; bottom: 20px; right: 20px; z-index: 99999; }
    .hd-launcher { background: ${accentColor}; color: #fff; border: none; border-radius: 999px; padding: 12px 18px; font-size: 14px; font-weight: 600; cursor: pointer; box-shadow: 0 8px 24px rgba(15, 23, 42, 0.22); }
    .hd-panel { width: 370px; max-width: calc(100vw - 32px); height: 500px; max-height: calc(100vh - 90px); background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; box-shadow: 0 18px 40px rgba(15, 23, 42, 0.22); display: none; flex-direction: column; overflow: hidden; margin-bottom: 12px; }
    .hd-panel.hd-open { display: flex; }
    .hd-header { background: ${accentColor}; color: #fff; padding: 12px 14px; display: flex; justify-content: space-between; align-items: center; }
    .hd-header-title { font-size: 14px; font-weight: 700; }
    .hd-header-sub { font-size: 11px; opacity: 0.9; margin-top: 2px; }
    .hd-close { background: transparent; border: none; color: #fff; font-size: 18px; cursor: pointer; line-height: 1; }
    .hd-messages { flex: 1; padding: 12px; overflow-y: auto; background: #f8fafc; display: flex; flex-direction: column; gap: 10px; }
    .hd-msg { max-width: 86%; padding: 9px 12px; border-radius: 12px; font-size: 13px; line-height: 1.45; white-space: pre-wrap; word-break: break-word; }
    .hd-msg-user { align-self: flex-end; background: ${accentColor}; color: #fff; border-bottom-right-radius: 4px; }
    .hd-msg-bot { align-self: flex-start; background: #fff; color: #0f172a; border: 1px solid #e2e8f0; border-bottom-left-radius: 4px; }
    .hd-msg-err { align-self: flex-start; background: #fef2f2; color: #991b1b; border: 1px solid #fecaca; border-bottom-left-radius: 4px; }
    .hd-form { display: flex; gap: 8px; padding: 10px; border-top: 1px solid #e2e8f0; background: #fff; }
    .hd-input { flex: 1; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 10px; font-size: 13px; outline: none; }
    .hd-input:focus { border-color: ${accentColor}; }
    .hd-send { background: ${accentColor}; color: #fff; border: none; border-radius: 8px; padding: 8px 14px; font-size: 13px; font-weight: 600; cursor: pointer; }
    .hd-send:disabled { opacity: 0.6; cursor: not-allowed; }
  `;
  document.head.appendChild(style);

  const root = document.createElement("div");
  root.className = "hd-widget-root";

  const panel = document.createElement("div");
  panel.className = "hd-panel" + (autoOpen ? " hd-open" : "");
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", titleText);

  const header = document.createElement("div");
  header.className = "hd-header";

  const headerInfo = document.createElement("div");
  const headerTitle = document.createElement("div");
  headerTitle.className = "hd-header-title";
  headerTitle.textContent = titleText;
  const headerSub = document.createElement("div");
  headerSub.className = "hd-header-sub";
  headerSub.textContent = activePersonaLabel;
  headerInfo.appendChild(headerTitle);
  headerInfo.appendChild(headerSub);

  const closeBtn = document.createElement("button");
  closeBtn.className = "hd-close";
  closeBtn.type = "button";
  closeBtn.setAttribute("aria-label", "Close chat");
  closeBtn.textContent = "×";
  header.appendChild(headerInfo);
  header.appendChild(closeBtn);

  const messagesEl = document.createElement("div");
  messagesEl.className = "hd-messages";

  const form = document.createElement("form");
  form.className = "hd-form";
  const input = document.createElement("input");
  input.className = "hd-input";
  input.type = "text";
  input.placeholder = "Ask about policies, leave, or IT tickets...";
  input.autocomplete = "off";
  const sendBtn = document.createElement("button");
  sendBtn.className = "hd-send";
  sendBtn.type = "submit";
  sendBtn.textContent = "Send";
  form.appendChild(input);
  form.appendChild(sendBtn);

  panel.appendChild(header);
  panel.appendChild(messagesEl);
  panel.appendChild(form);

  const launcher = document.createElement("button");
  launcher.className = "hd-launcher";
  launcher.type = "button";
  launcher.textContent = "Helpdesk Chat";

  root.appendChild(panel);
  root.appendChild(launcher);
  document.body.appendChild(root);

  function renderInlineFormatted(parent, line) {
    const tokenRe = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
    let lastIdx = 0;
    let match;
    while ((match = tokenRe.exec(line)) !== null) {
      if (match.index > lastIdx) {
        parent.appendChild(document.createTextNode(line.slice(lastIdx, match.index)));
      }
      const raw = match[0];
      let el;
      if (raw.startsWith("**") && raw.endsWith("**")) {
        el = document.createElement("strong");
        el.textContent = raw.slice(2, -2);
      } else if (raw.startsWith("*") && raw.endsWith("*")) {
        el = document.createElement("em");
        el.textContent = raw.slice(1, -1);
      } else {
        el = document.createElement("code");
        el.textContent = raw.slice(1, -1);
      }
      parent.appendChild(el);
      lastIdx = match.index + raw.length;
    }
    if (lastIdx < line.length) {
      parent.appendChild(document.createTextNode(line.slice(lastIdx)));
    }
  }

  function appendMessage(text, kind) {
    const bubble = document.createElement("div");
    bubble.className = "hd-msg " + (kind === "user" ? "hd-msg-user" : kind === "error" ? "hd-msg-err" : "hd-msg-bot");
    const rawText = String(text || "");
    if (kind === "bot") {
      // Render simple markdown formatting using DOM nodes + textContent only (no raw HTML).
      const lines = rawText.split("\n");
      lines.forEach(function (line, idx) {
        if (idx > 0) {
          bubble.appendChild(document.createElement("br"));
        }
        const normalized = line.replace(/^\s*[-*]\s+/, "• ");
        renderInlineFormatted(bubble, normalized);
      });
    } else {
      bubble.textContent = rawText;
    }
    messagesEl.appendChild(bubble);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return bubble;
  }

  async function refreshToken(expectedGen) {
    if (activeTokenProvider) {
      let data;
      try {
        data = await activeTokenProvider();
      } catch (_err) {
        return { ok: false, error: "Unable to renew your session token. Please try again." };
      }
      if (expectedGen !== undefined && expectedGen !== sessionGeneration) {
        return { ok: false, stale: true };
      }
      if (data && data.token) {
        activeToken = data.token;
        if (data.label) {
          activePersonaLabel = data.label;
          headerSub.textContent = activePersonaLabel;
        }
        return { ok: true, token: activeToken };
      }
      return { ok: false, error: "Token renewal failed. Please refresh your session." };
    }
    if (!tokenUrl) {
      return { ok: false, error: "Your session is not authenticated. Please sign in." };
    }
    let resp;
    try {
      resp = await fetch(tokenUrl, { method: "POST", headers: { "Content-Type": "application/json" } });
    } catch (_err) {
      return { ok: false, error: "Unable to reach the token endpoint. Please try again." };
    }
    if (expectedGen !== undefined && expectedGen !== sessionGeneration) {
      return { ok: false, stale: true };
    }
    if (!resp.ok) {
      return { ok: false, error: "Failed to obtain a session token (" + resp.status + ")." };
    }
    let data;
    try {
      data = await resp.json();
    } catch (_err) {
      return { ok: false, error: "Invalid token response from server." };
    }
    if (expectedGen !== undefined && expectedGen !== sessionGeneration) {
      return { ok: false, stale: true };
    }
    if (data && data.token) {
      activeToken = data.token;
      if (data.label) {
        activePersonaLabel = data.label;
        headerSub.textContent = activePersonaLabel;
      }
      return { ok: true, token: activeToken };
    }
    return { ok: false, error: "Token response did not include a valid token." };
  }

  async function sendChat(query, retried, requestGen) {
    const myGen = requestGen !== undefined ? requestGen : sessionGeneration;
    if (!activeToken) {
      const tokRes = await refreshToken(myGen);
      if (tokRes.stale || myGen !== sessionGeneration) {
        return;
      }
      if (!tokRes.ok) {
        appendMessage(tokRes.error || "Authentication failed.", "error");
        return;
      }
    }

    let resp;
    try {
      resp = await fetch(apiUrl.replace(/\/$/, "") + "/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": "Bearer " + activeToken
        },
        body: JSON.stringify({ query: query })
      });
    } catch (_err) {
      if (myGen !== sessionGeneration) {
        return;
      }
      appendMessage("Unable to reach the Helpdesk server. Please check your connection and try again.", "error");
      return;
    }

    if (myGen !== sessionGeneration) {
      return;
    }

    if (resp.status === 401) {
      if (!retried && (activeTokenProvider || tokenUrl)) {
        activeToken = null;
        const tokRes = await refreshToken(myGen);
        if (tokRes.stale || myGen !== sessionGeneration) {
          return;
        }
        if (tokRes.ok) {
          return sendChat(query, true, myGen);
        }
        appendMessage(tokRes.error || "Your session token expired.", "error");
        return;
      }
      appendMessage("Your session token has expired or is invalid. Please refresh your session.", "error");
      return;
    }

    if (resp.status === 429) {
      const retryAfter = resp.headers.get("Retry-After");
      const suffix = retryAfter ? " Try again in " + retryAfter + "s." : "";
      appendMessage("Rate limit reached." + suffix, "error");
      return;
    }

    if (resp.status >= 500) {
      appendMessage("Helpdesk service is temporarily unavailable. Please try again shortly.", "error");
      return;
    }

    if (!resp.ok) {
      let detail = "Request failed (" + resp.status + ").";
      try {
        const errData = await resp.json();
        if (errData && errData.detail) {
          detail = String(errData.detail);
        }
      } catch (_e) {}
      if (myGen !== sessionGeneration) {
        return;
      }
      appendMessage(detail, "error");
      return;
    }

    let data;
    try {
      data = await resp.json();
    } catch (_err) {
      if (myGen !== sessionGeneration) {
        return;
      }
      appendMessage("Received an invalid response from the Helpdesk server.", "error");
      return;
    }
    if (myGen !== sessionGeneration) {
      return;
    }
    appendMessage((data && data.response) || "", "bot");
  }

  launcher.addEventListener("click", function () {
    panel.classList.toggle("hd-open");
    if (panel.classList.contains("hd-open")) {
      input.focus();
    }
  });

  closeBtn.addEventListener("click", function () {
    panel.classList.remove("hd-open");
  });

  form.addEventListener("submit", async function (e) {
    e.preventDefault();
    const query = input.value.trim();
    if (!query) {
      return;
    }
    input.value = "";
    appendMessage(query, "user");
    sendBtn.disabled = true;
    try {
      await sendChat(query, false, sessionGeneration);
    } finally {
      sendBtn.disabled = false;
      input.focus();
    }
  });

  window.HelpdeskWidget = {
    setSession: function (token, label, tokenProvider) {
      sessionGeneration += 1;
      activeToken = token || null;
      activePersonaLabel = label || "Authenticated";
      if (typeof tokenProvider === "function") {
        activeTokenProvider = tokenProvider;
      }
      headerSub.textContent = activePersonaLabel;
    },
    clearMessages: function () {
      sessionGeneration += 1;
      messagesEl.textContent = "";
    },
    open: function () {
      panel.classList.add("hd-open");
    },
    appendSystemNotice: function (text) {
      appendMessage(text, "bot");
    }
  };
})();
