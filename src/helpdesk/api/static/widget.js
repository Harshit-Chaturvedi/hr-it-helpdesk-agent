(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  const scriptEl = document.currentScript || (function () {
    const scripts = document.getElementsByTagName("script");
    return scripts[scripts.length - 1];
  })();

  const apiUrl = (scriptEl && scriptEl.getAttribute("data-api-url")) || window.location.origin;
  const tokenUrl = scriptEl && scriptEl.getAttribute("data-token-url");
  const HEX_RE = /^#[0-9a-fA-F]{6}$/;
  function safeHex(val, fallback) {
    const s = String(val || "").trim();
    return HEX_RE.test(s) ? s.toLowerCase() : fallback;
  }
  function safeLogoPath(url) {
    const s = String(url || "").trim();
    if (!s || !s.startsWith("/static/") || s.indexOf("..") !== -1 || s.indexOf("\\") !== -1 || s.indexOf("//") !== -1) {
      return null;
    }
    return s;
  }
  const NEUTRAL_BRANDING = {
    assistant_name: "Helpdesk Assistant",
    accent_color: "#334155",
    highlight_color: "#0f766e",
    logo_url: null,
    logo_initial: "H",
    greeting: "Hi! I am your Helpdesk Assistant. Ask about company policies, your leave balance, or IT support.",
    suggested_questions: []
  };
  let titleText = (scriptEl && scriptEl.getAttribute("data-title")) || NEUTRAL_BRANDING.assistant_name;
  let accentColor = safeHex(scriptEl && scriptEl.getAttribute("data-accent"), NEUTRAL_BRANDING.accent_color);
  let highlightColor = safeHex(scriptEl && scriptEl.getAttribute("data-highlight"), NEUTRAL_BRANDING.highlight_color);
  const autoOpen = (scriptEl && scriptEl.getAttribute("data-open")) === "true";

  // Token is held strictly in JS memory (never persisted to browser web storage).
  let activeToken = null;
  let activePersonaLabel = "Not signed in";
  let activeTokenProvider = null;
  let sessionGeneration = 0;

  function svgEl(tag, attrs) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (key) {
        node.setAttribute(key, String(attrs[key]));
      });
    }
    return node;
  }

  function createSamSvg(size, mood) {
    const svg = svgEl("svg", {
      viewBox: "0 0 120 120",
      width: size || 32,
      height: size || 32,
      class: "hd-sam-svg",
      "data-mood": mood || "greeting",
      "aria-hidden": "true"
    });
    // Cozy headphone band + glowing coral antenna
    svg.appendChild(svgEl("path", {
      d: "M22 51 C22 18, 98 18, 98 51",
      fill: "none", stroke: "#2dd4bf", "stroke-width": 5, "stroke-linecap": "round", opacity: 0.95
    }));
    svg.appendChild(svgEl("line", {
      x1: 60, y1: 24, x2: 60, y2: 13,
      stroke: "#94a3b8", "stroke-width": 3.4, "stroke-linecap": "round"
    }));
    svg.appendChild(svgEl("circle", { cx: 60, cy: 10, r: 8.5, fill: "#fb7185", opacity: 0.22 }));
    svg.appendChild(svgEl("circle", { cx: 60, cy: 10, r: 5.6, class: "hd-sam-bulb", fill: "#fb7185" }));
    svg.appendChild(svgEl("circle", { cx: 58, cy: 8, r: 1.9, fill: "#ffffff", opacity: 0.9 }));
    // Headset earcups
    svg.appendChild(svgEl("rect", { x: 10, y: 42, width: 13, height: 27, rx: 6.5, fill: "#0ea5e9" }));
    svg.appendChild(svgEl("rect", { x: 97, y: 42, width: 13, height: 27, rx: 6.5, fill: "#0ea5e9" }));
    // Pearl-white ceramic head + deep glossy visor
    svg.appendChild(svgEl("rect", { x: 19, y: 23, width: 82, height: 60, rx: 29, fill: "#f8fafc", stroke: "#cbd5e1", "stroke-width": 1.4 }));
    svg.appendChild(svgEl("rect", { x: 27, y: 33, width: 66, height: 40, rx: 19, fill: "#0f172a" }));
    svg.appendChild(svgEl("path", {
      d: "M35 41.5 Q56 35 76 39",
      stroke: "#e0f2fe", "stroke-width": 2.4, "stroke-linecap": "round", fill: "none", opacity: 0.22
    }));
    // Luminous sky-cyan eyes + dual catchlights + blush + smile
    svg.appendChild(svgEl("circle", { cx: 46, cy: 52.5, r: 6.3, fill: "#38bdf8" }));
    svg.appendChild(svgEl("circle", { cx: 43.8, cy: 49.7, r: 2.3, fill: "#ffffff" }));
    svg.appendChild(svgEl("circle", { cx: 74, cy: 52.5, r: 6.3, fill: "#38bdf8" }));
    svg.appendChild(svgEl("circle", { cx: 71.8, cy: 49.7, r: 2.3, fill: "#ffffff" }));
    svg.appendChild(svgEl("ellipse", { cx: 36, cy: 61, rx: 5.5, ry: 3, fill: "#fb7185", opacity: 0.55 }));
    svg.appendChild(svgEl("ellipse", { cx: 84, cy: 61, rx: 5.5, ry: 3, fill: "#fb7185", opacity: 0.55 }));
    svg.appendChild(svgEl("path", {
      class: "hd-sam-mouth",
      d: "M51 60.5 Q60 69 69 60.5",
      stroke: "#7dd3fc", "stroke-width": 3, "stroke-linecap": "round", fill: "none"
    }));
    // Ceramic hovering body + minimalist 3-dot status core (no letter)
    svg.appendChild(svgEl("rect", { x: 49, y: 81.5, width: 22, height: 6, rx: 3, fill: "#0ea5e9" }));
    svg.appendChild(svgEl("path", {
      d: "M36 92 C36 86, 84 86, 84 92 L82 104 C81 110, 72 112, 60 112 C48 112, 39 110, 38 104 Z",
      fill: "#f8fafc", stroke: "#cbd5e1", "stroke-width": 1.3
    }));
    svg.appendChild(svgEl("rect", { x: 45.5, y: 95, width: 29, height: 10.5, rx: 5.25, fill: "#0f172a" }));
    svg.appendChild(svgEl("circle", { cx: 53.5, cy: 100.25, r: 2.1, fill: "#2dd4bf" }));
    svg.appendChild(svgEl("circle", { cx: 60, cy: 100.25, r: 2.1, fill: "#38bdf8" }));
    svg.appendChild(svgEl("circle", { cx: 66.5, cy: 100.25, r: 2.1, fill: "#fb7185" }));
    return svg;
  }

  function setSamMood(svg, mood) {
    if (!svg) {
      return;
    }
    svg.setAttribute("data-mood", mood);
    const bulb = svg.querySelector(".hd-sam-bulb");
    const mouth = svg.querySelector(".hd-sam-mouth");
    if (bulb) {
      bulb.setAttribute("fill", mood === "error" ? "#e11d48" : mood === "thinking" ? "#f59e0b" : mood === "happy" ? "#2dd4bf" : "#fb7185");
    }
    if (mouth) {
      mouth.setAttribute("d", mood === "error" ? "M51 65 Q60 58 69 65" : mood === "thinking" ? "M53 62 L67 62" : "M51 60 Q60 67 69 60");
    }
  }

  const style = document.createElement("style");
  style.textContent = `
    .hd-widget-root { font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; position: fixed; bottom: 20px; right: 20px; z-index: 99999; display: flex; flex-direction: column; align-items: flex-end; }
    .hd-launcher { background: ${accentColor}; color: #f8fafc; border: 2px solid ${highlightColor}; border-radius: 999px; padding: 8px 16px 8px 10px; font-size: 13.5px; font-weight: 700; cursor: pointer; box-shadow: 0 10px 26px rgba(15, 23, 42, 0.28); display: inline-flex; align-items: center; gap: 8px; transition: transform 0.16s ease, box-shadow 0.16s ease; }
    .hd-launcher:hover { transform: translateY(-2px); box-shadow: 0 14px 32px rgba(15, 23, 42, 0.34); }
    .hd-launcher:focus-visible, .hd-close:focus-visible, .hd-send:focus-visible, .hd-copy:focus-visible { outline: 2.5px solid ${highlightColor}; outline-offset: 2px; }
    .hd-panel { width: 380px; max-width: calc(100vw - 28px); height: 520px; max-height: calc(100vh - 96px); background: #ffffff; border: 1px solid #e2e8f0; border-radius: 18px; box-shadow: 0 20px 44px rgba(15, 23, 42, 0.24); display: none; flex-direction: column; overflow: hidden; margin-bottom: 12px; }
    .hd-panel.hd-open { display: flex; }
    .hd-header { background: linear-gradient(135deg, ${accentColor} 0%, #0f172a 70%, #115e59 100%); color: #f8fafc; padding: 12px 14px; display: flex; justify-content: space-between; align-items: center; gap: 10px; }
    .hd-header-brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
    .hd-header-avatar { width: 34px; height: 34px; border-radius: 10px; background: rgba(255,255,255,0.12); display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
    .hd-header-title { font-size: 14px; font-weight: 800; line-height: 1.2; }
    .hd-header-sub { font-size: 11px; opacity: 0.88; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 240px; }
    .hd-close { background: rgba(255,255,255,0.12); border: none; color: #ffffff; width: 28px; height: 28px; border-radius: 999px; font-size: 17px; cursor: pointer; line-height: 1; display: flex; align-items: center; justify-content: center; }
    .hd-close:hover { background: rgba(255,255,255,0.22); }
    .hd-messages { flex: 1; padding: 14px; overflow-y: auto; background: #f1f5f9; display: flex; flex-direction: column; gap: 10px; }
    .hd-msg-wrap { display: flex; flex-direction: column; gap: 4px; min-width: 0; max-width: 88%; }
    .hd-wrap-user { align-self: flex-end; align-items: flex-end; }
    .hd-wrap-bot, .hd-wrap-err { align-self: flex-start; align-items: flex-start; }
    .hd-msg { padding: 9px 12px; border-radius: 14px; font-size: 13px; line-height: 1.45; min-width: 0; max-width: 100%; box-sizing: border-box; word-break: break-word; box-shadow: 0 1px 2px rgba(15,23,42,0.06); }
    .hd-msg-user { background: ${accentColor}; color: #f8fafc; border-bottom-right-radius: 4px; }
    .hd-msg-bot { background: #ffffff; color: #0f172a; border: 1px solid #e2e8f0; border-bottom-left-radius: 4px; }
    .hd-msg-bot code { background: #f1f5f9; border: 1px solid #e2e8f0; padding: 1px 4px; border-radius: 4px; font-size: 0.9em; }
    .hd-table-wrap { width: 100%; max-width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; margin: 8px 0; border: 1px solid #cbd5e1; border-radius: 8px; }
    .hd-table { width: 100%; min-width: 440px; border-collapse: collapse; font-size: 12px; line-height: 1.35; }
    .hd-table th, .hd-table td { padding: 6px 8px; text-align: left; border-bottom: 1px solid #e2e8f0; vertical-align: top; overflow-wrap: normal; word-break: normal; }
    .hd-table th.hd-col-nowrap, .hd-table td.hd-col-nowrap { white-space: nowrap; min-width: 82px; }
    .hd-table th.hd-col-wide, .hd-table td.hd-col-wide { min-width: 180px; }
    .hd-table th { background: #f1f5f9; color: #0f172a; font-weight: 700; white-space: nowrap; }
    .hd-table tbody tr:last-child td { border-bottom: none; }
    .hd-msg-err { background: #fff1f2; color: #9f1239; border: 1px solid #fecdd3; border-bottom-left-radius: 4px; }
    .hd-meta { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
    .hd-cite { font-size: 10.5px; font-weight: 600; background: #ccfbf1; color: #115e59; padding: 2px 7px; border-radius: 999px; }
    .hd-copy { background: transparent; border: 1px solid #cbd5e1; color: #475569; border-radius: 999px; padding: 1px 7px; font-size: 10.5px; font-weight: 600; cursor: pointer; }
    .hd-copy:hover { border-color: ${highlightColor}; color: #0f172a; }
    .hd-form { display: flex; gap: 8px; padding: 10px; border-top: 1px solid #e2e8f0; background: #ffffff; }
    .hd-input { flex: 1; border: 1px solid #cbd5e1; border-radius: 10px; padding: 8px 11px; font-size: 13px; background: #f8fafc; color: #0f172a; outline: none; }
    .hd-input:focus { border-color: ${highlightColor}; background: #ffffff; }
    .hd-send { background: ${accentColor}; color: #ffffff; border: none; border-radius: 10px; padding: 8px 14px; font-size: 13px; font-weight: 700; cursor: pointer; }
    .hd-send:disabled { opacity: 0.6; cursor: not-allowed; }
    .hd-sam-svg[data-mood="thinking"] { animation: hd-bob 1s ease-in-out infinite; }
    @keyframes hd-bob { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-2px); } }
    @media (prefers-reduced-motion: reduce) {
      .hd-launcher, .hd-sam-svg[data-mood="thinking"] { animation: none !important; transition: none !important; }
    }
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

  const headerBrand = document.createElement("div");
  headerBrand.className = "hd-header-brand";
  const headerAvatar = document.createElement("div");
  headerAvatar.className = "hd-header-avatar";
  const headerMascot = createSamSvg(28, "greeting");
  headerAvatar.appendChild(headerMascot);

  const headerInfo = document.createElement("div");
  const headerTitle = document.createElement("div");
  headerTitle.className = "hd-header-title";
  headerTitle.textContent = titleText;
  const headerSub = document.createElement("div");
  headerSub.className = "hd-header-sub";
  headerSub.textContent = activePersonaLabel;
  headerInfo.appendChild(headerTitle);
  headerInfo.appendChild(headerSub);

  headerBrand.appendChild(headerAvatar);
  headerBrand.appendChild(headerInfo);

  const closeBtn = document.createElement("button");
  closeBtn.className = "hd-close";
  closeBtn.type = "button";
  closeBtn.setAttribute("aria-label", "Close chat");
  closeBtn.textContent = "×";
  header.appendChild(headerBrand);
  header.appendChild(closeBtn);

  const suggestionsEl = document.createElement("div");
  suggestionsEl.className = "hd-suggestions";
  suggestionsEl.style.cssText = "display:flex;gap:6px;padding:8px 10px 0;overflow-x:auto;flex-shrink:0;";

  const messagesEl = document.createElement("div");
  messagesEl.className = "hd-messages";
  messagesEl.setAttribute("role", "log");
  messagesEl.setAttribute("aria-live", "polite");

  const form = document.createElement("form");
  form.className = "hd-form";
  const input = document.createElement("input");
  input.className = "hd-input";
  input.type = "text";
  input.maxLength = 4000;
  input.placeholder = "Ask a question...";
  input.setAttribute("aria-label", "Ask a question");
  input.autocomplete = "off";
  const sendBtn = document.createElement("button");
  sendBtn.className = "hd-send";
  sendBtn.type = "submit";
  sendBtn.textContent = "Send";
  form.appendChild(input);
  form.appendChild(sendBtn);

  panel.appendChild(header);
  panel.appendChild(suggestionsEl);
  panel.appendChild(messagesEl);
  panel.appendChild(form);

  const launcher = document.createElement("button");
  launcher.className = "hd-launcher";
  launcher.type = "button";
  launcher.setAttribute("aria-label", "Open Helpdesk Assistant chat");
  launcher.appendChild(createSamSvg(26, "greeting"));
  const launcherLabel = document.createElement("span");
  launcherLabel.textContent = "Helpdesk";
  launcher.appendChild(launcherLabel);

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

  function isTableSeparatorLine(line) {
    return /^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?\s*$/.test(line);
  }

  function parseTableRow(line) {
    let trimmed = line.trim();
    if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
    if (trimmed.endsWith("|")) trimmed = trimmed.slice(0, -1);
    return trimmed.split("|").map(function (c) { return c.trim(); });
  }

  function renderRichMarkdown(parent, rawText) {
    const lines = String(rawText || "").replace(/\r\n/g, "\n").split("\n");
    let i = 0;
    let lastWasText = false;
    while (i < lines.length) {
      const line = lines[i];
      if (i + 1 < lines.length && line.indexOf("|") !== -1 && isTableSeparatorLine(lines[i + 1])) {
        const headers = parseTableRow(line);
        i += 2;
        const wrap = document.createElement("div");
        wrap.className = "hd-table-wrap";
        const table = document.createElement("table");
        table.className = "hd-table";
        const thead = document.createElement("thead");
        const hrow = document.createElement("tr");
        const colClasses = headers.map(function (h) {
          const hLower = String(h || "").toLowerCase();
          if (/\b(description|issue|details|notes|summary|reason|policy)\b/.test(hLower)) return "hd-col-wide";
          if (/\b(id|ticket|priority|status|severity|sla|code|date|role|employee)\b/.test(hLower)) return "hd-col-nowrap";
          return "";
        });
        headers.forEach(function (h, idx) {
          const th = document.createElement("th");
          if (colClasses[idx]) th.className = colClasses[idx];
          renderInlineFormatted(th, h);
          hrow.appendChild(th);
        });
        thead.appendChild(hrow);
        table.appendChild(thead);
        const tbody = document.createElement("tbody");
        while (i < lines.length && lines[i].trim() !== "" && lines[i].indexOf("|") !== -1) {
          const cells = parseTableRow(lines[i]);
          const tr = document.createElement("tr");
          headers.forEach(function (_h, idx) {
            const td = document.createElement("td");
            if (colClasses[idx]) td.className = colClasses[idx];
            renderInlineFormatted(td, cells[idx] !== undefined ? cells[idx] : "");
            tr.appendChild(td);
          });
          tbody.appendChild(tr);
          i += 1;
        }
        table.appendChild(tbody);
        wrap.appendChild(table);
        parent.appendChild(wrap);
        lastWasText = false;
        continue;
      }
      if (lastWasText) parent.appendChild(document.createElement("br"));
      renderInlineFormatted(parent, line.replace(/^\s*[-*]\s+/, "• "));
      lastWasText = true;
      i += 1;
    }
  }

  function extractCitations(text) {
    const list = [];
    const seen = new Set();
    String(text || "").split("\n").forEach(function (line) {
      const m = line.match(/^\s*(?:sources?|citations?)\s*:\s*(.+)$/i);
      if (m) {
        m[1].split(/[;|,]/).forEach(function (part) {
          const clean = part.trim().replace(/^[-•*]\s*/, "").replace(/[`*]/g, "");
          if (clean && clean.length <= 80 && !seen.has(clean.toLowerCase())) {
            seen.add(clean.toLowerCase());
            list.push(clean);
          }
        });
      }
    });
    return list.slice(0, 3);
  }

  function appendMessage(text, kind) {
    const wrap = document.createElement("div");
    wrap.className = "hd-msg-wrap " + (kind === "user" ? "hd-wrap-user" : kind === "error" ? "hd-wrap-err" : "hd-wrap-bot");

    const bubble = document.createElement("div");
    bubble.className = "hd-msg " + (kind === "user" ? "hd-msg-user" : kind === "error" ? "hd-msg-err" : "hd-msg-bot");
    const rawText = String(text || "");
    if (kind === "bot") {
      // Render simple markdown formatting using DOM nodes + textContent only (no raw HTML sinks).
      renderRichMarkdown(bubble, rawText);
    } else {
      bubble.textContent = rawText;
    }
    wrap.appendChild(bubble);

    if (kind === "bot" && rawText.trim()) {
      const meta = document.createElement("div");
      meta.className = "hd-meta";
      extractCitations(rawText).forEach(function (cite) {
        const chip = document.createElement("span");
        chip.className = "hd-cite";
        chip.textContent = cite;
        meta.appendChild(chip);
      });
      const copyBtn = document.createElement("button");
      copyBtn.className = "hd-copy";
      copyBtn.type = "button";
      copyBtn.textContent = "Copy";
      copyBtn.addEventListener("click", async function () {
        try {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(rawText);
          }
          copyBtn.textContent = "Copied!";
          window.setTimeout(function () { copyBtn.textContent = "Copy"; }, 1400);
        } catch (_err) {
          copyBtn.textContent = "Error";
        }
      });
      meta.appendChild(copyBtn);
      wrap.appendChild(meta);
    }

    messagesEl.appendChild(wrap);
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
    setSamMood("thinking");
    if (!activeToken) {
      const tokRes = await refreshToken(myGen);
      if (tokRes.stale || myGen !== sessionGeneration) {
        return;
      }
      if (!tokRes.ok) {
        setSamMood("error");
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
      setSamMood("error");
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
        setSamMood("error");
        appendMessage(tokRes.error || "Your session token expired.", "error");
        return;
      }
      setSamMood("error");
      appendMessage("Your session token has expired or is invalid. Please refresh your session.", "error");
      return;
    }

    if (resp.status === 429) {
      const retryAfter = resp.headers.get("Retry-After");
      const suffix = retryAfter ? " Try again in " + retryAfter + "s." : "";
      setSamMood("error");
      appendMessage("Rate limit reached." + suffix, "error");
      return;
    }

    if (resp.status >= 500) {
      setSamMood("error");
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
      setSamMood("error");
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
      setSamMood("error");
      appendMessage("Received an invalid response from the Helpdesk server.", "error");
      return;
    }
    if (myGen !== sessionGeneration) {
      return;
    }
    setSamMood("happy");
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

  function applyBranding(raw) {
    const cfg = raw && typeof raw === "object" ? raw : NEUTRAL_BRANDING;
    accentColor = safeHex(cfg.accent_color, NEUTRAL_BRANDING.accent_color);
    highlightColor = safeHex(cfg.highlight_color, NEUTRAL_BRANDING.highlight_color);
    const name = String(cfg.assistant_name || NEUTRAL_BRANDING.assistant_name).trim();
    titleText = name;
    header.style.background = accentColor;
    launcher.style.background = accentColor;
    sendBtn.style.background = accentColor;
    headerTitle.textContent = name;
    panel.setAttribute("aria-label", name);
    launcherLabel.textContent = name;
    launcher.setAttribute("aria-label", "Open " + name + " chat");

    headerAvatar.textContent = "";
    const logoPath = safeLogoPath(cfg.logo_url);
    if (logoPath) {
      const img = document.createElement("img");
      img.src = apiUrl.replace(/\/$/, "") + logoPath;
      img.alt = name;
      img.style.cssText = "width:28px;height:28px;border-radius:999px;object-fit:cover;";
      headerAvatar.appendChild(img);
    } else {
      const init = document.createElement("span");
      init.textContent = String(cfg.logo_initial || NEUTRAL_BRANDING.logo_initial).slice(0, 2).toUpperCase();
      init.style.cssText = "font-weight:800;font-size:13px;color:#ffffff;";
      headerAvatar.appendChild(init);
    }

    suggestionsEl.textContent = "";
    const qs = Array.isArray(cfg.suggested_questions) ? cfg.suggested_questions : [];
    qs.slice(0, 4).forEach(function (qText) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.textContent = String(qText);
      chip.style.cssText = "white-space:nowrap;flex-shrink:0;border:1px solid #cbd5e1;background:#ffffff;color:#0f172a;border-radius:999px;padding:4px 10px;font-size:11.5px;cursor:pointer;";
      chip.addEventListener("click", function () {
        input.value = String(qText);
        form.dispatchEvent(new Event("submit", { cancelable: true }));
      });
      suggestionsEl.appendChild(chip);
    });

    if (messagesEl.children.length === 0 && cfg.greeting) {
      appendMessage(String(cfg.greeting), "bot");
    }
  }

  async function fetchAndApplyBranding(myGen) {
    if (!activeToken) {
      applyBranding(NEUTRAL_BRANDING);
      return;
    }
    try {
      const resp = await fetch(apiUrl.replace(/\/$/, "") + "/branding", {
        method: "GET",
        headers: { "Authorization": "Bearer " + activeToken }
      });
      if (myGen !== sessionGeneration) return;
      if (!resp.ok) {
        applyBranding(NEUTRAL_BRANDING);
        return;
      }
      const data = await resp.json();
      if (myGen !== sessionGeneration) return;
      applyBranding(data);
    } catch (_err) {
      if (myGen === sessionGeneration) {
        applyBranding(NEUTRAL_BRANDING);
      }
    }
  }

  window.HelpdeskWidget = {
    setSession: function (token, label, tokenProvider) {
      sessionGeneration += 1;
      activeToken = token || null;
      activePersonaLabel = label || "Authenticated";
      if (typeof tokenProvider === "function") {
        activeTokenProvider = tokenProvider;
      }
      headerSub.textContent = activePersonaLabel;
      setSamMood("greeting");
      fetchAndApplyBranding(sessionGeneration);
    },
    clearMessages: function () {
      sessionGeneration += 1;
      messagesEl.textContent = "";
      setSamMood("greeting");
    },
    open: function () {
      panel.classList.add("hd-open");
    },
    appendSystemNotice: function (text) {
      appendMessage(text, "bot");
    }
  };
})();
