(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const THEME_STORAGE_KEY = "samy_portal_theme";
  const AVATAR_CLASSES = [
    "avatar-indigo",
    "avatar-teal",
    "avatar-coral",
    "avatar-amber",
    "avatar-plum",
    "avatar-slate"
  ];

  // State held strictly in JS memory. Tokens are NEVER written to web storage.
  const state = {
    apiUrl: "",
    companyId: "samy_web_technologies",
    companyName: "SAMY WEB TECHNOLOGIES",
    personas: [],
    token: null,
    expiresIn: 0,
    activeEmployeeId: null,
    activePersona: null,
    sessionGeneration: 0,
    sending: false,
    content: null,
    mascotEl: null,
    headerMascotEl: null
  };

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function svgEl(tag, attrs) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (key) {
        node.setAttribute(key, String(attrs[key]));
      });
    }
    return node;
  }

  function createSamMascot(mood, sizePx) {
    const size = sizePx || 72;
    const currentMood = mood || "greeting";
    const uid = "sam-" + Math.random().toString(36).slice(2, 8);
    const svg = svgEl("svg", {
      viewBox: "0 0 120 120",
      width: size,
      height: size,
      class: "sam-svg",
      "data-mood": currentMood,
      role: "img",
      "aria-label": "Sam, SAMY helpdesk assistant"
    });

    const defs = svgEl("defs");
    function addLinear(id, stops, x2, y2) {
      const g = svgEl("linearGradient", { id: id, x1: "0%", y1: "0%", x2: x2 || "0%", y2: y2 || "100%" });
      stops.forEach(function (st) {
        g.appendChild(svgEl("stop", { offset: st[0], "stop-color": st[1] }));
      });
      defs.appendChild(g);
    }
    addLinear(uid + "-shell", [["0%", "#ffffff"], ["60%", "#f1f5f9"], ["100%", "#cbd5e1"]], "0%", "100%");
    addLinear(uid + "-side", [["0%", "#e2e8f0"], ["100%", "#94a3b8"]], "100%", "100%");
    addLinear(uid + "-visor", [["0%", "#0f172a"], ["65%", "#172554"], ["100%", "#0c1528"]], "0%", "100%");
    addLinear(uid + "-accent", [["0%", "#2dd4bf"], ["100%", "#0284c7"]], "100%", "100%");
    addLinear(uid + "-eye", [["0%", "#7dd3fc"], ["100%", "#22d3ee"]], "0%", "100%");

    const glowGrad = svgEl("radialGradient", { id: uid + "-glow", cx: "50%", cy: "50%", r: "50%" });
    glowGrad.appendChild(svgEl("stop", { offset: "0%", "stop-color": "#38bdf8", "stop-opacity": 0.45 }));
    glowGrad.appendChild(svgEl("stop", { offset: "100%", "stop-color": "#38bdf8", "stop-opacity": 0 }));
    defs.appendChild(glowGrad);

    const cheekGrad = svgEl("radialGradient", { id: uid + "-cheek", cx: "50%", cy: "50%", r: "50%" });
    cheekGrad.appendChild(svgEl("stop", { offset: "0%", "stop-color": "#fda4af", "stop-opacity": 0.9 }));
    cheekGrad.appendChild(svgEl("stop", { offset: "100%", "stop-color": "#fb7185", "stop-opacity": 0 }));
    defs.appendChild(cheekGrad);

    const orbGrad = svgEl("radialGradient", { id: uid + "-orb", cx: "35%", cy: "30%", r: "70%" });
    orbGrad.appendChild(svgEl("stop", { offset: "0%", "stop-color": "#fecdd3" }));
    orbGrad.appendChild(svgEl("stop", { offset: "55%", "stop-color": "#fb7185" }));
    orbGrad.appendChild(svgEl("stop", { offset: "100%", "stop-color": "#e11d48" }));
    defs.appendChild(orbGrad);
    svg.appendChild(defs);

    // Soft hovering ground shadow
    svg.appendChild(svgEl("ellipse", {
      cx: 60, cy: 115, rx: 26, ry: 3.4, fill: "#0f172a", opacity: 0.16
    }));

    // Headphone band
    svg.appendChild(svgEl("path", {
      d: "M22 51 C22 18, 98 18, 98 51",
      fill: "none", stroke: "url(#" + uid + "-accent)", "stroke-width": 5,
      "stroke-linecap": "round", opacity: 0.95
    }));

    // Antenna stem + glossy coral orb
    svg.appendChild(svgEl("line", {
      x1: 60, y1: 24, x2: 60, y2: 13,
      stroke: "#94a3b8", "stroke-width": 3.4, "stroke-linecap": "round"
    }));
    svg.appendChild(svgEl("circle", {
      cx: 60, cy: 10, r: 8.5, fill: "#fb7185", opacity: 0.22
    }));
    svg.appendChild(svgEl("circle", {
      cx: 60, cy: 10, r: 5.6, class: "sam-antenna-bulb", fill: "url(#" + uid + "-orb)"
    }));
    svg.appendChild(svgEl("circle", {
      cx: 58, cy: 8, r: 1.9, fill: "#ffffff", opacity: 0.9
    }));

    // Sculpted headset earcups
    svg.appendChild(svgEl("rect", {
      x: 10, y: 42, width: 13, height: 27, rx: 6.5, fill: "url(#" + uid + "-accent)"
    }));
    svg.appendChild(svgEl("rect", {
      x: 12.5, y: 47, width: 4, height: 17, rx: 2, fill: "#e0f2fe", opacity: 0.65
    }));
    svg.appendChild(svgEl("rect", {
      x: 97, y: 42, width: 13, height: 27, rx: 6.5, fill: "url(#" + uid + "-accent)"
    }));
    svg.appendChild(svgEl("rect", {
      x: 103.5, y: 47, width: 4, height: 17, rx: 2, fill: "#e0f2fe", opacity: 0.65
    }));

    // Ceramic rounded head shell + specular highlight + chin bevel
    svg.appendChild(svgEl("rect", {
      x: 19, y: 23, width: 82, height: 60, rx: 29,
      fill: "url(#" + uid + "-shell)", stroke: "#cbd5e1", "stroke-width": 1.4
    }));
    svg.appendChild(svgEl("ellipse", {
      cx: 60, cy: 29.5, rx: 24, ry: 3.8, fill: "#ffffff", opacity: 0.88
    }));
    svg.appendChild(svgEl("path", {
      d: "M36 77 Q60 81 84 77",
      stroke: "#94a3b8", "stroke-width": 1.4, fill: "none",
      "stroke-linecap": "round", opacity: 0.35
    }));

    // Deep glossy glass visor + glare
    svg.appendChild(svgEl("rect", {
      x: 27, y: 33, width: 66, height: 40, rx: 19, fill: "url(#" + uid + "-visor)"
    }));
    svg.appendChild(svgEl("rect", {
      x: 28.5, y: 34.5, width: 63, height: 37, rx: 17.5,
      fill: "none", stroke: "#38bdf8", "stroke-width": 1.2, opacity: 0.32
    }));
    svg.appendChild(svgEl("path", {
      d: "M35 41.5 Q56 35 76 39",
      stroke: "#e0f2fe", "stroke-width": 2.4, "stroke-linecap": "round",
      fill: "none", opacity: 0.22
    }));
    svg.appendChild(svgEl("ellipse", {
      cx: 40, cy: 39.2, rx: 5.5, ry: 1.9, fill: "#e0f2fe",
      opacity: 0.26, transform: "rotate(-10 40 39.2)"
    }));

    // Friendly eyebrows
    const browsGroup = svgEl("g", { class: "sam-brows" });
    browsGroup.appendChild(svgEl("path", {
      class: "sam-brow-left",
      d: "M40 43 Q45.5 39.8 51 43",
      stroke: "#7dd3fc", "stroke-width": 1.9, "stroke-linecap": "round",
      fill: "none", opacity: 0.55
    }));
    browsGroup.appendChild(svgEl("path", {
      class: "sam-brow-right",
      d: "M69 43 Q74.5 39.8 80 43",
      stroke: "#7dd3fc", "stroke-width": 1.9, "stroke-linecap": "round",
      fill: "none", opacity: 0.55
    }));
    svg.appendChild(browsGroup);

    // Expressive luminous eyes with dual catchlights
    const eyesGroup = svgEl("g", { class: "sam-eyes" });
    eyesGroup.appendChild(svgEl("circle", { cx: 46, cy: 52.5, r: 9.5, fill: "url(#" + uid + "-glow)" }));
    eyesGroup.appendChild(svgEl("circle", { cx: 46, cy: 52.5, r: 6.3, fill: "url(#" + uid + "-eye)" }));
    eyesGroup.appendChild(svgEl("circle", { cx: 43.8, cy: 49.7, r: 2.3, fill: "#ffffff" }));
    eyesGroup.appendChild(svgEl("circle", { cx: 48.6, cy: 55.1, r: 1.2, fill: "#e0f2fe" }));
    eyesGroup.appendChild(svgEl("circle", { cx: 74, cy: 52.5, r: 9.5, fill: "url(#" + uid + "-glow)" }));
    eyesGroup.appendChild(svgEl("circle", { cx: 74, cy: 52.5, r: 6.3, fill: "url(#" + uid + "-eye)" }));
    eyesGroup.appendChild(svgEl("circle", { cx: 71.8, cy: 49.7, r: 2.3, fill: "#ffffff" }));
    eyesGroup.appendChild(svgEl("circle", { cx: 76.6, cy: 55.1, r: 1.2, fill: "#e0f2fe" }));
    svg.appendChild(eyesGroup);

    // Happy crescent eyes
    const happyEyes = svgEl("g", { class: "sam-eyes-happy", opacity: currentMood === "happy" ? 1 : 0 });
    happyEyes.appendChild(svgEl("path", {
      d: "M40 53 Q46 46 52 53",
      stroke: "#7dd3fc", "stroke-width": 3.4, "stroke-linecap": "round", fill: "none"
    }));
    happyEyes.appendChild(svgEl("path", {
      d: "M68 53 Q74 46 80 53",
      stroke: "#7dd3fc", "stroke-width": 3.4, "stroke-linecap": "round", fill: "none"
    }));
    svg.appendChild(happyEyes);
    if (currentMood === "happy") {
      eyesGroup.setAttribute("opacity", "0");
    }

    // Warm rosy blush cheeks
    svg.appendChild(svgEl("ellipse", {
      cx: 36, cy: 61, rx: 6.2, ry: 3.8, fill: "url(#" + uid + "-cheek)"
    }));
    svg.appendChild(svgEl("ellipse", {
      cx: 84, cy: 61, rx: 6.2, ry: 3.8, fill: "url(#" + uid + "-cheek)"
    }));

    // Bright friendly smile
    svg.appendChild(svgEl("path", {
      class: "sam-mouth",
      d: moodMouthPath(currentMood),
      stroke: currentMood === "error" ? "#fb7185" : currentMood === "confused" ? "#fbbf24" : "#7dd3fc",
      "stroke-width": 3,
      "stroke-linecap": "round",
      fill: "none"
    }));

    // Sleek neck collar
    svg.appendChild(svgEl("rect", {
      x: 49, y: 81.5, width: 22, height: 6, rx: 3, fill: "url(#" + uid + "-accent)"
    }));

    // Ceramic rounded hovering body (no letter!)
    svg.appendChild(svgEl("path", {
      d: "M36 92 C36 86, 84 86, 84 92 L82 104 C81 110, 72 112, 60 112 C48 112, 39 110, 38 104 Z",
      fill: "url(#" + uid + "-shell)", stroke: "#cbd5e1", "stroke-width": 1.3
    }));
    svg.appendChild(svgEl("path", {
      d: "M43 92 Q60 89 77 92",
      stroke: "#ffffff", "stroke-width": 2, "stroke-linecap": "round", fill: "none", opacity: 0.9
    }));

    // Minimalist chest status core (glowing pill + 3 dots)
    svg.appendChild(svgEl("rect", {
      x: 45.5, y: 95, width: 29, height: 10.5, rx: 5.25, fill: "#0f172a"
    }));
    svg.appendChild(svgEl("rect", {
      x: 46.3, y: 95.8, width: 27.4, height: 8.9, rx: 4.45,
      fill: "none", stroke: "#38bdf8", "stroke-width": 0.9, opacity: 0.45
    }));
    svg.appendChild(svgEl("circle", { cx: 53.5, cy: 100.25, r: 2.1, fill: "#2dd4bf" }));
    svg.appendChild(svgEl("circle", { cx: 60, cy: 100.25, r: 2.1, fill: "#38bdf8" }));
    svg.appendChild(svgEl("circle", { cx: 66.5, cy: 100.25, r: 2.1, fill: "#fb7185" }));

    // Left resting arm
    svg.appendChild(svgEl("circle", { cx: 34, cy: 93.5, r: 4, fill: "url(#" + uid + "-side)" }));
    svg.appendChild(svgEl("path", {
      d: "M33 94 Q24 98 22.5 104",
      fill: "none", stroke: "url(#" + uid + "-shell)", "stroke-width": 7, "stroke-linecap": "round"
    }));
    svg.appendChild(svgEl("circle", { cx: 22.5, cy: 104.5, r: 4.8, fill: "url(#" + uid + "-accent)" }));

    // Right cheerful waving arm
    const waveGroup = svgEl("g", { class: "sam-wave-hand" });
    waveGroup.appendChild(svgEl("circle", { cx: 86, cy: 93.5, r: 4, fill: "url(#" + uid + "-side)" }));
    waveGroup.appendChild(svgEl("path", {
      d: "M87 94 Q96 90 99 81",
      fill: "none", stroke: "url(#" + uid + "-shell)", "stroke-width": 7, "stroke-linecap": "round"
    }));
    waveGroup.appendChild(svgEl("circle", { cx: 99.5, cy: 79.5, r: 5.2, fill: "url(#" + uid + "-accent)" }));
    waveGroup.appendChild(svgEl("circle", { cx: 97.8, cy: 77.8, r: 1.6, fill: "#e0f2fe", opacity: 0.85 }));
    svg.appendChild(waveGroup);

    return svg;
  }

  function moodMouthPath(mood) {
    if (mood === "happy") {
      return "M48 59 Q60 70 72 59";
    }
    if (mood === "thinking") {
      return "M55 62.5 Q60 65.5 65 62.5";
    }
    if (mood === "confused") {
      return "M51 63 Q56 59 61 63 T69 61";
    }
    if (mood === "error") {
      return "M51 65 Q60 58 69 65";
    }
    return "M51 60.5 Q60 69.5 69 60.5";
  }

  function setMascotMood(mood) {
    [state.mascotEl, state.headerMascotEl].forEach(function (svg) {
      if (!svg) {
        return;
      }
      svg.setAttribute("data-mood", mood);
      const mouth = svg.querySelector(".sam-mouth");
      if (mouth) {
        mouth.setAttribute("d", moodMouthPath(mood));
        mouth.setAttribute(
          "stroke",
          mood === "error" ? "#fb7185" : mood === "confused" ? "#f59e0b" : "#5eead4"
        );
      }
      const eyes = svg.querySelector(".sam-eyes");
      const happyEyes = svg.querySelector(".sam-eyes-happy");
      if (eyes && happyEyes) {
        eyes.setAttribute("opacity", mood === "happy" ? "0" : "1");
        happyEyes.setAttribute("opacity", mood === "happy" ? "1" : "0");
      }
      const browR = svg.querySelector(".sam-brow-right");
      if (browR) {
        browR.setAttribute(
          "d",
          mood === "confused" ? "M69 40 Q74 37 79 42" : "M69 43 Q74 40 79 43"
        );
      }
    });
  }

  function initialsFor(name) {
    const parts = String(name || "?").trim().split(/\s+/).filter(Boolean);
    if (parts.length === 0) {
      return "?";
    }
    if (parts.length === 1) {
      return parts[0].slice(0, 2).toUpperCase();
    }
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  function avatarClassFor(id) {
    const s = String(id || "");
    let hash = 0;
    for (let i = 0; i < s.length; i += 1) {
      hash = (hash * 31 + s.charCodeAt(i)) % AVATAR_CLASSES.length;
    }
    return AVATAR_CLASSES[hash];
  }

  function roleLabel(role) {
    if (role === "hr") {
      return "HR";
    }
    if (role === "it_admin") {
      return "IT Admin";
    }
    return "Employee";
  }

  function getSavedTheme() {
    try {
      const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
      if (saved === "dark" || saved === "light") {
        return saved;
      }
    } catch (_err) {}
    return "light";
  }

  function applyTheme(theme) {
    const next = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", next);
    const btn = document.getElementById("themeToggleBtn");
    if (btn) {
      btn.setAttribute("aria-label", next === "dark" ? "Switch to light mode" : "Switch to dark mode");
      btn.textContent = next === "dark" ? "☀" : "☾";
    }
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, next);
    } catch (_err) {}
  }

  function renderInlineFormatted(parent, line) {
    const tokenRe = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
    let lastIdx = 0;
    let match;
    while ((match = tokenRe.exec(line)) !== null) {
      if (match.index > lastIdx) {
        parent.appendChild(document.createTextNode(line.slice(lastIdx, match.index)));
      }
      const raw = match[0];
      let node;
      if (raw.startsWith("**") && raw.endsWith("**")) {
        node = document.createElement("strong");
        node.textContent = raw.slice(2, -2);
      } else if (raw.startsWith("*") && raw.endsWith("*")) {
        node = document.createElement("em");
        node.textContent = raw.slice(1, -1);
      } else {
        node = document.createElement("code");
        node.textContent = raw.slice(1, -1);
      }
      parent.appendChild(node);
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
    if (trimmed.startsWith("|")) {
      trimmed = trimmed.slice(1);
    }
    if (trimmed.endsWith("|")) {
      trimmed = trimmed.slice(0, -1);
    }
    return trimmed.split("|").map(function (cell) {
      return cell.trim();
    });
  }

  function renderRichMarkdown(parent, rawText) {
    const lines = String(rawText || "").replace(/\r\n/g, "\n").split("\n");
    let i = 0;
    let lastWasText = false;

    while (i < lines.length) {
      const line = lines[i];
      if (
        i + 1 < lines.length &&
        line.indexOf("|") !== -1 &&
        isTableSeparatorLine(lines[i + 1])
      ) {
        const headers = parseTableRow(line);
        i += 2;
        const wrap = el("div", "chat-table-wrap");
        const table = el("table", "chat-table");
        const thead = document.createElement("thead");
        const hrow = document.createElement("tr");
        const colClasses = headers.map(function (hText) {
          const hLower = String(hText || "").toLowerCase();
          if (/\b(description|issue|details|notes|summary|reason|policy)\b/.test(hLower)) {
            return "chat-col-wide";
          }
          if (/\b(id|ticket|priority|status|severity|sla|code|date|role|employee)\b/.test(hLower)) {
            return "chat-col-nowrap";
          }
          return "";
        });
        headers.forEach(function (hText, colIdx) {
          const th = document.createElement("th");
          if (colClasses[colIdx]) {
            th.className = colClasses[colIdx];
          }
          renderInlineFormatted(th, hText);
          hrow.appendChild(th);
        });
        thead.appendChild(hrow);
        table.appendChild(thead);

        const tbody = document.createElement("tbody");
        while (i < lines.length && lines[i].trim() !== "" && lines[i].indexOf("|") !== -1) {
          const cells = parseTableRow(lines[i]);
          const tr = document.createElement("tr");
          headers.forEach(function (_h, colIdx) {
            const td = document.createElement("td");
            if (colClasses[colIdx]) {
              td.className = colClasses[colIdx];
            }
            renderInlineFormatted(td, cells[colIdx] !== undefined ? cells[colIdx] : "");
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

      if (lastWasText) {
        parent.appendChild(document.createElement("br"));
      }
      renderInlineFormatted(parent, line.replace(/^\s*[-*]\s+/, "• "));
      lastWasText = true;
      i += 1;
    }
  }

  function extractCitations(text) {
    const citations = [];
    const seen = new Set();
    const lines = String(text || "").split("\n");
    lines.forEach(function (line) {
      const srcLine = line.match(/^\s*(?:sources?|citations?|references?)\s*:\s*(.+)$/i);
      if (srcLine) {
        srcLine[1].split(/[;|,]/).forEach(function (part) {
          const cleaned = part.trim().replace(/^[-•*]\s*/, "").replace(/[`*]/g, "");
          if (cleaned && cleaned.length <= 90 && !seen.has(cleaned.toLowerCase())) {
            seen.add(cleaned.toLowerCase());
            citations.push(cleaned);
          }
        });
      }
    });
    const bracketRe = /\[([^\]]+\.(?:md|txt)(?:\s*[—\-:]\s*[^\]]+)?)\]/gi;
    let m;
    while ((m = bracketRe.exec(String(text || ""))) !== null) {
      const cleaned = m[1].trim();
      if (cleaned && !seen.has(cleaned.toLowerCase())) {
        seen.add(cleaned.toLowerCase());
        citations.push(cleaned);
      }
    }
    return citations.slice(0, 3);
  }

  async function fetchDemoToken(employeeId) {
    const resp = await fetch("/api/demo-token", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        company_id: state.companyId,
        employee_id: employeeId
      })
    });
    if (!resp.ok) {
      return null;
    }
    return await resp.json();
  }

  async function apiFetch(path, options, retried, expectedGen) {
    const myGen = expectedGen !== undefined ? expectedGen : state.sessionGeneration;
    if (!state.token) {
      const tokData = await fetchDemoToken(state.activeEmployeeId);
      if (myGen !== state.sessionGeneration) {
        return { stale: true };
      }
      if (!tokData || !tokData.token) {
        return { ok: false, status: 401, error: "Session authentication failed." };
      }
      state.token = tokData.token;
      state.expiresIn = tokData.expires_in || 300;
    }

    const opts = options ? Object.assign({}, options) : {};
    const headers = Object.assign({}, opts.headers || {}, {
      Authorization: "Bearer " + state.token
    });
    opts.headers = headers;

    let resp;
    try {
      resp = await fetch(state.apiUrl.replace(/\/$/, "") + path, opts);
    } catch (_err) {
      if (myGen !== state.sessionGeneration) {
        return { stale: true };
      }
      return { ok: false, status: 0, error: "Unable to reach the Helpdesk API server." };
    }

    if (myGen !== state.sessionGeneration) {
      return { stale: true };
    }

    if (resp.status === 401 && !retried) {
      state.token = null;
      const tokData = await fetchDemoToken(state.activeEmployeeId);
      if (myGen !== state.sessionGeneration) {
        return { stale: true };
      }
      if (tokData && tokData.token) {
        state.token = tokData.token;
        state.expiresIn = tokData.expires_in || 300;
        return apiFetch(path, options, true, myGen);
      }
    }

    return { ok: resp.ok, status: resp.status, response: resp };
  }

  async function loadPortalContent(role) {
    try {
      const resp = await fetch("/api/portal-content?role=" + encodeURIComponent(role || "employee"));
      if (resp.ok) {
        state.content = await resp.json();
      }
    } catch (_err) {}
    renderSuggestions();
    renderHelpfulPolicies();
  }

  function renderSuggestions(overrideList) {
    const host = document.getElementById("chatSuggestions");
    if (!host) {
      return;
    }
    host.textContent = "";
    const list = overrideList || (state.content && state.content.suggestions) || [];
    if (!list.length) {
      host.hidden = true;
      return;
    }
    host.hidden = false;
    list.forEach(function (item) {
      const label = typeof item === "string" ? item : item.label || item.query || "";
      const query = typeof item === "string" ? item : item.query || item.label || "";
      if (!query) {
        return;
      }
      const chip = el("button", "suggestion-chip", label);
      chip.type = "button";
      chip.addEventListener("click", function () {
        submitChatQuery(query);
      });
      host.appendChild(chip);
    });
  }

  async function refreshFollowUps(query, reply, expectedGen) {
    try {
      const persona = getPersona(state.activeEmployeeId);
      const resp = await fetch("/api/follow-ups", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: query,
          reply: reply,
          role: (persona && persona.role) || "employee"
        })
      });
      if (!resp.ok || expectedGen !== state.sessionGeneration) {
        return;
      }
      const data = await resp.json();
      if (expectedGen !== state.sessionGeneration) {
        return;
      }
      if (data && Array.isArray(data.follow_ups) && data.follow_ups.length) {
        renderSuggestions(data.follow_ups);
      }
    } catch (_err) {}
  }

  function renderHelpfulPolicies() {
    const host = document.getElementById("helpfulPoliciesBody");
    if (!host) {
      return;
    }
    host.textContent = "";
    const policies = (state.content && state.content.helpful_policies) || [
      { title: "Leave & Time Off Policy", prompt: "What is our leave policy?" },
      { title: "Remote Work Guidelines", prompt: "What is our remote work policy?" },
      { title: "Password & Security Rules", prompt: "What is the password and access policy?" }
    ];
    const list = el("div", "policy-links");
    policies.forEach(function (item) {
      const btn = el("button", "policy-link-btn");
      btn.type = "button";
      btn.appendChild(el("span", "", item.title || item.label || item.filename));
      btn.appendChild(el("span", "card-sub", "Ask →"));
      btn.addEventListener("click", function () {
        submitChatQuery(item.prompt);
      });
      list.appendChild(btn);
    });
    host.appendChild(list);
  }

  function appendChatMessage(text, kind) {
    const container = document.getElementById("chatMessages");
    if (!container) {
      return;
    }
    const row = el(
      "div",
      "msg-row " + (kind === "user" ? "msg-row-user" : kind === "error" ? "msg-row-error" : "msg-row-bot")
    );
    const bubble = el(
      "div",
      "msg-bubble " +
        (kind === "user" ? "msg-bubble-user" : kind === "error" ? "msg-bubble-error" : "msg-bubble-bot")
    );

    const rawText = String(text || "");
    const opts = arguments.length > 2 && arguments[2] && typeof arguments[2] === "object" ? arguments[2] : {};
    if (kind === "bot") {
      renderRichMarkdown(bubble, rawText);
    } else if (kind === "error") {
      bubble.setAttribute("role", "alert");
      const errWrap = el("span", "msg-err-inner");
      const icon = el("span", "msg-err-icon", "!");
      icon.setAttribute("aria-hidden", "true");
      errWrap.appendChild(icon);
      errWrap.appendChild(el("span", "", rawText));
      bubble.appendChild(errWrap);
    } else {
      bubble.textContent = rawText;
    }
    row.appendChild(bubble);

    if (kind === "error" && opts.retryQuery) {
      const retryWrap = el("div", "msg-meta");
      const retryBtn = el("button", "retry-btn", "Retry");
      retryBtn.type = "button";
      retryBtn.setAttribute("aria-label", "Retry last question");
      retryBtn.addEventListener("click", function () {
        if (!state.sending) {
          submitChatQuery(opts.retryQuery);
        }
      });
      retryWrap.appendChild(retryBtn);
      row.appendChild(retryWrap);
    }

    if (kind === "bot" && opts.isRefusal) {
      const hint = el("div", "refusal-hint");
      hint.appendChild(
        el(
          "span",
          "",
          "Need more help? Contact HR People Operations or IT Support, or try rephrasing your question with more detail."
        )
      );
      row.appendChild(hint);
    }

    if (kind === "bot" && rawText.trim() && !opts.hideCopy) {
      const meta = el("div", "msg-meta");
      extractCitations(rawText).forEach(function (cite) {
        meta.appendChild(el("span", "citation-chip", "Source: " + cite));
      });
      const copyBtn = el("button", "copy-btn", "Copy");
      copyBtn.type = "button";
      copyBtn.setAttribute("aria-label", "Copy reply text");
      copyBtn.addEventListener("click", async function () {
        try {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(rawText);
          } else {
            const ta = document.createElement("textarea");
            ta.value = rawText;
            document.body.appendChild(ta);
            ta.select();
            document.execCommand("copy");
            document.body.removeChild(ta);
          }
          copyBtn.textContent = "Copied!";
          window.setTimeout(function () {
            copyBtn.textContent = "Copy";
          }, 1500);
        } catch (_err) {
          copyBtn.textContent = "Copy failed";
        }
      });
      meta.appendChild(copyBtn);
      row.appendChild(meta);
    }

    container.appendChild(row);
    container.scrollTop = container.scrollHeight;
  }

  function isRefusalReply(text) {
    const low = String(text || "").toLowerCase();
    return (
      low.indexOf("i don't know") !== -1 ||
      low.indexOf("do not know") !== -1 ||
      low.indexOf("outside this scope") !== -1 ||
      low.indexOf("access denied") !== -1 ||
      low.indexOf("security alert") !== -1 ||
      low.indexOf("not stated in the policy") !== -1
    );
  }

  function portalErrorMessage(key, fallback) {
    const msgs = state.content && state.content.error_messages;
    if (msgs && msgs[key]) {
      return String(msgs[key]);
    }
    return fallback;
  }

  function showTypingIndicator() {
    const container = document.getElementById("chatMessages");
    if (!container) {
      return null;
    }
    container.setAttribute("aria-busy", "true");
    const existing = document.getElementById("typingIndicator");
    if (existing) {
      existing.remove();
    }
    const wrap = el("div", "typing-indicator");
    wrap.id = "typingIndicator";
    wrap.appendChild(createSamMascot("thinking", 26));
    wrap.appendChild(el("span", "", "Sam is thinking"));
    const dots = el("span", "typing-dots");
    dots.setAttribute("aria-hidden", "true");
    dots.appendChild(document.createElement("span"));
    dots.appendChild(document.createElement("span"));
    dots.appendChild(document.createElement("span"));
    wrap.appendChild(dots);
    container.appendChild(wrap);
    container.scrollTop = container.scrollHeight;
    return wrap;
  }

  function removeTypingIndicator() {
    const container = document.getElementById("chatMessages");
    if (container) {
      container.setAttribute("aria-busy", "false");
    }
    const existing = document.getElementById("typingIndicator");
    if (existing) {
      existing.remove();
    }
  }

  async function submitChatQuery(rawQuery) {
    const query = String(rawQuery || "").trim();
    if (!query || state.sending) {
      return;
    }
    const input = document.getElementById("chatInput");
    const sendBtn = document.getElementById("chatSendBtn");
    if (input) {
      input.value = "";
    }
    state.sending = true;
    if (sendBtn) {
      sendBtn.disabled = true;
      sendBtn.setAttribute("aria-busy", "true");
      sendBtn.textContent = "Sending...";
    }

    const myGen = state.sessionGeneration;
    appendChatMessage(query, "user");
    setMascotMood("thinking");
    showTypingIndicator();

    try {
      const result = await apiFetch(
        "/chat",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query: query })
        },
        false,
        myGen
      );
      if (result.stale || myGen !== state.sessionGeneration) {
        return;
      }
      removeTypingIndicator();

      if (!result.response) {
        setMascotMood("error");
        appendChatMessage(
          portalErrorMessage("network", result.error || "Unable to reach Helpdesk server."),
          "error",
          { retryQuery: query }
        );
        return;
      }

      const resp = result.response;
      if (resp.status === 429) {
        const retryAfter = resp.headers.get("Retry-After");
        const baseMsg = portalErrorMessage(
          "rate_limit",
          "Too many requests in a short time. Please try again in a moment."
        );
        const suffix = retryAfter ? " Try again in " + retryAfter + "s." : "";
        setMascotMood("confused");
        appendChatMessage(baseMsg + suffix, "error", { retryQuery: query });
        return;
      }
      if (resp.status === 401) {
        setMascotMood("error");
        appendChatMessage(
          portalErrorMessage(
            "unauthorized",
            "Your session expired. Please switch or re-select a demo user."
          ),
          "error"
        );
        return;
      }
      if (resp.status >= 500) {
        setMascotMood("error");
        appendChatMessage(
          portalErrorMessage(
            "server_error",
            "Helpdesk service is temporarily unavailable. Please try again shortly."
          ),
          "error",
          { retryQuery: query }
        );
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
        setMascotMood("confused");
        appendChatMessage(detail, "error", { retryQuery: query });
        return;
      }

      let data;
      try {
        data = await resp.json();
      } catch (_e) {
        setMascotMood("error");
        appendChatMessage("Received an invalid response from the Helpdesk server.", "error", {
          retryQuery: query
        });
        return;
      }
      if (myGen !== state.sessionGeneration) {
        return;
      }
      const botText = (data && data.response) || "";
      const refusal = isRefusalReply(botText);
      setMascotMood(refusal ? "confused" : "happy");
      appendChatMessage(botText, "bot", { isRefusal: refusal });
      refreshFollowUps(query, botText, myGen);
    } finally {
      if (myGen === state.sessionGeneration) {
        removeTypingIndicator();
        state.sending = false;
        if (sendBtn) {
          sendBtn.disabled = false;
          sendBtn.setAttribute("aria-busy", "false");
          sendBtn.textContent = "Send";
        }
        if (input) {
          input.focus();
        }
      }
    }
  }

  function renderLeaveCard(leave) {
    const body = document.getElementById("leaveCardBody");
    if (!body) {
      return;
    }
    body.textContent = "";
    if (!leave) {
      body.appendChild(el("p", "empty-text", "No leave balance record found."));
      return;
    }
    const items = [
      { label: "Annual Leave", val: Number(leave.annual_leave || 0), max: 20, cls: "fill-annual" },
      { label: "Sick Leave", val: Number(leave.sick_leave || 0), max: 12, cls: "fill-sick" },
      { label: "Casual Leave", val: Number(leave.casual_leave || 0), max: 10, cls: "fill-casual" }
    ];
    const list = el("div", "leave-list");
    items.forEach(function (item) {
      const row = el("div", "leave-row");
      const top = el("div", "leave-row-top");
      top.appendChild(el("span", "", item.label));
      top.appendChild(el("span", "leave-row-value", item.val + " days"));
      const track = el("div", "progress-track");
      const fill = el("div", "progress-fill " + item.cls);
      const pct = Math.max(4, Math.min(100, Math.round((item.val / item.max) * 100)));
      fill.style.width = pct + "%";
      track.appendChild(fill);
      row.appendChild(top);
      row.appendChild(track);
      list.appendChild(row);
    });
    body.appendChild(list);
  }

  function renderMyTicketsCard(tickets) {
    const body = document.getElementById("myTicketsBody");
    const countEl = document.getElementById("myTicketsCount");
    if (!body) {
      return;
    }
    body.textContent = "";
    const list = Array.isArray(tickets) ? tickets : [];
    if (countEl) {
      countEl.textContent = list.length + " active";
    }
    if (!list.length) {
      body.appendChild(el("p", "empty-text", "All caught up — no open IT tickets."));
      return;
    }
    const wrap = el("div", "ticket-mini-list");
    list.forEach(function (t) {
      const item = el("div", "ticket-mini");
      const top = el("div", "ticket-mini-top");
      top.appendChild(el("span", "", t.ticket_id + " · " + t.issue_type));
      const statusBadge = el(
        "span",
        "badge badge-status-" + String(t.status || "").toLowerCase(),
        t.status
      );
      top.appendChild(statusBadge);
      item.appendChild(top);
      item.appendChild(el("p", "ticket-mini-desc", t.description));
      wrap.appendChild(item);
    });
    body.appendChild(wrap);
  }

  async function loadMeSummary(expectedGen) {
    const result = await apiFetch("/me/summary", { method: "GET" }, false, expectedGen);
    if (result.stale || expectedGen !== state.sessionGeneration) {
      return;
    }
    const leaveBody = document.getElementById("leaveCardBody");
    const ticketsBody = document.getElementById("myTicketsBody");
    const countEl = document.getElementById("myTicketsCount");
    if (!result.ok || !result.response) {
      const errMsg = portalErrorMessage("network", result.error || "Unavailable.");
      if (countEl) {
        countEl.textContent = "—";
      }
      if (leaveBody) {
        leaveBody.textContent = "";
        const errWrap = el("div", "card-err-state");
        errWrap.setAttribute("role", "alert");
        errWrap.appendChild(el("p", "empty-text", "Unavailable — " + errMsg));
        const retryLeave = el("button", "retry-btn", "Retry");
        retryLeave.type = "button";
        retryLeave.addEventListener("click", function () {
          loadMeSummary(state.sessionGeneration);
        });
        errWrap.appendChild(retryLeave);
        leaveBody.appendChild(errWrap);
      }
      if (ticketsBody) {
        ticketsBody.textContent = "";
        const errWrap2 = el("div", "card-err-state");
        errWrap2.setAttribute("role", "alert");
        errWrap2.appendChild(el("p", "empty-text", "Unavailable — " + errMsg));
        const retryTck = el("button", "retry-btn", "Retry");
        retryTck.type = "button";
        retryTck.addEventListener("click", function () {
          loadMeSummary(state.sessionGeneration);
        });
        errWrap2.appendChild(retryTck);
        ticketsBody.appendChild(errWrap2);
      }
      return;
    }
    const data = await result.response.json();
    if (expectedGen !== state.sessionGeneration) {
      return;
    }
    renderLeaveCard(data.leave_balance);
    renderMyTicketsCard(data.open_tickets);

    if (data.profile) {
      const firstName = String(data.profile.name || "").split(/\s+/)[0] || data.profile.name;
      const greetEl = document.getElementById("heroGreeting");
      if (greetEl) {
        greetEl.textContent = "Welcome back, " + firstName + "!";
      }
      const deptBadge = document.getElementById("heroDeptBadge");
      if (deptBadge) {
        deptBadge.textContent = data.profile.department;
      }
    }
  }

  async function loadHrPanel(expectedGen) {
    const panel = document.getElementById("rolePanelStack");
    const workspace = document.getElementById("workspaceGrid");
    if (!panel || !workspace) {
      return;
    }
    panel.hidden = false;
    workspace.classList.remove("single-col");
    panel.textContent = "";

    const teamCard = el("section", "card");
    const header = el("div", "card-header");
    header.appendChild(el("h2", "card-title", "HR Team Overview"));
    header.appendChild(el("span", "badge badge-role-hr", "HR only"));
    teamCard.appendChild(header);
    const body = el("div", "", "Loading team overview...");
    teamCard.appendChild(body);
    panel.appendChild(teamCard);

    // Policy Upload Card
    const uploadCard = el("section", "card");
    const upHeader = el("div", "card-header");
    upHeader.appendChild(el("h2", "card-title", "Upload Policy Document"));
    upHeader.appendChild(el("span", "card-sub", ".md / .txt"));
    uploadCard.appendChild(upHeader);

    const form = el("form", "upload-form");
    const fileInput = document.createElement("input");
    fileInput.type = "file";
    fileInput.accept = ".md,.txt,text/markdown,text/plain";
    fileInput.className = "file-input";
    fileInput.setAttribute("aria-label", "Select policy markdown or text file");
    const submitBtn = el("button", "btn btn-primary", "Upload & Index Policy");
    submitBtn.type = "submit";
    const noticeArea = el("div");
    form.appendChild(fileInput);
    form.appendChild(submitBtn);
    form.appendChild(noticeArea);
    uploadCard.appendChild(form);
    panel.appendChild(uploadCard);

    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      noticeArea.textContent = "";
      const file = fileInput.files && fileInput.files[0];
      if (!file) {
        noticeArea.appendChild(el("div", "notice notice-err", "Please choose a .md or .txt file."));
        return;
      }
      const lower = file.name.toLowerCase();
      if (!lower.endsWith(".md") && !lower.endsWith(".txt")) {
        noticeArea.appendChild(
          el("div", "notice notice-err", "Only .md and .txt policy files are allowed.")
        );
        return;
      }
      const fd = new FormData();
      fd.append("file", file);
      submitBtn.disabled = true;
      submitBtn.textContent = "Uploading...";
      try {
        const res = await apiFetch("/policies/upload", { method: "POST", body: fd }, false, state.sessionGeneration);
        if (res.stale) {
          return;
        }
        if (!res.response) {
          noticeArea.appendChild(el("div", "notice notice-err", res.error || "Upload failed."));
          return;
        }
        if (res.response.status === 429) {
          const retry = res.response.headers.get("Retry-After");
          noticeArea.appendChild(
            el("div", "notice notice-err", "Rate limit reached." + (retry ? " Retry in " + retry + "s." : ""))
          );
          return;
        }
        const payload = await res.response.json().catch(function () { return {}; });
        if (!res.response.ok) {
          noticeArea.appendChild(
            el("div", "notice notice-err", payload.detail || "Upload rejected (" + res.response.status + ").")
          );
          return;
        }
        noticeArea.appendChild(
          el(
            "div",
            "notice notice-ok",
            "Indexed " + (payload.filename || file.name) + " (" + (payload.chunks_indexed || 0) + " chunks)."
          )
        );
        fileInput.value = "";
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Upload & Index Policy";
      }
    });

    const result = await apiFetch("/hr/team-overview", { method: "GET" }, false, expectedGen);
    if (result.stale || expectedGen !== state.sessionGeneration) {
      return;
    }
    body.textContent = "";
    if (!result.ok || !result.response) {
      body.appendChild(el("p", "empty-text", result.error || "Could not load team overview."));
      return;
    }
    const data = await result.response.json();
    if (expectedGen !== state.sessionGeneration) {
      return;
    }

    const kpis = el("div", "kpi-row");
    const empTile = el("div", "kpi-tile");
    empTile.appendChild(el("div", "kpi-value", String(data.employee_count || 0)));
    empTile.appendChild(el("div", "kpi-label", "Employees"));
    const deptTile = el("div", "kpi-tile");
    deptTile.appendChild(el("div", "kpi-value", String(Object.keys(data.department_breakdown || {}).length)));
    deptTile.appendChild(el("div", "kpi-label", "Departments"));
    const lowTile = el("div", "kpi-tile");
    lowTile.appendChild(el("div", "kpi-value", String((data.low_leave_employees || []).length)));
    lowTile.appendChild(el("div", "kpi-label", "Low Leave"));
    kpis.appendChild(empTile);
    kpis.appendChild(deptTile);
    kpis.appendChild(lowTile);
    body.appendChild(kpis);

    const depts = el("div", "dept-chips");
    Object.keys(data.department_breakdown || {}).forEach(function (dept) {
      depts.appendChild(el("span", "dept-chip", dept + ": " + data.department_breakdown[dept]));
    });
    body.appendChild(depts);

    if (Array.isArray(data.low_leave_employees) && data.low_leave_employees.length > 0) {
      body.appendChild(el("div", "persona-group-title", "Low Annual Leave (≤3 days)"));
      const alerts = el("div", "alert-list");
      data.low_leave_employees.forEach(function (emp) {
        const row = el("div", "alert-item");
        row.appendChild(el("span", "", emp.name + " (" + emp.employee_id + ")"));
        row.appendChild(el("strong", "", emp.annual_leave + "d left"));
        alerts.appendChild(row);
      });
      body.appendChild(alerts);
    }

    const scroll = el("div", "table-scroll");
    const table = el("table", "roster-table");
    const thead = el("thead");
    const hrRow = el("tr");
    ["ID", "Name", "Dept", "Annual", "Sick", "Casual"].forEach(function (label) {
      hrRow.appendChild(el("th", "", label));
    });
    thead.appendChild(hrRow);
    table.appendChild(thead);

    const tbody = el("tbody");
    (data.roster || []).forEach(function (emp) {
      const tr = el("tr");
      tr.appendChild(el("td", "", emp.employee_id));
      tr.appendChild(el("td", "", emp.name));
      tr.appendChild(el("td", "", emp.department));
      tr.appendChild(el("td", "", String(emp.annual_leave)));
      tr.appendChild(el("td", "", String(emp.sick_leave)));
      tr.appendChild(el("td", "", String(emp.casual_leave)));
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    scroll.appendChild(table);
    body.appendChild(scroll);
  }

  async function loadItPanel(expectedGen) {
    const panel = document.getElementById("rolePanelStack");
    const workspace = document.getElementById("workspaceGrid");
    if (!panel || !workspace) {
      return;
    }
    panel.hidden = false;
    workspace.classList.remove("single-col");
    panel.textContent = "";

    const card = el("section", "card");
    const header = el("div", "card-header");
    header.appendChild(el("h2", "card-title", "IT Ticket Queue"));
    header.appendChild(el("span", "badge badge-role-it_admin", "IT Admin"));
    card.appendChild(header);
    const body = el("div", "", "Loading ticket queue...");
    card.appendChild(body);
    panel.appendChild(card);

    const result = await apiFetch("/it/ticket-queue", { method: "GET" }, false, expectedGen);
    if (result.stale || expectedGen !== state.sessionGeneration) {
      return;
    }
    body.textContent = "";
    if (!result.ok || !result.response) {
      body.appendChild(el("p", "empty-text", result.error || "Could not load ticket queue."));
      return;
    }
    const data = await result.response.json();
    if (expectedGen !== state.sessionGeneration) {
      return;
    }

    const summary = data.summary || {};
    const kpis = el("div", "kpi-row");
    [
      ["OPEN", summary.OPEN || 0],
      ["IN PROGRESS", summary.IN_PROGRESS || 0],
      ["RESOLVED", summary.RESOLVED || 0],
      ["CLOSED", summary.CLOSED || 0]
    ].forEach(function (pair) {
      const tile = el("div", "kpi-tile");
      tile.appendChild(el("div", "kpi-value", String(pair[1])));
      tile.appendChild(el("div", "kpi-label", pair[0]));
      kpis.appendChild(tile);
    });
    body.appendChild(kpis);

    const list = data.active_tickets || [];
    if (!list.length) {
      body.appendChild(el("p", "empty-text", "No active tickets in the queue."));
      return;
    }
    const wrap = el("div", "ticket-mini-list");
    wrap.style.maxHeight = "340px";
    list.forEach(function (t) {
      const item = el("div", "ticket-mini");
      const top = el("div", "ticket-mini-top");
      top.appendChild(el("span", "", t.ticket_id + " · " + t.employee_id + " · " + t.issue_type));
      const badges = el("div");
      badges.style.display = "flex";
      badges.style.gap = "4px";
      badges.appendChild(
        el("span", "badge badge-prio-" + String(t.priority || "low").toLowerCase(), t.priority)
      );
      badges.appendChild(
        el("span", "badge badge-status-" + String(t.status || "open").toLowerCase(), t.status)
      );
      top.appendChild(badges);
      item.appendChild(top);
      item.appendChild(el("p", "ticket-mini-desc", t.description));
      wrap.appendChild(item);
    });
    body.appendChild(wrap);
  }

  function hideRolePanel() {
    const panel = document.getElementById("rolePanelStack");
    const workspace = document.getElementById("workspaceGrid");
    if (panel) {
      panel.hidden = true;
      panel.textContent = "";
    }
    if (workspace) {
      workspace.classList.add("single-col");
    }
  }

  function renderPersonaModal() {
    const container = document.getElementById("personaGroups");
    if (!container) {
      return;
    }
    container.textContent = "";
    const groups = [
      { key: "employee", title: "Employees" },
      { key: "hr", title: "HR" },
      { key: "it_admin", title: "IT Admins" }
    ];
    groups.forEach(function (grp) {
      const matches = state.personas.filter(function (p) { return p.role === grp.key; });
      if (!matches.length) {
        return;
      }
      const section = el("div", "persona-group");
      section.appendChild(el("h3", "persona-group-title", grp.title));
      const grid = el("div", "persona-grid");
      matches.forEach(function (p) {
        const btn = el(
          "button",
          "persona-card" + (p.employee_id === state.activeEmployeeId ? " active" : "")
        );
        btn.type = "button";
        btn.setAttribute("aria-pressed", p.employee_id === state.activeEmployeeId ? "true" : "false");
        const avatar = el("span", "avatar-circle " + avatarClassFor(p.employee_id), initialsFor(p.name));
        const info = el("div", "persona-info");
        info.appendChild(el("span", "persona-name", p.name));
        info.appendChild(el("span", "persona-meta", p.employee_id + " · " + p.department));
        btn.appendChild(avatar);
        btn.appendChild(info);
        btn.addEventListener("click", function () {
          closeLoginModal();
          activatePersona(p.employee_id);
        });
        grid.appendChild(btn);
      });
      section.appendChild(grid);
      container.appendChild(section);
    });
  }

  let lastFocusedBeforeModal = null;

  function trapModalFocus(evt) {
    if (evt.key !== "Tab") {
      return;
    }
    const backdrop = document.getElementById("loginModal");
    if (!backdrop || backdrop.hidden) {
      return;
    }
    const focusables = Array.prototype.slice.call(
      backdrop.querySelectorAll(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
      )
    );
    if (!focusables.length) {
      return;
    }
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (evt.shiftKey && document.activeElement === first) {
      evt.preventDefault();
      last.focus();
    } else if (!evt.shiftKey && document.activeElement === last) {
      evt.preventDefault();
      first.focus();
    }
  }

  function openLoginModal() {
    const backdrop = document.getElementById("loginModal");
    if (!backdrop) {
      return;
    }
    lastFocusedBeforeModal = document.activeElement;
    renderPersonaModal();
    backdrop.hidden = false;
    document.body.classList.add("modal-open");
    backdrop.addEventListener("keydown", trapModalFocus);
    const activeCard = backdrop.querySelector(".persona-card.active") ||
      backdrop.querySelector("button");
    if (activeCard && typeof activeCard.focus === "function") {
      activeCard.focus();
    }
  }

  function closeLoginModal() {
    const backdrop = document.getElementById("loginModal");
    if (backdrop) {
      backdrop.removeEventListener("keydown", trapModalFocus);
      backdrop.hidden = true;
    }
    document.body.classList.remove("modal-open");
    if (lastFocusedBeforeModal && typeof lastFocusedBeforeModal.focus === "function") {
      lastFocusedBeforeModal.focus();
      lastFocusedBeforeModal = null;
    }
  }

  async function activatePersona(employeeId) {
    const persona = state.personas.find(function (p) { return p.employee_id === employeeId; });
    if (!persona) {
      return;
    }
    state.sessionGeneration += 1;
    const myGen = state.sessionGeneration;
    state.sending = false;
    state.token = null;
    state.activeEmployeeId = persona.employee_id;
    state.activePersona = persona;

    const sendBtn = document.getElementById("chatSendBtn");
    if (sendBtn) {
      sendBtn.disabled = false;
    }
    removeTypingIndicator();

    const chatMessages = document.getElementById("chatMessages");
    if (chatMessages) {
      chatMessages.textContent = "";
    }

    const userAvatar = document.getElementById("topbarAvatar");
    if (userAvatar) {
      userAvatar.className = "avatar-circle " + avatarClassFor(persona.employee_id);
      userAvatar.textContent = initialsFor(persona.name);
    }
    const userName = document.getElementById("topbarUserName");
    if (userName) {
      userName.textContent = persona.name;
    }
    const heroGreet = document.getElementById("heroGreeting");
    if (heroGreet) {
      const first = String(persona.name || "").split(/\s+/)[0];
      heroGreet.textContent = "Welcome back, " + first + "!";
    }
    const heroRole = document.getElementById("heroRoleBadge");
    if (heroRole) {
      heroRole.className = "badge badge-role-" + persona.role;
      heroRole.textContent = roleLabel(persona.role);
    }
    const heroDept = document.getElementById("heroDeptBadge");
    if (heroDept) {
      heroDept.textContent = persona.department;
    }
    const sessionStatus = document.getElementById("heroSessionStatus");
    if (sessionStatus) {
      sessionStatus.textContent = "Signing in as " + persona.employee_id + "...";
    }

    setMascotMood("greeting");

    const tokData = await fetchDemoToken(persona.employee_id);
    if (myGen !== state.sessionGeneration) {
      return;
    }
    if (!tokData || !tokData.token) {
      setMascotMood("error");
      if (sessionStatus) {
        sessionStatus.textContent = "Demo login unavailable";
      }
      appendChatMessage("Could not start a demo session for " + persona.name + ".", "error");
      return;
    }

    state.token = tokData.token;
    state.expiresIn = tokData.expires_in || 300;
    if (sessionStatus) {
      sessionStatus.textContent =
        "Session: " + persona.employee_id + " · in-memory JWT (" + state.expiresIn + "s)";
    }

    appendChatMessage(
      "Hi " + String(persona.name || "").split(/\s+/)[0] +
        "! I'm **Sam**, your " + state.companyName +
        " HR & IT helpdesk assistant. Ask me about company policies, your leave balance, or IT tickets.",
      "bot",
      { hideCopy: true }
    );

    await Promise.all([
      loadPortalContent(persona.role),
      loadMeSummary(myGen),
      persona.role === "hr"
        ? loadHrPanel(myGen)
        : persona.role === "it_admin"
          ? loadItPanel(myGen)
          : (hideRolePanel(), Promise.resolve())
    ]);
  }

  function init() {
    applyTheme(getSavedTheme());

    const cfgEl = document.getElementById("portal-config");
    let cfg = {};
    if (cfgEl && cfgEl.textContent) {
      try {
        cfg = JSON.parse(cfgEl.textContent);
      } catch (_err) {}
    }
    state.apiUrl = cfg.api_url || window.location.origin;
    state.companyId = cfg.company_id || "samy_web_technologies";
    state.companyName = cfg.company_name || "SAMY WEB TECHNOLOGIES";
    state.personas = Array.isArray(cfg.personas) ? cfg.personas : [];

    const heroStage = document.getElementById("heroMascotStage");
    if (heroStage) {
      state.mascotEl = createSamMascot("greeting", 72);
      heroStage.appendChild(state.mascotEl);
    }
    const brandMark = document.getElementById("brandMark");
    if (brandMark) {
      state.headerMascotEl = createSamMascot("greeting", 30);
      brandMark.appendChild(state.headerMascotEl);
    }

    const themeBtn = document.getElementById("themeToggleBtn");
    if (themeBtn) {
      themeBtn.addEventListener("click", function () {
        const current = document.documentElement.getAttribute("data-theme") || "light";
        applyTheme(current === "dark" ? "light" : "dark");
      });
    }

    const switchBtn = document.getElementById("switchPersonaBtn");
    if (switchBtn) {
      switchBtn.addEventListener("click", openLoginModal);
    }
    const closeBtn = document.getElementById("closeModalBtn");
    if (closeBtn) {
      closeBtn.addEventListener("click", closeLoginModal);
    }
    const modalBackdrop = document.getElementById("loginModal");
    if (modalBackdrop) {
      modalBackdrop.addEventListener("click", function (e) {
        if (e.target === modalBackdrop) {
          closeLoginModal();
        }
      });
    }
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        closeLoginModal();
      }
    });

    const chatForm = document.getElementById("chatForm");
    if (chatForm) {
      chatForm.addEventListener("submit", function (e) {
        e.preventDefault();
        const input = document.getElementById("chatInput");
        if (input) {
          submitChatQuery(input.value);
        }
      });
    }

    const clearChatBtn = document.getElementById("clearChatBtn");
    if (clearChatBtn) {
      clearChatBtn.addEventListener("click", function () {
        const container = document.getElementById("chatMessages");
        if (container) {
          container.textContent = "";
        }
        setMascotMood("greeting");
        appendChatMessage("Chat cleared. How can I help you next?", "bot", { hideCopy: true });
      });
    }

    const defaultId = cfg.default_employee_id || (state.personas[0] && state.personas[0].employee_id);
    if (defaultId) {
      activatePersona(defaultId);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
