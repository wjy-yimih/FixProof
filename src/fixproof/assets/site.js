/* Everything needed to read a report lives in this file. No third-party scripts or requests. */
(() => {
  "use strict";
  const data = JSON.parse(document.getElementById("reports").textContent);
  const repo = "https://github.com/wjy-yimih/FixProof";
  const app = document.getElementById("app");
  const modal = document.getElementById("builder");
  const notice = document.getElementById("notice");
  const cases = data.reports;
  const keys = cases.map((_, i) => data.examples ? ["trace", "repair", "yanked"][i] : "run-" + (i + 1));
  const platforms = {
    "x86_64-unknown-linux-gnu": ["Linux x64", "linux"],
    "x86_64-pc-windows-msvc": ["Windows x64", "windows"],
    "aarch64-apple-darwin": ["macOS ARM64", "macos"],
  };
  let index = 0;
  let zh = false;
  let noticeTimer;
  const t = (en, cn) => zh ? cn : en;
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[c]);
  const paths = {
    arrow: "M4 12h16m-6-6 6 6-6 6",
    out: "M6 18 18 6M7 6h11v11",
    check: "m4 12 5 5L20 6",
    cross: "M6 6l12 12M18 6 6 18",
    warn: "M12 8v4m0 4v.1M10.4 4 2.3 18a2 2 0 0 0 1.7 3h16a2 2 0 0 0 1.7-3L13.6 4a1.85 1.85 0 0 0-3.2 0Z",
    down: "m6 9 6 6 6-6",
    download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
    copy: "M8 8h12v13H8zM15 5V3H3v13h2",
    terminal: "m4 5 7 7-7 7m9 0h7",
    branch: "M5 8a2.5 2.5 0 1 0 0-5 2.5 2.5 0 1 0 0 5Zm0 0v8m0 0a2.5 2.5 0 1 0 0 5 2.5 2.5 0 1 0 0-5Zm14 0a2.5 2.5 0 1 0 0 5 2.5 2.5 0 1 0 0-5ZM19 16V9q0-4-4-4h-3m3-3-3 3 3 3",
    commit: "M2 12h5m10 0h5M7 12a5 5 0 1 0 10 0 5 5 0 1 0-10 0Z",
    tag: "M3 3h9l9 9-9 9-9-9V3Zm5 4v1",
    box: "M3 7 12 2l9 5v10l-9 5-9-5V7Zm0 0 9 5 9-5m-9 5v10M8 4l9 5",
    edit: "M5 4v16m7-8h9M2 7h6M16 8v8",
    clock: "M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18Zm0 4v5l4 2",
    language: "M3 5h12M9 2v3M6 9a14 14 0 0 0 6 6M13 5Q12 14 3 17m10 4 4-11 4 11m-7-3h6",
    monitor: "M2 4h20v13H2zM8 21h8m-4-4v4",
    info: "M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18ZM12 8v.1m0 4v4",
  };
  const icon = name => `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
  const logo = `<svg class="logo" viewBox="0 0 40 40" fill="none" aria-hidden="true">
    <rect width="40" height="40" rx="11" fill="#0b3531"/>
    <path d="M9 23 15 29 31 11M9 12h12M9 17h7" stroke="#c5f86b" stroke-width="3.4" stroke-linejoin="round"/>
  </svg>`;

  function link(url, label, cls = "") {
    if (!/^https:\/\/(?:github\.com|pypi\.org|asi1\.ai|docs\.astral\.sh)\//.test(url || "")) {
      return `<span class="${cls}">${label}</span>`;
    }
    return `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer" class="${cls}">${label}${icon("out")}</a>`;
  }

  function status(row) {
    return ({
      SOLVED: ["pass", "check", t("Resolved", "解析通过")],
      PYTHON_INCOMPATIBLE: ["fail", "cross", t("Excluded", "版本不兼容")],
      CONFLICT: ["fail", "cross", t("Conflict", "依赖冲突")],
      NOT_MERGED: ["warn", "warn", t("Unmerged", "未合并")],
      UNRELEASED: ["warn", "warn", t("Unreleased", "未发版")],
    })[row.status] || ["warn", "warn", t("Inconclusive", "证据不足")];
  }

  function badge(row) {
    const [kind, glyph, text] = status(row);
    return `<span class="badge ${kind}">${icon(glyph)}${text}</span>`;
  }

  function nav() {
    const titles = [t("Trace a fix", "追踪修复"), t("Repair a conflict", "修复依赖冲突"), t("Yanked release", "核对撤回版本")];
    const tabs = cases.map((r, i) => {
      const label = data.examples ? titles[i] : esc(r.query.package);
      return `<a href="#${zh ? "zh/" : ""}${keys[i]}" ${i === index ? 'aria-current="page"' : ""}><span class="num">${String(i+1).padStart(2, "0")}</span>${label}</a>`;
    }).join("");
    return `<header><div class="wrap bar">
      <div class="brand">${logo}FixProof<span class="version">v${esc(data.version)}</span></div>
      <div class="actions">
        <button class="link-button" id="language" type="button" lang="${t("zh", "en")}">${icon("language")}${t("中文", "English")}</button>
        ${link(repo, "GitHub", "repo-link")}
        <button class="primary" data-run>${icon("terminal")}${t("Run your own", "自己试算")}</button>
      </div>
    </div></header>
    <section class="wrap chooser" aria-label="${t("Report history", "报告历史")}">
      <nav aria-label="${t("Saved checks", "已保存的核查")}">${tabs}</nav>
      <div class="date">${icon("clock")}${data.examples ? t("Recorded", "真实记录") : t("Saved", "保存时间")} · ${esc(data.captured.slice(0, 10))} UTC</div>
    </section>`;
  }

  function heading(r) {
    const q = r.query, e = r.evidence, plan = r.plan;
    const name = esc(q.package), version = esc(e.version);
    const pkg = `<span>${name} ${version}</span>`;
    const all = r.checks.every(c => c.status === "SOLVED");
    const count = r.checks.filter(c => c.status === "SOLVED").length;
    const total = r.checks.length;
    if (e.yanked) return [
      t("WITHDRAWN RELEASE", "已撤回版本"),
      t(`${pkg}<br>was yanked.`, `${pkg}<br>已被撤回。`),
      t("PyPI flagged this exact pin. Successful resolution cannot establish that a release is safe to use.",
        "PyPI 已标记这个固定版本。即使依赖解析通过，也无法证明这个版本可以安全使用。"),
    ];
    if (plan && plan.state === "VERIFIED") {
      const edits = plan.edits.length;
      return [
        t("VERIFIED FILE PLAN", "已复核文件方案"),
        t(`${edits === 1 ? "One edit" : edits + " edits"}.<br><span>${total === 1 ? "Target" : total === 2 ? "Both targets" : "All " + total + " targets"} resolved.</span>`,
          `修改 ${edits} 行后，<br><span>${total} 个环境全部通过。</span>`),
        t(`Rechecked ${plan.entries} ${plan.entries === 1 ? "requirement" : "requirements"} with ${name}==${version}. Review before applying.`,
          `已按 ${name}==${version} 重新检查全部 ${plan.entries} 项依赖。应用前请审阅变更。`)
      ];
    }
    if (plan && plan.state === "BLOCKED") return [
      t("FILE PLAN BLOCKED", "无法生成文件补丁"),
      t("No shared patch<br><span>was verified.</span>", "未能验证<br><span>通用补丁。</span>"),
      esc(plan.summary),
    ];
    if (q.repo && e.sha && e.tag && e.version && e.urls.Tag && e.notes.some(s => s.startsWith("Tag and PyPI"))) {
      const indent = esc(e.requires_python);
      return [
        t("GITHUB → PYPI", "从 GITHUB 到 PYPI"),
        t(`Fix traced to<br>${pkg}`, `最早匹配的版本<br>${pkg}`),
        t(`First matching stable release in the checked history.${indent ? " Requires Python " + indent + "." : ""}`,
          `在已核对的历史中，首次包含该提交的稳定版。${indent ? "需要 Python "+indent+"。" : ""}`),
      ];
    }
    if (all) return [t("RESOLVER RESULT", "解析结果"), t(`${pkg}<br>resolved.`, `${pkg}<br>解析通过。`),
      t("uv found compatible pins for every requested interpreter.", "uv 为每个指定的 Python 版本找到了一组兼容依赖。")];
    return [
      t("RESOLVER RESULT", "解析结果"),
      t(`${name}<br><span>${count} of ${total} resolved.</span>`, `${name}<br><span>${count} / ${total} 个环境通过。</span>`),
      t("Review each interpreter below. Incomplete evidence stays inconclusive.", "逐项核对下方的解释器结果。证据不全时保留未决状态。"),
    ];
  }

  function diagram(r) {
    const e = r.evidence;
    if (r.plan?.state === "VERIFIED") return `<div class="diff">
      <div class="diff-heading">${icon("edit")}${t("Proposed edits", "建议修改")}<b>${t("RECHECKED", "复核通过")}</b></div>
      ${r.plan.edits.map(edit => `<div class="minus"><span>${edit.line}</span>− ${esc(edit.before)}</div>
      <div class="plus"><span>${edit.line}</span>+ ${esc(edit.after)}</div>`).join("")}
    </div>`;
    const rows = r.checks;
    const h = Math.max(164, rows.length * 50);
    const y = h / 2, gap = rows.length < 3 ? 78 : 49;
    const start = r.query.kind === "pr" ? "PR #" + r.query.ref : r.query.repo ? "COMMIT" : "PyPI";
    const tag = e.version ? "v" + e.version : "—";
    const branches = rows.map((row, i) => {
      const [kind, symbol] = status(row);
      const cy = y + gap * (i - (rows.length - 1) / 2);
      const dir = Math.sign(cy - y);
      return `<g class="wire ${kind}">
        <path class="route" d="M196 ${y}H241 Q251 ${y} 251 ${y + 10 * dir}V${cy - 10 * dir}Q251 ${cy} 261 ${cy}H298"/>
        <rect class="endpoint" x="298" y="${cy-19}" width="145" height="38" rx="8"/>
        <text x="310" y="${cy+5}">Python ${esc(row.python.slice(0,6))}</text>
        <circle cx="423" cy="${cy}" r="10" fill="currentColor"/>
        <g transform="translate(416,${cy-7}) scale(.58)"><path d="${paths[symbol]}" stroke="#0b3531" stroke-width="3.2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g>
      </g>`;
    }).join("");
    return `<svg class="map" viewBox="0 0 460 ${h}" aria-hidden="true">
      <path class="trunk" d="M53 ${y}H168"/>
      <g class="node" transform="translate(50,${y})">
        <circle r="23"/><path d="${paths[r.query.repo ? "branch":"box"]}" transform="translate(-11,-11) scale(.92)"/>
        <text y="44" text-anchor="middle">${esc(start)}</text>
      </g>
      <g class="node center ${e.yanked ? "withdrawn" : ""}" transform="translate(169,${y})">
        <circle r="27"/><path d="${paths[e.yanked ? "warn" : "box"]}" transform="translate(-12,-12)"/>
        <text y="48" text-anchor="middle">${esc(tag.length > 15 ? tag.slice(0,12) + "…" : tag)}</text>
      </g>
      ${branches}
    </svg>`;
  }

  function evidence(r) {
    const q = r.query, e = r.evidence, u = e.urls;
    const nodes = [];
    if (q.repo && q.kind === "pr") nodes.push(["branch", t("Pull request", "合并请求"), q.repo + "#" + q.ref, u.PR]);
    if (q.repo && e.sha) nodes.push(["commit", t("Commit", "提交"), e.sha.slice(0, 10), "https://github.com/" + q.repo + "/commit/" + e.sha]);
    if (q.repo && e.tag) nodes.push(["tag", t("GitHub release", "GitHub 版本"), e.tag, u.Tag]);
    if (u.PyPI) nodes.push(["box", "PyPI", e.version ? q.package + "==" + e.version : q.spec, u.PyPI]);
    if (u["Release notice"]) nodes.push(["warn", t("Release notice", "发布说明"), t("Why it was yanked", "查看撤回原因"), u["Release notice"]]);
    if (!nodes.length) return "";
    return `<div class="chain">${nodes.map(([pic, title, value, url]) =>
      link(url, `${icon(pic)}<span><small>${title}</small><strong>${esc(value)}</strong></span>`, "source")
    ).join("")}</div>`;
  }

  function hero(r) {
    const [label, title, desc] = heading(r);
    return `<section class="lead ${r.evidence.yanked ? "yanked" : ""}">
      <div class="hero">
        <div class="story"><div class="overline"><i></i>${label}</div>
          <h1>${title}</h1><p>${desc}</p>
        </div>
        <div class="plot">${diagram(r)}</div>
      </div>
      ${evidence(r)}
    </section>`;
  }

  function description(c, e) {
    if (c.status === "PYTHON_INCOMPATIBLE") {
      return t(`Python ${esc(c.python)} falls outside <code>Requires-Python ${esc(e.requires_python)}</code>.`,
        `该版本要求 <code>Python ${esc(e.requires_python)}</code>，当前解释器不在范围内。`);
    }
    if (c.status === "SOLVED") {
      if (e.yanked) return t("The exact pin resolved. Choose a release that is still supported before deploying.", "该版本可正常解析。部署前请选择仍受支持的版本。");
      const count = Object.keys(c.pins).length;
      return t(`uv resolved ${count} ${count === 1 ? "package" : "packages"} with the requested limits.`, `uv 按指定限制解析了 ${count} 个包。`);
    }
    if (c.change && c.repair_verified) {
      return t(`<code>${esc(c.change.before)}</code> conflicts with <code>${esc(c.change.required)}</code>.`,
        `<code>${esc(c.change.before)}</code> 与 <code>${esc(c.change.required)}</code> 冲突。`);
    }
    return esc(c.reason) + " " + esc(c.advice);
  }

  function pinList(pins) {
    const list = Object.entries(pins).sort(([a], [b]) => a.localeCompare(b));
    if (!list.length) return "";
    return `<dl class="pins">${list.map(([name, val]) =>
      `<div><dt>${esc(name)}</dt><dd>${esc(val)}</dd></div>`).join("")}</dl>`;
  }

  function commandBlock(cmd, label) {
    if (!cmd) return "";
    return `<div class="command"><div><span>${label}</span><button data-copy type="button">${icon("copy")}${t("Copy", "复制")}</button></div><pre dir="ltr"><code>${esc(cmd)}</code></pre></div>`;
  }

  function card(c, idx, r) {
    const follow = r.plan?.rechecks?.[idx];
    let after = "";
    if (follow) after = `<div class="recheck">${t("Full-file recheck", "整文件复核")} ${badge(follow)}</div>`;
    if (!follow && c.change && c.repair_verified) {
      after = `<div class="recheck">${t("Verified on this interpreter", "仅本环境已复核")} <code>${esc(c.change.after)}</code></div>`;
    }
    const verified = follow?.status === "SOLVED" ? follow.pins : c.change?.pins;
    const pins = verified || c.pins;
    const label = verified ? t("Rechecked pins", "复核依赖") : t("Resolved pins", "依赖版本");
    const cmd = follow?.command || c.repair;
    const more = Boolean(Object.keys(pins).length || c.command);
    return `<article class="target">
      <div class="target-main">
        <div class="card-top"><h3>Python ${esc(c.python)}</h3>${badge(c)}</div>
        <p>${description(c, r.evidence)}</p>
        ${after}
      </div>
      ${more ? `<details><summary><span>${icon("terminal")}${Object.keys(pins).length ? t("Pins & commands", "版本与复核命令") : t("Recheck command", "复核命令")}</span>${icon("down")}</summary>
        <div class="detail-body">
          ${Object.keys(pins).length ? `<h4>${label}</h4>${pinList(pins)}` : ""}
          ${commandBlock(c.command, t("Original · POSIX shell", "原始命令 · POSIX"))}
          ${commandBlock(cmd, t("Recheck · POSIX shell", "复核命令 · POSIX"))}
        </div></details>` : ""}
    </article>`;
  }

  function results(r) {
    const name = platforms[r.platform]?.[0] || r.platform;
    const q = r.query, e = r.evidence, p = r.plan;
    const subtitle = p ? t("Original limits and recheck", "原始限制与复核") : t("Python compatibility", "Python 兼容性");
    const limits = q.limits.length || p ? `<div class="limits">
      ${p ? `<span>${t("File target", "原文件目标")} <code>${esc(p.original_target)}</code></span>` : ""}
      ${q.limits.length ? `<span>${t("Other requirements", "其他依赖")} ${q.limits.map(s=>`<code>${esc(s)}</code>`).join(" ")}</span>` : ""}
    </div>` : "";
    return `<section class="results">
      <div class="results-head"><h2>${subtitle}</h2><div class="spec">
        ${icon("monitor")}${esc(name)}<b>·</b> uv ${esc(data.uv)}<b>·</b>${(r.elapsed_ms/1000).toFixed(2)} s
      </div></div>
      ${limits}
      <div class="cards ${r.checks.length === 1 ? "single" : ""}">${r.checks.map((c, i) => card(c, i, r)).join("")}</div>
      <div class="disclaimer">${icon("info")}${t("Dependency resolution only. No target packages were installed or run.", "仅验证依赖解析。未安装或运行目标包。")}</div>
      <div class="foot-tools">
        <details class="notes"><summary>${icon("down")}${t("Evidence & limits", "证据与边界")}</summary>
          <div class="detail-body">
            <p>${t("Captured", "记录于")} ${esc(data.captured)} · <code>${esc(r.platform)}</code></p>
            ${e.requires_python ? `<p>Requires-Python <code>${esc(e.requires_python)}</code></p>` : ""}
            ${p ? `<p>${esc(p.summary)}</p>` : ""}
            ${e.notes.map(n => `<p>${esc(note(n))}</p>`).join("")}
            ${e.urls.Ancestry ? link(e.urls.Ancestry, t("Inspect commit ancestry", "检查提交历史")) : ""}
            ${e.urls.Releases ? link(e.urls.Releases, t("All GitHub releases", "全部 GitHub 版本")) : ""}
            ${p && data.examples ? link(repo + "/blob/v" + data.version + "/examples/requirements.txt", t("Example input", "示例文件")) : ""}
          </div>
        </details>
        <button data-download>${icon("download")}${t("Export JSON", "导出 JSON")}</button>
      </div>
    </section>`;
  }

  function note(n) {
    if (!zh) return n;
    if (n.startsWith("Stable GitHub releases")) return "按发布时间核对稳定版。提交历史无法排除拣选、回移修复或后续回退。";
    if (n.startsWith("Tag and PyPI")) return "版本标签与 PyPI 版本匹配。尚未单独审计发布产物的来源。";
    if (n.startsWith("Public metadata")) return "公共元数据最多复用 120 秒，依赖求解已重新执行。";
    if (n.startsWith("Target =")) return "选取范围内最新的未撤回稳定版本，不自动降级。";
    return n;
  }

  function launch() {
    const q = cases[index].query;
    const example = data.examples && Boolean(cases[index].plan);
    const target = q.kind === "pr" ? q.repo + "#" + q.ref :
      q.repo ? "https://github.com/" + q.repo + "/commit/" + q.ref : q.spec;
    const platform = platforms[q.platform]?.[1] || "linux";
    const choices = Array.from({length: 9}, (_, i) => "3." + (i + 7));
    const selected = q.pythons.map(v => v.split(".").slice(0, 2).join("."));
    modal.innerHTML = `<div class="modal-head">
      <h2 id="builder-title">${t("Run a local check", "在本机试算")}</h2>
      <button data-close aria-label="${t("Close", "关闭")}">${icon("cross")}</button></div>
      <div class="fields">
        <p>${t("Build a command for your terminal. Everything you type stays in this tab.", "生成可在终端执行的命令。输入内容仅保留在当前页面。")}</p>
        <label for="target">${t("GitHub PR, commit URL or PyPI requirement", "GitHub PR、提交链接或 PyPI 目标包")}</label>
        <input id="target" type="text" autocomplete="off" autocapitalize="off" spellcheck="false" value="${esc(target)}" maxlength="240" aria-describedby="hint">
        <small id="hint">psf/requests#7328 · requests==2.34.0 · httpx</small>
        <fieldset><legend>${t("Python versions · pick up to four", "Python 版本 · 最多选四个")}</legend>
          <div class="pick">${choices.map(v => `<label><input type="checkbox" name="py" value="${v}" ${selected.includes(v) ? "checked" : ""}><span>${v}</span></label>`).join("")}</div>
        </fieldset>
        <div class="options">
          <label>${t("Platform", "目标平台")} <select id="platform">${Object.values(platforms).map(([name, value]) => `<option value="${value}" ${platform === value ? "selected" : ""}>${name}</option>`).join("")}</select></label>
          <label>${t("Input", "输入")} <select id="file">
            <option value="none">${t("No file", "不使用文件")}</option>
            <option value="local">requirements.txt</option>
            <option value="example" ${example ? "selected" : ""}>${t("Example file", "公开示例文件")}</option>
          </select></label>
        </div>
        <div id="extras">
          <label for="limit">${t("Additional limits (optional)", "附加限制（可选）")}</label>
          <input id="limit" type="text" spellcheck="false" autocomplete="off" autocapitalize="off" placeholder="urllib3&lt;1.20" maxlength="360" value="${esc(cases[index].plan ? "" : q.limits.join(" "))}">
        </div>
        <div id="generated" aria-live="polite"></div>
        <p id="guidance"></p>
        <div class="modal-links">${link("https://docs.astral.sh/uv/getting-started/installation/", t("Get uv", "安装 uv"))} ${link(repo + "#run-locally", t("CLI guide", "命令行指南"))} ${link("https://asi1.ai/ai/fixproof", t("Chat on ASI:One", "在 ASI:One 对话"))}</div>
      </div>`;
    build();
    modal.showModal();
    modal.querySelector("#target").focus();
  }

  function build() {
    const target = modal.querySelector("#target").value.trim();
    const versions = Array.from(modal.querySelectorAll("input[name=py]:checked"), el => el.value);
    const platform = modal.querySelector("#platform").value;
    const file = modal.querySelector("#file").value;
    modal.querySelector("#extras").hidden = file !== "none";
    const extra = file === "none" ? modal.querySelector("#limit").value.trim().split(/\s+/).filter(Boolean) : [];
    const out = modal.querySelector("#generated"), hint = modal.querySelector("#guidance");
    const pr = /^(?:https:\/\/github\.com\/)?[A-Za-z0-9-]{1,39}\/[A-Za-z0-9][\w.-]{0,99}(?:#[1-9]\d{0,8}|\/pull\/[1-9]\d{0,8}|\/commit\/[a-f0-9]{7,40})$/i;
    const pkg = /^[a-z0-9][\w.-]{0,99}(?:(?:[!<>=~]=|[<>])[0-9][\w.+!*~-]*(?:,(?:[!<>=~]=|[<>])[0-9][\w.+!*~-]*)*)?$/i;
    const valid = (pr.test(target) || pkg.test(target)) && versions.length > 0 && versions.length <= 4
      && extra.length <= 10 && extra.every(s => pkg.test(s) && /[<>=]/.test(s));
    if (!valid) {
      out.textContent = t("Choose a public target and 1–4 Python versions. Separate limits with spaces.", "请按示例输入公开目标和 1 至 4 个 Python 版本，附加限制使用空格分隔。");
      hint.textContent = "";
      return;
    }
    const query = [target, ...extra].join(" ") + " Python " + versions.join(", ") + " " + platform;
    const version = /^\d+\.\d+\.\d+$/.test(data.version) ? data.version : "0.3.1";
    const source = file === "example" ? repo + "/blob/v" + version + "/examples/requirements.txt" : "requirements.txt";
    const command = `uvx --python 3.11 --from git+${repo}.git@v${version} fixproof '${query}'` +
      (file !== "none" ? " -r " + source + " --patch fixproof-change.patch" : "") + " --html fixproof-report.html";
    out.innerHTML = commandBlock(command, t("PowerShell or POSIX", "PowerShell 或 POSIX"));
    hint.textContent = t("Requires uv and Git. Run in your terminal, then open fixproof-report.html. Use fresh output filenames.",
      "需要 uv 和 Git。复制到终端运行，然后打开 fixproof-report.html。请使用未占用的输出文件名。") +
      (file !== "none" ? t(" Use plain public PyPI requirements only. Edits are proposed, never applied.",
        " 仅使用公开 PyPI 依赖。工具只提供补丁，不会改动源文件。") : "");
  }

  function toast(message) {
    clearTimeout(noticeTimer);
    notice.textContent = message;
    notice.classList.add("visible");
    noticeTimer = setTimeout(() => notice.classList.remove("visible"), 2600);
  }

  async function copy(btn) {
    const pre = btn.closest(".command").querySelector("pre");
    try {
      await navigator.clipboard.writeText(pre.textContent);
      btn.innerHTML = icon("check") + t("Copied", "已复制");
      setTimeout(() => { btn.innerHTML = icon("copy") + t("Copy", "复制"); }, 2200);
    } catch {
      const range = document.createRange();
      range.selectNodeContents(pre);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      btn.textContent = t("Use Ctrl/Cmd+C", "请手动复制");
      toast(t("Command selected. Use your copy shortcut.", "命令已选中，请手动复制。"));
    }
  }

  function download() {
    const content = JSON.stringify(cases[index], null, 2) + "\n";
    const url = URL.createObjectURL(new Blob([content], {type:"application/json"}));
    const a = document.createElement("a");
    a.href = url;
    a.download = "fixproof-" + keys[index] + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  function render() {
    const hash = location.hash.slice(1);
    zh = hash.startsWith("zh/");
    index = Math.max(0, keys.indexOf(hash.replace(/^zh\//, "")));
    const current = cases[index];
    document.documentElement.lang = t("en", "zh-CN");
    document.title = "FixProof · " + current.query.package + " " + current.evidence.version + t(" · Python compatibility", " · Python 兼容性");
    app.innerHTML = nav() + `<main class="wrap">
      ${hero(current)}${results(current)}
    </main>
    <footer class="wrap">
      <span>FixProof · ${t("Saved results. Run a new check for current data.", "当前为保存的结果，请重新运行以获取最新数据。")}</span>
      <div>${link(repo, "GitHub")}${link("https://asi1.ai/ai/fixproof", "ASI:One")}
      <button data-run>${t("Run your own", "自己试算")}${icon("arrow")}</button></div>
    </footer>`;
    const active = app.querySelector('[aria-current="page"]');
    if (active) active.parentElement.scrollLeft = active.offsetLeft - active.parentElement.offsetLeft - 10;
  }

  document.addEventListener("click", ev => {
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.id === "language") location.hash = (zh ? "" : "zh/") + keys[index];
    else if (b.hasAttribute("data-run")) launch();
    else if (b.hasAttribute("data-close")) modal.close();
    else if (b.hasAttribute("data-copy")) copy(b);
    else if (b.hasAttribute("data-download")) download();
  });
  modal.addEventListener("input", build);
  modal.addEventListener("click", ev => {
    if (ev.target === modal) {
      const box = modal.getBoundingClientRect();
      if (ev.clientX < box.left || ev.clientX > box.right || ev.clientY < box.top || ev.clientY > box.bottom) modal.close();
    }
  });
  window.addEventListener("hashchange", () => {
    const focused = document.activeElement;
    const focusLang = focused.id === "language";
    const focusTab = focused.closest("nav");
    render();
    if (focusLang || focusTab) document.querySelector(focusLang ? "#language" : '[aria-current="page"]')?.focus({preventScroll:true});
  });
  render();
})();
