"""Final Cut식 창의 뷰어 하나 · 인스펙터 탭(W-86b, D148).

**뷰어 하나** — Final Cut 뷰어처럼 위 덱의 뷰어 칸 하나가 마지막으로 만진 쪽을 보인다: 브라우저
카드·원본 재생기(레일 포함)를 만지면 원본(source), 아래 덱 타임라인을 만지면 타임라인(program).
타임라인 재생기의 화면(`.tl-stage` — 영상 둘 · 자막 겹 · 「준비 안 됨」)은 덱에서 뷰어 칸 안의
`#vl-program`으로 옮겨 두고(노드를 옮길 뿐 다시 만들지 않는다 — 청취자·재생이 그대로다), 무대의
`data-vl-viewer`가 어느 쪽을 보일지 정한다. 바꿀 때 다른 쪽 영상은 멈춘다. 그라디오가 뷰어 칸을
다시 그려 `#vl-program`이 사라지면 같은 노드를 새 칸에 다시 넣는다(`MutationObserver`).

**인스펙터 탭** — 오른쪽 열(`#vl-quote`)을 「분석」(승인 범위)과 「공유」(초안
결과 · 영어 변환 · 자막 입히기)로 나눠 한 번에 하나만 보인다. 고른 탭은 이 브라우저에만
기억한다(실패해도 된다).

`WINDOW_CORE_JS`의 `zoneMode`·`INSPECTOR_TABS`는 순수하다(노드 시험).
"""

from __future__ import annotations

import json

PROGRAM_ID = "vl-program"
STAGE_ID = "visual-stage"
VIEWER_ID = "visual-preview"
DECK_ID = "vl-timeline-deck"
INSPECTOR_ID = "vl-quote"
SOURCE, PROGRAM = "source", "program"
ANALYSIS, SHARE = "analysis", "share"
INSPECTOR_TABS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (ANALYSIS, "분석", ("vl-approval-mode",)),
    (
        SHARE,
        "공유",
        (
            "vl-export-card",
            "vl-export-open",
            "vl-export-srt-again",
            "vl-srt-english",
            "vl-burn",
        ),
    ),
)
STORAGE_KEY = "vlogsrt.inspectorTab"
FIT_STORAGE_KEY = "vlogsrt.fitWindow"
FIT_ON = "on"
SPLIT_STORAGE_KEY = "vlogsrt.trackSplit"
CAPTIONS_ID = "vl-captions"
# 고른 자막의 입력칸 그릇(D192) — 「기본」이면 인스펙터 「분석」 탭, 「자막」 작업공간이면
# 목록 아래.
EDITOR_ID = "vl-cue-editor"
# 왼쪽 브라우저 열의 탭(D192) — 영상 카드(클립)와 자막 전체 목록. 타임라인 뷰어로 들어가면
# 「자막」, 원본 뷰어로 가면 「클립」이다(`WIN.browserTab`).
BROWSER_TABS_ID = "vl-browser-tabs"
CLIPS_TAB, CAPTIONS_TAB = "clips", "captions"
BROWSER_TABS: tuple[tuple[str, str], ...] = ((CLIPS_TAB, "클립"), (CAPTIONS_TAB, "자막"))
# 자막 칸이 이 폭(px)보다 좁으면 「끝」·「간격」 열을 접는다(D178 — 화면 배치일 뿐이다).
CAPTIONS_NARROW_PX = 560
# 이보다 좁으면(좁은 화면의 브라우저 열 220px, D192) 번호와 글(번역 모드면 영어)만 — 시각은
# 인스펙터 입력칸에 있다. 외부 근거 없는 조정 대상 — 접은 열(5em 남짓 넷)을 빼고 글 열이 100px쯤
# 남는 폭이다.
CAPTIONS_TIGHT_PX = 360
WORKSPACE_STORAGE_KEY = "vlogsrt.workspace"
BASIC, CAPTIONS = "basic", "captions"
WORKSPACES: tuple[tuple[str, str], ...] = ((BASIC, "기본"), (CAPTIONS, "자막"))
# 창 옮기기(Final Cut ⌘1–4: 브라우저 · 타임라인 · 뷰어 · 인스펙터) — ⌘1–4는 브라우저가 탭 바꾸기로
# 먼저 가져가므로(페이지가 막지 못한다) ⌥1–4로 둔다. (키 코드, 칸 아이디, 이름, 표기)
PANE_KEYS: tuple[tuple[str, str, str, str], ...] = (
    ("Digit1", "vl-thumbs", "브라우저로", "⌥1"),
    ("Digit2", DECK_ID, "타임라인으로", "⌥2"),
    ("Digit3", VIEWER_ID, "뷰어로", "⌥3"),
    ("Digit4", INSPECTOR_ID, "인스펙터로", "⌥4"),
)

WINDOW_CORE_JS = r"""
(function (root) {
  var WIN = root.__vlWindow || {};
  // 만진 자리 → 뷰어가 보일 쪽. 모르는 자리는 그대로 둔다.
  WIN.zoneMode = function (mode, zone) {
    if (zone === "browser" || zone === "source") { return "source"; }
    if (zone === "deck" || zone === "program") { return "program"; }
    return mode;
  };
  // 경계 끌기 — 두 칸(fr 비율 a·b, 지금 폭 pxA·pxB)의 경계를 delta 화소 옮긴
  // 새 비율. 칸마다 최소 폭.
  WIN.splitFr = function (frA, frB, pxA, pxB, delta, minA, minB) {
    var total = pxA + pxB;
    var a = Math.max(minA, Math.min(total - minB, pxA + delta));
    var fr = frA + frB;
    return [fr * a / total, fr * (total - a) / total];
  };
  // 뷰어가 바뀔 때 왼쪽 브라우저 탭(D192) — 타임라인으로 들어가면 자막 목록, 원본으로 가면 클립.
  // 같은 뷰어 안에서는 사람이 고른 탭을 그대로 둔다(타임라인을 보며 카드를 끌어 넣는다).
  WIN.browserTab = function (tab, from, to) {
    if (from === to) { return tab; }
    if (to === "program") { return "captions"; }
    if (to === "source") { return "clips"; }
    return tab;
  };
  // ⌥1–4 → 옮겨 갈 칸의 아이디(없으면 null). ⌥ 하나만 — 다른 수식키가 있거나 글 칸 안이면 아니다.
  WIN.paneFor = function (table, ev, inText) {
    if (inText || !ev.altKey || ev.metaKey || ev.ctrlKey || ev.shiftKey) { return null; }
    for (var i = 0; i < table.length; i += 1) {
      if (table[i][0] === ev.code) { return table[i][1]; }
    }
    return null;
  };
  root.__vlWindow = WIN;
  if (typeof module !== "undefined" && module.exports) { module.exports = WIN; }
})(typeof window !== "undefined" ? window : globalThis);
"""

_BIND_JS = r"""
(function () {
  var W = window;
  var WIN = W.__vlWindow;
  var CFG = __CONFIG__;
  if (WIN.bound || typeof document.addEventListener !== "function") { return; }
  WIN.bound = true;
  WIN.mode = CFG.source;
  WIN.browser = CFG.clipsTab;
  WIN.stageNode = null;
  WIN.rootEl = null;
  function $(id) { return document.getElementById(id); }
  function within(node, id) { var el = $(id); return !!(el && node && el.contains(node)); }
  function zoneOf(node) {
    if (within(node, CFG.program)) { return "program"; }
    if (within(node, CFG.deck)) { return "deck"; }
    // 자막 목록 · 입력칸은 타임라인 쪽 칸이다(D192) — 누르면 입력칸이 사라지지 않는다.
    if (within(node, CFG.captions) || within(node, CFG.editor)) { return "program"; }
    if (within(node, CFG.viewer)) { return "source"; }
    var thumbs = document.getElementById("vl-thumbs");
    if (thumbs && thumbs.contains(node)) { return "browser"; }
    if (within(node, "visual-timeline")) { return "source"; }
    return "other";
  }
  function pauseAll(container) {
    if (!container) { return; }
    Array.prototype.forEach.call(container.querySelectorAll("video"), function (v) {
      if (!v.paused) { v.pause(); }
    });
  }
  // 타임라인 화면을 뷰어 칸으로 — 칸이 없으면 만들고, 다시 그려져 빠졌으면 같은 노드를 다시 넣는다.
  function ensureProgram() {
    var viewer = $(CFG.viewer);
    if (!viewer || !WIN.stageNode) { return; }
    var holder = $(CFG.program);
    if (!holder) {
      holder = document.createElement("div");
      holder.id = CFG.program;
      holder.className = "vl-program";
      holder.addEventListener("pointerdown", function () {
        if (WIN.rootEl) { WIN.rootEl.focus({ preventScroll: true }); }
      });
      viewer.appendChild(holder);
    }
    if (WIN.stageNode.parentNode !== holder) {
      while (holder.firstChild) { holder.removeChild(holder.firstChild); }
      holder.appendChild(WIN.stageNode);
    }
    paint();
  }
  WIN.adoptProgram = function (rootEl) {
    if (!rootEl) { return; }
    var stage = rootEl.querySelector(".tl-stage");
    WIN.rootEl = rootEl;
    if (stage) { WIN.stageNode = stage; }
    ensureProgram();
    placeCaptions();
  };
  // 타임라인이 없어지면(라이브러리 닫기 · 빈 모델) 뷰어 칸을 비우고 원본으로 돌아간다.
  WIN.releaseProgram = function () {
    var holder = $(CFG.program);
    if (holder) { while (holder.firstChild) { holder.removeChild(holder.firstChild); } }
    WIN.stageNode = null;
    WIN.rootEl = null;
    var from = WIN.mode;
    WIN.mode = CFG.source;
    setBrowser(WIN.browserTab(WIN.browser, from, WIN.mode));
    paint();
  };
  function paint() {
    var stage = $(CFG.stage);
    if (!stage) { return; }
    var has = !!(WIN.stageNode && WIN.stageNode.isConnected);
    stage.setAttribute("data-vl-viewer", has ? WIN.mode : CFG.source);
  }
  WIN.setMode = function (mode) {
    if (mode === WIN.mode) { return; }
    var from = WIN.mode;
    WIN.mode = mode;
    setBrowser(WIN.browserTab(WIN.browser, from, mode));
    if (mode === CFG.program) {
      var surface = $(CFG.viewer);
      Array.prototype.forEach.call(surface ? surface.querySelectorAll("video") : [], function (v) {
        if (!(WIN.stageNode && WIN.stageNode.contains(v)) && !v.paused) { v.pause(); }
      });
    } else {
      pauseAll(WIN.stageNode);
    }
    paint();
  };
  function onTouch(ev) {
    var next = WIN.zoneMode(WIN.mode, zoneOf(ev.target));
    if (next !== WIN.mode) { WIN.setMode(next); }
  }
  ["pointerdown", "keydown"].forEach(function (name) {
    document.addEventListener(name, onTouch, true);
  });
  document.addEventListener("play", function (ev) {
    var zone = zoneOf(ev.target);
    if (zone === "program") { WIN.setMode(CFG.programMode); }
    else if (zone === "source") { WIN.setMode(CFG.source); }
  }, true);
  // ─── 인스펙터 탭 ───────────────────────────────────────────────
  function readTab() {
    try { return W.localStorage.getItem(CFG.storageKey) || CFG.tabs[0][0]; }
    catch (error) { return CFG.tabs[0][0]; }
  }
  function writeTab(key) {
    try { W.localStorage.setItem(CFG.storageKey, key); } catch (error) { /* 기억은 편의일 뿐 */ }
  }
  function ensureTabs() {
    var inspector = $(CFG.inspector);
    if (!inspector) { return; }
    var bar = inspector.querySelector(".vl-inspector-tabs");
    if (!bar) {
      bar = document.createElement("div");
      bar.className = "vl-inspector-tabs";
      bar.setAttribute("role", "tablist");
      bar.innerHTML = CFG.tabs.map(function (tab) {
        return '<button type="button" role="tab" data-vl-tab="' + tab[0] + '">' + tab[1] +
          "</button>";
      }).join("");
      bar.addEventListener("click", function (ev) {
        var button = ev.target.closest ? ev.target.closest("[data-vl-tab]") : null;
        if (!button) { return; }
        writeTab(button.getAttribute("data-vl-tab"));
        paintTabs();
      });
      inspector.insertBefore(bar, inspector.firstChild);
    }
    paintTabs();
  }
  function paintTabs() {
    var inspector = $(CFG.inspector);
    if (!inspector) { return; }
    var key = readTab();
    inspector.setAttribute("data-vl-inspector", key);
    Array.prototype.forEach.call(inspector.querySelectorAll("[data-vl-tab]"), function (b) {
      b.setAttribute("aria-selected", b.getAttribute("data-vl-tab") === key ? "true" : "false");
    });
  }
  WIN.showInspector = function (key) { writeTab(key); paintTabs(); };
  // ─── 브라우저 탭(D192) — 왼쪽 열의 「클립」(영상 카드) · 「자막」(자막 전체 목록) ───
  // 막대는 무대에 짓는다(`#vl-thumbs`는 다시 그려지고, 그 안을 누르면 원본 뷰어로 바뀐다).
  // 고름은 뷰어를 따른다(`WIN.browserTab`) — 기억하지 않는다.
  function ensureBrowserTabs() {
    var stage = $(CFG.stage);
    if (!stage) { return; }
    var bar = $(CFG.browserTabsId);
    if (!bar) {
      bar = document.createElement("div");
      bar.id = CFG.browserTabsId;
      bar.className = "vl-inspector-tabs";
      bar.setAttribute("role", "tablist");
      bar.setAttribute("aria-label", "브라우저 — 클립 · 자막");
      bar.innerHTML = CFG.browserTabs.map(function (tab) {
        return '<button type="button" role="tab" data-vl-browser-tab="' + tab[0] + '">' +
          tab[1] + "</button>";
      }).join("");
      bar.addEventListener("click", function (ev) {
        var button = ev.target.closest ? ev.target.closest("[data-vl-browser-tab]") : null;
        if (button) { WIN.showBrowser(button.getAttribute("data-vl-browser-tab")); }
      });
    }
    if (bar.parentNode !== stage) { stage.appendChild(bar); }
    setBrowser(WIN.browser);
  }
  function setBrowser(key) {
    WIN.browser = key;
    var stage = $(CFG.stage);
    if (stage && stage.getAttribute("data-vl-browser") !== key) {
      stage.setAttribute("data-vl-browser", key);
    }
    Array.prototype.forEach.call(document.querySelectorAll("[data-vl-browser-tab]"),
      function (b) {
        b.setAttribute("aria-selected", b.getAttribute("data-vl-browser-tab") === key
          ? "true" : "false");
      });
  }
  WIN.showBrowser = function (key) {
    setBrowser(key);
    if (key === CFG.captionsTab) { WIN.setMode(CFG.programMode); }
  };
  // ─── 트랙 손잡이(W-86d) — 열 경계 둘 · (화면 맞춤이면) 위·아래 덱 경계. 비율은 무대 변수 ───
  function readSplit() {
    try { return JSON.parse(W.localStorage.getItem(CFG.splitKey) || "{}") || {}; }
    catch (error) { return {}; }
  }
  function writeSplit(value) {
    try { W.localStorage.setItem(CFG.splitKey, JSON.stringify(value)); }
    catch (error) { /* 편의 */ }
  }
  function frOf(name, saved) {
    if (saved[name]) { return saved[name]; }
    var value = getComputedStyle($(CFG.stage)).getPropertyValue("--vl-" + name + "-fr");
    return parseFloat(value) || 1;
  }
  function pxOf(name) {
    var value = getComputedStyle($(CFG.stage)).getPropertyValue("--vl-" + name);
    return parseFloat(value) || 0;
  }
  function applySplit() {
    var stage = $(CFG.stage);
    if (!stage) { return; }
    var saved = readSplit();
    Object.keys(saved).forEach(function (name) {
      stage.style.setProperty("--vl-" + name + "-fr", saved[name] + "fr");
    });
  }
  var SPLITS = [
    { key: "left", a: "browser", b: "viewer", elA: ["vl-thumbs", CFG.captions], elB: CFG.viewer,
      axis: "x",
      minA: "browser-min", minB: "viewer-min" },
    { key: "right", a: "viewer", b: "inspector", elA: CFG.viewer, elB: CFG.inspector, axis: "x",
      minA: "viewer-min", minB: "inspector-min" },
    // 위 덱의 높이는 브라우저 열이 잰다 — 그 열만 위 덱의 두 줄(뷰어 · 원본 레일)을 다 덮는다.
    { key: "deck", a: "upper-deck", b: "lower-deck", elA: ["vl-thumbs", CFG.captions],
      elB: CFG.deck, axis: "y",
      minA: "deck-min", minB: "deck-min" }
  ];
  // 칸 이름 하나 또는 여럿(보이는 첫 칸 — 「자막」 작업공간이면 브라우저 열이 자막 칸이다).
  function paneOf(ids) {
    var list = typeof ids === "string" ? [ids] : ids;
    for (var i = 0; i < list.length; i++) {
      var el = $(list[i]);
      if (el && el.offsetParent) { return el; }
    }
    return $(list[0]);
  }
  function placeHandles() {
    var stage = $(CFG.stage);
    if (!stage) { return; }
    var box = stage.getBoundingClientRect();
    SPLITS.forEach(function (split) {
      var handle = stage.querySelector('.vl-split[data-split="' + split.key + '"]');
      if (!handle) {
        handle = document.createElement("div");
        handle.className = "vl-split";
        handle.setAttribute("data-split", split.key);
        handle.setAttribute("role", "separator");
        handle.setAttribute("aria-orientation", split.axis === "x" ? "vertical" : "horizontal");
        handle.addEventListener("pointerdown", function (ev) { startSplit(ev, split, handle); });
        stage.appendChild(handle);
      }
      var a = paneOf(split.elA);
      var b = paneOf(split.elB);
      var fit = stage.getAttribute("data-vl-fit") === CFG.fitOn;
      var show = a && b && a.offsetParent && b.offsetParent && (split.axis === "x" || fit);
      var ra = show ? a.getBoundingClientRect() : null;
      var rb = show ? b.getBoundingClientRect() : null;
      // 좁은 화면은 칸을 쌓는다 — 나란히(가로) · 위아래(세로)로 붙어 있을 때만 손잡이를 보인다.
      if (show) { show = split.axis === "x" ? ra.right <= rb.left + 1 : ra.bottom <= rb.top + 1; }
      handle.hidden = !show;
      if (!show) { return; }
      if (split.axis === "x") {
        handle.style.left = ((ra.right + rb.left) / 2 - box.left) + "px";
        handle.style.top = (ra.top - box.top) + "px";
        handle.style.height = Math.max(ra.height, 24) + "px";
      } else {
        handle.style.top = ((ra.bottom + rb.top) / 2 - box.top) + "px";
        handle.style.left = "0px";
        handle.style.width = box.width + "px";
      }
    });
  }
  function startSplit(ev, split, handle) {
    var stage = $(CFG.stage);
    var a = paneOf(split.elA);
    var b = paneOf(split.elB);
    if (!stage || !a || !b) { return; }
    ev.preventDefault();
    var saved = readSplit();
    var size = split.axis === "x" ? "width" : "height";
    var start = { at: split.axis === "x" ? ev.clientX : ev.clientY,
      pxA: a.getBoundingClientRect()[size], pxB: b.getBoundingClientRect()[size],
      frA: frOf(split.a, saved), frB: frOf(split.b, saved) };
    try { handle.setPointerCapture(ev.pointerId); }
    catch (error) { /* 잡지 못해도 손잡이 위 끌기는 된다 */ }
    function move(e) {
      var delta = (split.axis === "x" ? e.clientX : e.clientY) - start.at;
      var next = WIN.splitFr(start.frA, start.frB, start.pxA, start.pxB, delta,
        pxOf(split.minA), pxOf(split.minB));
      saved[split.a] = Math.round(next[0] * 100) / 100;
      saved[split.b] = Math.round(next[1] * 100) / 100;
      stage.style.setProperty("--vl-" + split.a + "-fr", saved[split.a] + "fr");
      stage.style.setProperty("--vl-" + split.b + "-fr", saved[split.b] + "fr");
      placeHandles();
    }
    function up() {
      handle.removeEventListener("pointermove", move);
      handle.removeEventListener("pointerup", up);
      writeSplit(saved);
    }
    handle.addEventListener("pointermove", move);
    handle.addEventListener("pointerup", up);
  }
  // 두 번 누르면 그 경계를 기본 비율로 돌린다.
  document.addEventListener("dblclick", function (ev) {
    var handle = ev.target.closest ? ev.target.closest(".vl-split") : null;
    if (!handle) { return; }
    var key = handle.getAttribute("data-split");
    var split = SPLITS.filter(function (s) { return s.key === key; })[0];
    var saved = readSplit();
    delete saved[split.a];
    delete saved[split.b];
    writeSplit(saved);
    $(CFG.stage).style.removeProperty("--vl-" + split.a + "-fr");
    $(CFG.stage).style.removeProperty("--vl-" + split.b + "-fr");
    placeHandles();
  });
  // ─── 화면 맞춤(W-86c) — 켜면 무대를 화면 높이에 묶고 위·아래 덱을 토큰 비율로 나눈다 ───
  function readFit() {
    // 처음(기억 없음)에는 켠다 — 한 화면이 기본이다(W-102, D175). 끄면 그 브라우저가 기억한다.
    try {
      var stored = W.localStorage.getItem(CFG.fitKey);
      return stored === null || stored === CFG.fitOn;
    } catch (error) { return true; }
  }
  function writeFit(on) {
    try { W.localStorage.setItem(CFG.fitKey, on ? CFG.fitOn : ""); } catch (error) { /* 편의 */ }
  }
  function paintFit() {
    var stage = $(CFG.stage);
    var on = readFit();
    if (stage) {
      if (on) { stage.setAttribute("data-vl-fit", CFG.fitOn); }
      else { stage.removeAttribute("data-vl-fit"); }
    }
    var button = document.getElementById("vl-fit-toggle");
    if (button) { button.setAttribute("aria-pressed", on ? "true" : "false"); }
    placeHandles();
  }
  function ensureFit() {
    var deck = $(CFG.deck);
    if (!deck) { return; }
    if (!deck.querySelector(".vl-deck-tools")) {
      var tools = document.createElement("div");
      tools.className = "vl-deck-tools";
      tools.innerHTML = '<span class="vl-workspaces" role="group" aria-label="작업공간">' +
        CFG.workspaces.map(function (w) {
          return '<button type="button" data-vl-workspace-pick="' + w[0] + '"' +
            ' aria-pressed="false" title="작업공간 — ' + w[1] + '">' + w[1] + "</button>";
        }).join("") + "</span>" +
        '<button type="button" id="vl-fit-toggle" aria-pressed="false"' +
        ' title="위 덱 · 아래 덱을 화면 높이에 맞춰 나눈다(Final Cut 창처럼)">화면 맞춤</button>';
      tools.addEventListener("click", function (ev) {
        var pick = ev.target.closest ? ev.target.closest("[data-vl-workspace-pick]") : null;
        if (pick) { WIN.setWorkspace(pick.getAttribute("data-vl-workspace-pick")); return; }
        if (!(ev.target.closest && ev.target.closest("#vl-fit-toggle"))) { return; }
        writeFit(!readFit());
        paintFit();
      });
      deck.insertBefore(tools, deck.firstChild);
    }
    paintFit();
  }
  // ─── 작업공간(W-87c D152 → D178) — 재생기의 자막 머리 · 목록 · 입력칸(`.tl-cues-head` ·
  // `.tl-cues-body`)은 늘 재생기 밖에 둔다(노드째 — 청취자 그대로). 「기본」이면 오른쪽 위
  // 인스펙터(「분석」 탭, 타임라인 뷰어일 때)에, 「자막」(Subtitle Edit식)이면 왼쪽 브라우저 열에.
  // 그래서 아래 덱의 타임라인은 화면 폭 전체를 쓴다. 재생기가 다시 그려지면 새 노드를 다시 옮긴다.
  function readWorkspace() {
    try { return W.localStorage.getItem(CFG.workspaceKey) === CFG.captionsMode ? CFG.captionsMode
      : CFG.basicMode; }
    catch (error) { return CFG.basicMode; }
  }
  function writeWorkspace(key) {
    try { W.localStorage.setItem(CFG.workspaceKey, key); } catch (error) { /* 편의 */ }
  }
  function captionsHolder() {
    var holder = $(CFG.captions);
    if (!holder) {
      holder = document.createElement("div");
      holder.id = CFG.captions;
      holder.setAttribute("data-vl-own-keys", "");
      holder.setAttribute("aria-label", "자막 목록 · 입력칸");
      if (typeof ResizeObserver === "function") {
        new ResizeObserver(function () {
          var width = holder.getBoundingClientRect().width;
          holder.classList.toggle("is-narrow", width > 0 && width < CFG.captionsNarrowPx);
          holder.classList.toggle("is-tight", width > 0 && width < CFG.captionsTightPx);
        }).observe(holder);
      }
    }
    return holder;
  }
  // 입력칸 그릇(D192) — 인스펙터 「분석」 탭 끝에 둔다(타임라인 뷰어일 때만 보인다).
  function editorHolder() {
    var editor = $(CFG.editor);
    if (!editor) {
      editor = document.createElement("div");
      editor.id = CFG.editor;
      editor.setAttribute("data-vl-own-keys", "");
      editor.setAttribute("aria-label", "고른 자막 편집");
    }
    var inspector = $(CFG.inspector);
    if (inspector && editor.parentNode !== inspector) { inspector.appendChild(editor); }
    return editor;
  }
  function empty(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }
  // 재생기가 새로 그린 머리 · 몸통을 받는다 — 두 그릇을 다 비우고(낡은 입력칸이 아이디를 잡지
  // 않게) 새 노드를 옮긴다. 타임라인이 없어지면 비운다.
  function adoptCaptions(holder, editor) {
    var live = "#" + CFG.deck + " .tl-root:not(.tl-empty) ";
    var deckBody = document.querySelector(live + ".tl-cues-body");
    var deckHead = document.querySelector(live + ".tl-cues-head");
    if (deckBody) {
      empty(holder);
      empty(editor);
      if (deckHead) { holder.appendChild(deckHead); }
      holder.appendChild(deckBody);
    } else if (!document.querySelector("#" + CFG.deck + " .tl-root:not(.tl-empty)")) {
      empty(holder);
      empty(editor);
    }
  }
  // 입력칸은 노드째 옮긴다 — 「기본」이면 인스펙터 그릇, 「자막」이면 목록 몸통 아래(D152 그대로).
  function placeEditor(key, holder, editor) {
    var body = holder.querySelector(".tl-cues-body");
    var edit = holder.querySelector(".tl-cue-edit") || editor.querySelector(".tl-cue-edit");
    if (!body || !edit) { return; }
    var home = key === CFG.captionsMode ? body : editor;
    if (edit.parentNode !== home) { home.appendChild(edit); }
  }
  function placeCaptions() {
    var key = readWorkspace();
    var stage = $(CFG.stage);
    if (!stage) { return; }
    stage.setAttribute("data-vl-workspace", key);
    // 머리 · 목록은 두 작업공간 모두 브라우저 열이다(「기본」이면 「자막」 탭, D192).
    var holder = captionsHolder();
    if (holder.parentNode !== stage) { stage.appendChild(holder); }
    var editor = editorHolder();
    adoptCaptions(holder, editor);
    placeEditor(key, holder, editor);
    Array.prototype.forEach.call(document.querySelectorAll("[data-vl-workspace-pick]"),
      function (b) {
        b.setAttribute("aria-pressed", b.getAttribute("data-vl-workspace-pick") === key
          ? "true" : "false");
      });
  }
  WIN.setWorkspace = function (key) {
    writeWorkspace(key);
    placeCaptions();
    if (key === CFG.captionsMode && WIN.stageNode) { WIN.setMode(CFG.programMode); }
    placeHandles();
  };
  function settle() {
    if (!WIN.stageNode) {
      var found = document.querySelector("#" + CFG.deck + " .tl-root:not(.tl-empty)");
      if (found) { WIN.adoptProgram(found); }
    }
    if (WIN.stageNode && !WIN.stageNode.isConnected) { ensureProgram(); }
    ensureTabs();
    ensureFit();
    placeCaptions();
    ensureBrowserTabs();
    applySplit();
    placeHandles();
    watchSizes();
    paint();
  }
  // 칸 크기는 글자·그림이 늦게 들어와도 바뀐다(문서 노드는 그대로) — 크기를 지켜 손잡이를 옮긴다.
  var sizeWatch = null;
  var sizePending = false;
  function watchSizes() {
    if (typeof ResizeObserver !== "function") { return; }
    if (!sizeWatch) {
      sizeWatch = new ResizeObserver(function () {
        if (sizePending) { return; }
        sizePending = true;
        W.requestAnimationFrame(function () { sizePending = false; placeHandles(); });
      });
    }
    [CFG.stage, "vl-thumbs", CFG.viewer, CFG.inspector, CFG.deck].forEach(function (id) {
      var el = $(id);
      if (el) { sizeWatch.observe(el); }
    });
  }
  W.addEventListener("resize", function () { placeHandles(); });
  // ⌥1–4 — 칸으로 초점을 옮긴다(타임라인은 클립 띠 — 재생기 키가 그 창의 뜻으로 받는다).
  document.addEventListener("keydown", function (ev) {
    var t = ev.target;
    var inText = !!t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName || ""));
    var id = WIN.paneFor(CFG.paneKeys, ev, inText);
    // 브라우저 열은 보이는 칸 — 「자막」 탭이면 자막 목록(D192).
    var pane = !id ? null : id === "vl-thumbs" ? paneOf(["vl-thumbs", CFG.captions]) : $(id);
    if (!pane) { return; }
    var target = (id === CFG.deck && pane.querySelector(".tl-strip")) ||
      (pane.id === CFG.captions && pane.querySelector(".tl-cue-list")) || pane;
    if (!target.hasAttribute("tabindex")) { target.setAttribute("tabindex", "-1"); }
    target.focus({ preventScroll: false });
    ev.preventDefault();
    ev.stopPropagation();
  }, true);
  if (typeof MutationObserver === "function") {
    var pending = false;
    new MutationObserver(function () {
      if (pending) { return; }
      pending = true;
      W.requestAnimationFrame(function () { pending = false; settle(); });
    }).observe(document.body, { childList: true, subtree: true });
  }
  settle();
})();
"""


def window_bind_js() -> str:
    """순수 핵심 + 문서 청취자 — 자리 이름·탭은 데이터로 싣는다."""
    config = {
        "program": PROGRAM_ID,
        "stage": STAGE_ID,
        "viewer": VIEWER_ID,
        "deck": DECK_ID,
        "inspector": INSPECTOR_ID,
        "source": SOURCE,
        "programMode": PROGRAM,
        "storageKey": STORAGE_KEY,
        "fitKey": FIT_STORAGE_KEY,
        "fitOn": FIT_ON,
        "splitKey": SPLIT_STORAGE_KEY,
        "captions": CAPTIONS_ID,
        "editor": EDITOR_ID,
        "browserTabsId": BROWSER_TABS_ID,
        "browserTabs": [list(pair) for pair in BROWSER_TABS],
        "clipsTab": CLIPS_TAB,
        "captionsTab": CAPTIONS_TAB,
        "captionsNarrowPx": CAPTIONS_NARROW_PX,
        "captionsTightPx": CAPTIONS_TIGHT_PX,
        "workspaceKey": WORKSPACE_STORAGE_KEY,
        "basicMode": BASIC,
        "captionsMode": CAPTIONS,
        "workspaces": [list(pair) for pair in WORKSPACES],
        "tabs": [[key, label, list(ids)] for key, label, ids in INSPECTOR_TABS],
        "paneKeys": [[code, pane] for code, pane, _label, _keys in PANE_KEYS],
    }
    return WINDOW_CORE_JS + _BIND_JS.replace("__CONFIG__", json.dumps(config, ensure_ascii=False))


def window_css() -> str:
    """뷰어 쪽과 인스펙터 탭 — 고른 쪽만 보인다(숨길 뿐 지우지 않는다)."""
    hide_share = ", ".join(
        f'#{INSPECTOR_ID}[data-vl-inspector="{ANALYSIS}"] #{elem}' for elem in INSPECTOR_TABS[1][2]
    )
    hide_analysis = ", ".join(
        f'#{INSPECTOR_ID}[data-vl-inspector="{SHARE}"] #{elem}' for elem in INSPECTOR_TABS[0][2]
    )
    source = f'#{STAGE_ID}[data-vl-fit="{FIT_ON}"]:not([data-vl-viewer="{PROGRAM}"])'
    share = f':has(#{INSPECTOR_ID}[data-vl-inspector="{SHARE}"])'
    basic = f'#{STAGE_ID}[data-vl-workspace="{BASIC}"]:has(#{CAPTIONS_ID} .tl-cues-body)'
    captions_tab = (
        f'#{STAGE_ID}[data-vl-workspace="{BASIC}"][data-vl-browser="{CAPTIONS_TAB}"]'
        f":has(#{CAPTIONS_ID} .tl-cues-body)"
    )
    return f"""
/* 뷰어 하나(W-86b, D148) — 원본(source)이면 원본 재생기, 타임라인(program)이면 타임라인 화면. */
#{PROGRAM_ID} {{ display: none; flex: 1 1 auto; min-height: 0; }}
#{STAGE_ID}[data-vl-viewer="{PROGRAM}"] #{PROGRAM_ID} {{ display: flex; flex-direction: column; }}
#{STAGE_ID}[data-vl-viewer="{PROGRAM}"] #{VIEWER_ID} .vl-video-surface {{ display: none; }}
#{PROGRAM_ID} .tl-stage {{ flex: 1 1 auto; }}
#{PROGRAM_ID} .tl-frame {{ height: var(--vl-deck-viewer-h); }}
/* 인스펙터 탭(W-86b) — 「분석」 · 「공유」. 고른 탭의 칸만 보인다. */
.vl-inspector-tabs {{ display: flex; gap: 0; border: 1px solid var(--vl-line-strong);
  border-radius: 4px; overflow: hidden; flex: none; background: var(--vl-surface-raised); }}
.vl-inspector-tabs button {{ flex: 1 1 0; height: 28px; border: 0; background: transparent;
  color: var(--vl-ink-muted); font: inherit; font-size: 12px; cursor: pointer; }}
.vl-inspector-tabs button + button {{ border-left: 1px solid var(--vl-line-strong); }}
.vl-inspector-tabs button[aria-selected="true"] {{ background: var(--vl-accent-soft);
  color: var(--vl-ink); box-shadow: inset 0 -2px 0 var(--vl-accent-ink); }}
{hide_share} {{ display: none !important; }}
{hide_analysis} {{ display: none !important; }}
/* 트랙 손잡이(W-86d, D151) — 열 경계 둘 · 화면 맞춤이면 위·아래 덱 경계.
   끌면 비율, 두 번 누르면 기본. */
#{STAGE_ID} {{ position: relative; }}
.vl-split {{ position: absolute; z-index: 5; touch-action: none; }}
.vl-split[hidden] {{ display: none; }}
/* 손잡이는 무대(그라디오 줄)의 바로 아래 자식이라 그라디오의 `min-width: min(160px, 100%)`를
   받아 160px로 부풀었다 — 「분석」 탭과 뷰어 왼쪽 가장자리를 덮어 누름을 가로챘다. 8px로 묶는다. */
#{STAGE_ID} > .vl-split[aria-orientation="vertical"] {{ width: 8px; min-width: 0 !important;
  flex: 0 0 8px; margin-left: -4px; cursor: col-resize; }}
#{STAGE_ID} > .vl-split[aria-orientation="horizontal"] {{ height: 8px; min-height: 0 !important;
  margin-top: -4px; cursor: row-resize; }}
.vl-split::after {{ content: ""; position: absolute; background: transparent;
  pointer-events: none; }}
.vl-split[aria-orientation="vertical"]::after {{ top: 0; bottom: 0; left: 3px; width: 2px; }}
.vl-split[aria-orientation="horizontal"]::after {{ left: 0; right: 0; top: 3px; height: 2px; }}
.vl-split:hover {{ background: var(--vl-accent-soft); }}
.vl-split:hover::after {{ background: var(--vl-accent-ink); }}
/* 뷰어 표지(U7) — 지금 보이는 쪽이 원본인지 타임라인인지. 표시만 한다(누름을 받지 않는다). */
#{VIEWER_ID} {{ position: relative; }}
#{VIEWER_ID}:has(#visual-video[src])::before,
#{STAGE_ID}[data-vl-viewer="{PROGRAM}"] #{VIEWER_ID}::before {{ content: "원본";
  position: absolute; top: 8px; left: 8px; z-index: 4; padding: 2px 8px; border-radius: 4px;
  pointer-events: none; font-size: 12px; font-weight: 600; line-height: 16px;
  background: var(--vl-video-overlay); color: var(--vl-on-video-overlay); }}
#{STAGE_ID}[data-vl-viewer="{PROGRAM}"] #{VIEWER_ID}::before {{ content: "타임라인"; }}
#{STAGE_ID}[data-vl-viewer="{PROGRAM}"] #visual-note {{ display: none; }}
/* 화면 맞춤(W-86c, D150) — 덱 머리의 단추. 켜면(넓은 화면, 타임라인이 있을 때) 무대를
   화면 높이에 묶고 위 덱(재생기 줄)과 아래 덱을 토큰 비율로 나눈다 — 덱과 뷰어는 제 칸
   안에서 스크롤·맞춤한다. */
/* 자막 칸(D178 → D192) — 재생기의 자막 머리 · 목록 · 입력칸은 재생기 밖이다. 머리 · 목록은 왼쪽
   브라우저 열(「기본」이면 「자막」 탭, 「자막」 작업공간(D152)이면 열 전체), 입력칸은 「기본」이면
   인스펙터 「분석」 탭(타임라인 뷰어일 때 — 원본 뷰어면 원본 분석 칸이 보인다), 「자막」이면 목록
   아래. 아래 덱 타임라인은 화면 폭 전체를 쓴다. 비면(재생기 없음) 보이지 않는다. */
#{CAPTIONS_ID}, #{EDITOR_ID} {{ display: none; }}
#{CAPTIONS_ID} .tl-cues-head {{ display: flex; gap: 6px; align-items: center; flex-wrap: wrap;
  flex: none; font-size: 12px; }}
#{CAPTIONS_ID} .tl-cues-head button, #{CAPTIONS_ID} .tl-cues-body button,
#{EDITOR_ID} button {{ font: inherit;
  font-size: 12px; padding: 1px 8px; border-radius: 4px; cursor: pointer;
  border: 1px solid var(--vl-line-strong); background: var(--vl-surface-raised);
  color: var(--vl-ink); }}
#{CAPTIONS_ID} .tl-cues-body {{ display: flex; flex-direction: column; gap: 6px;
  flex: 1 1 auto; min-height: 0; }}
#{CAPTIONS_ID} .tl-cue-list {{ flex: 1 1 auto; max-height: 50vh; min-height: 84px; }}
#{STAGE_ID}[data-vl-fit="{FIT_ON}"] #{CAPTIONS_ID} .tl-cue-list {{ max-height: none; }}
#{CAPTIONS_ID} .tl-cue-edit, #{EDITOR_ID} .tl-cue-edit {{ flex: none; gap: 3px; }}
/* 「자막」 작업공간에서는 입력칸을 목록 아래에 낮게(두 줄) — 목록이 더 많은 줄을 받는다. 끌어 키울
   수 있다. 인스펙터의 입력칸(「기본」)은 제 높이다. */
#{CAPTIONS_ID} .tl-cue-edit textarea {{ min-height: 40px; height: 44px; }}
#{CAPTIONS_ID} .tl-cue-edit .tl-cue-warn {{ min-height: 0; }}
/* 좁은 칸(브라우저 열 약 530px)에서는 「끝」·「간격」 열을 접는다 — 시작 · 길이 · 문자/초와
   입력칸의 시각이 남는다(14인치 1512×900에서 머리가 두 줄로 접혀 한 줄만 보였다). 칸이 넓어지면
   다 보인다. 그라디오가 `@container`를 걸러 내므로 칸 폭은 실행본이 재 `is-narrow`를 단다. */
#{CAPTIONS_ID}.is-narrow .tl-cue-row, #{CAPTIONS_ID}.is-narrow .tl-cue-grid-head {{
  column-gap: 6px; padding: 3px 6px; grid-template-columns: 2em 6.2em 3em minmax(0, 1fr) 3.8em; }}
#{CAPTIONS_ID}.is-narrow .tl-cue-list.is-translation .tl-cue-row,
#{CAPTIONS_ID}.is-narrow .tl-cue-list.is-translation .tl-cue-grid-head {{
  grid-template-columns: 2em 6.2em 3em minmax(0, 1fr) minmax(0, 1fr) 3.8em; }}
#{CAPTIONS_ID}.is-narrow .tl-cue-row > :nth-child(3),
#{CAPTIONS_ID}.is-narrow .tl-cue-grid-head > :nth-child(3),
#{CAPTIONS_ID}.is-narrow .tl-cue-row > :nth-last-child(2),
#{CAPTIONS_ID}.is-narrow .tl-cue-grid-head > :nth-last-child(2) {{ display: none; }}
/* 아주 좁은 칸(좁은 화면의 브라우저 열, D192)은 번호와 글(번역 모드면 영어)만 — 시각은 입력칸에
   있다. 글 열이 0으로 눌려 사라졌다. */
#{CAPTIONS_ID}.is-tight .tl-cue-row, #{CAPTIONS_ID}.is-tight .tl-cue-grid-head {{
  grid-template-columns: 2em minmax(0, 1fr); }}
#{CAPTIONS_ID}.is-tight .tl-cue-list.is-translation .tl-cue-row,
#{CAPTIONS_ID}.is-tight .tl-cue-list.is-translation .tl-cue-grid-head {{
  grid-template-columns: 2em minmax(0, 1fr) minmax(0, 1fr); }}
#{CAPTIONS_ID}.is-tight .tl-cue-row > :nth-child(2),
#{CAPTIONS_ID}.is-tight .tl-cue-grid-head > :nth-child(2),
#{CAPTIONS_ID}.is-tight .tl-cue-row > :nth-child(4),
#{CAPTIONS_ID}.is-tight .tl-cue-grid-head > :nth-child(4),
#{CAPTIONS_ID}.is-tight .tl-cue-row > :last-child,
#{CAPTIONS_ID}.is-tight .tl-cue-grid-head > :last-child {{ display: none; }}
#{CAPTIONS_ID}[data-tl-pane="captions"] .tl-cues-head,
#{CAPTIONS_ID}[data-tl-pane="captions"] .tl-cue-list {{
  box-shadow: 0 0 0 2px var(--vl-accent-ink); border-radius: 4px; }}
/* 브라우저 탭(D192) — 「기본」에서 타임라인이 있으면 왼쪽 열 맨 위에 「클립」·「자막」. 막대는 열과
   같은 격자 칸 위쪽에 겹쳐 서고 열의 내용은 막대 높이만큼 내려선다 — 무대 줄을 더하지 않는다(맞춤
   바닥 계산의 줄 수 그대로). 「자막」 탭이면 카드 대신 자막 머리 · 목록이 열을 받는다. */
#{STAGE_ID} {{ --vl-browser-tabs-room: calc(var(--vl-browser-tabs-h) + var(--vl-space-2)); }}
#{BROWSER_TABS_ID} {{ display: none; }}
{basic} #{BROWSER_TABS_ID} {{ display: flex;
  grid-area: thumbs; align-self: start; z-index: 1; box-sizing: border-box;
  height: var(--vl-browser-tabs-h); min-width: 0 !important; }}
{basic} #vl-thumbs {{ margin-top: var(--vl-browser-tabs-room); }}
{captions_tab} #vl-thumbs {{ display: none; }}
{captions_tab} #{CAPTIONS_ID} {{ display: flex;
  grid-area: thumbs; flex-direction: column; flex-wrap: nowrap; gap: 6px; min-width: 0;
  min-height: 0; margin-top: var(--vl-browser-tabs-room); overflow: hidden; }}
/* 타임라인 뷰어의 「분석」 탭은 고른 자막의 입력칸 하나다 — 원본의 승인 범위는 원본 뷰어에서
   보인다. */
#{STAGE_ID}[data-vl-workspace="{BASIC}"][data-vl-viewer="{PROGRAM}"]
  #{INSPECTOR_ID}[data-vl-inspector="{ANALYSIS}"] #{EDITOR_ID}:has(.tl-cue-edit) {{
  display: flex; flex-direction: column; gap: 6px; flex: none; }}
#{STAGE_ID}[data-vl-workspace="{BASIC}"][data-vl-viewer="{PROGRAM}"]
  #{INSPECTOR_ID}:has(#{EDITOR_ID} .tl-cue-edit) #vl-approval-mode {{ display: none; }}
/* 그 빈 틀(그라디오 form — 테두리 2px + 간격 6px)까지 접는다(2026-11-24 — 16:10 화면). */
#{STAGE_ID}[data-vl-workspace="{BASIC}"][data-vl-viewer="{PROGRAM}"]
  #{INSPECTOR_ID}:has(#{EDITOR_ID} .tl-cue-edit)
  .form:has(> #vl-approval-mode) {{ display: none; }}
#{STAGE_ID}[data-vl-workspace="{BASIC}"][data-vl-viewer="{PROGRAM}"]
  #{INSPECTOR_ID}[data-vl-inspector="{ANALYSIS}"]:has(#{EDITOR_ID} .tl-cue-edit) {{
  overflow: hidden auto; max-height: none; display: flex; flex-direction: column; }}
#{STAGE_ID}[data-vl-workspace="{CAPTIONS}"]:has(#{CAPTIONS_ID} .tl-cues-body) #vl-thumbs {{
  display: none; }}
#{STAGE_ID}[data-vl-workspace="{CAPTIONS}"] #{CAPTIONS_ID}:has(.tl-cues-body) {{ display: flex;
  grid-area: thumbs; flex-direction: column; flex-wrap: nowrap; gap: 6px; min-width: 0;
  min-height: 0; overflow: auto; }}
#{STAGE_ID}[data-vl-workspace="{CAPTIONS}"] .tl-lane {{ height: var(--vl-caption-lane-h); }}
/* 맞춤이면 레인은 덱 남은 높이를 받되 그 높이 아래로 줄지 않는다 — 고정 높이가 덱 밖으로 18px
   넘쳐 숨었다(2026-11-24 — 16:10 화면, 바닥은 실행본이 이 최소로 잰다). */
#{STAGE_ID}[data-vl-workspace="{CAPTIONS}"] .tl-root.is-fit .tl-lane {{ height: 100%;
  min-height: var(--vl-caption-lane-h); }}
.vl-workspaces {{ display: inline-flex; margin-right: auto; }}
.vl-workspaces button + button {{ border-left: 0; }}
.vl-workspaces button[aria-pressed="true"] {{ background: var(--vl-accent-soft); }}
.vl-deck-tools {{ display: flex; justify-content: flex-end; gap: 6px; }}
.vl-deck-tools button {{ font: inherit; font-size: 12px; padding: 1px 8px; border-radius: 4px;
  border: 1px solid var(--vl-line-strong); background: var(--vl-surface-raised);
  color: var(--vl-ink); cursor: pointer; }}
.vl-deck-tools button[aria-pressed="true"] {{ background: var(--vl-accent-soft); }}
@media (min-width: 1051px) {{
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"]:has(#{DECK_ID} .tl-root:not(.tl-empty)) {{
    height: max(var(--vl-stage-min-h), calc(100vh - var(--vl-stage-top)));
    grid-template-areas: "thumbs player quote" "thumbs timeline ranges" "deck deck deck"
      "foot foot foot";
    /* 줄 바닥은 재생기 실행본이 잰다(fitFloors, 2026-11-24 — 16:10 화면) — 영상 · 자막 목록이
       먼저 줄고, 바닥의 합이 화면보다 크면 무대가 길어진다(숨기지 않는다). */
    grid-template-rows:
      minmax(max(var(--vl-upper-floor, 0px), var(--vl-deck-min)), var(--vl-upper-deck-fr)) auto
      minmax(var(--vl-deck-floor, 0px), var(--vl-lower-deck-fr)) var(--vl-statusline-h);
    min-height: var(--vl-fit-need, 0px);
    --vl-viewer-video-h: auto; --vl-viewer-video-flex: 1 1 auto; }}
  /* 덱 머리 한 줄 — 작업공간 단추 · 요약 · 「화면 맞춤」. 도구 묶음은 풀 뿐(누름 배선 그대로). */
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #{DECK_ID} {{ display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto; column-gap: 8px; align-content: start; }}
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #{DECK_ID} > * {{ grid-column: 1 / -1; }}
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #{DECK_ID} > .vl-deck-tools {{ display: contents; }}
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #{DECK_ID} .vl-workspaces {{ grid-column: 1; grid-row: 1;
    margin-right: 0; }}
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #{DECK_ID} #vl-fit-toggle {{ grid-column: 3; grid-row: 1; }}
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #{DECK_ID} > #vl-timeline-summary {{ grid-column: 2;
    grid-row: 1; align-self: center; min-width: 0 !important; }}
  /* 인스펙터는 위 덱 칸 안에서 스크롤 · 패널은 「고급 도구」 길이라 맞춤에서는 접는다. */
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #{INSPECTOR_ID} {{ max-height: none; min-height: 0; }}
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #vl-panel {{ display: none; }}
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #vl-ranges {{ max-height: var(--vl-rail-h); }}
  /* 원본 레일 · 추천 구간은 원본 쪽 칸이다 — 뷰어가 타임라인이면 접어 위 덱을 넓힌다. */
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"][data-vl-viewer="{PROGRAM}"] #visual-timeline,
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"][data-vl-viewer="{PROGRAM}"] #vl-ranges {{ display: none; }}
  /* 원본 뷰어(클립을 고른 때, D191) — 영상이 가운데 열 위 덱 전체를 받고, 원본 구간(등급 막대 ·
     표시 줄)과 내보낼 부분은 오른쪽 인스펙터 「분석」 탭 아래에 선다. 인스펙터 머리와 원본
     구간은 제 높이를 다 받고(`max-content` — 스크롤 칸이라 `auto`면 맞춤 높이에 눌려 막대가
     안쪽 스크롤에 숨는다, 숨기지 않는다 D188) 늘고 주는 줄은 내보낼 부분(셋째)이다 — 맞춤 바닥
     계산(`fitFloors`)이 `--vl-upper-flex-row` · `--vl-upper-flex-min`으로 안다. 칸은 옮기지 않고
     자리만 바꾼다(그리기 · 청취자 그대로). 좁은 열이라 단추를 조금 작게 한다. */
  {source}:has(#{DECK_ID} .tl-root:not(.tl-empty)) {{
    grid-template-areas: "thumbs player quote" "thumbs player timeline" "thumbs player ranges"
      "deck deck deck" "foot foot foot";
    grid-template-rows: max-content max-content
      minmax(max(var(--vl-upper-floor, 0px), var(--vl-upper-flex-min)), var(--vl-upper-deck-fr))
      minmax(var(--vl-deck-floor, 0px), var(--vl-lower-deck-fr)) var(--vl-statusline-h);
    --vl-upper-flex-row: 2; --vl-upper-flex-min: var(--vl-ranges-min); }}
  {source} #visual-timeline {{ padding-top: 0; }}
  {source} #visual-timeline .vl-btn {{ padding: 2px 8px; font-size: 12px; }}
  {source} #visual-timeline .vl-transport,
  {source} #visual-timeline .vl-markbar {{ gap: 4px 6px; }}
  {source} #vl-ranges {{ max-height: none; }}
  /* 「공유」 탭이면 인스펙터가 오른쪽 열 전체다 — 원본 구간은 「분석」 탭 몫이다. */
  {source}{share}:has(#{DECK_ID} .tl-root:not(.tl-empty)) {{
    grid-template-areas: "thumbs player quote" "thumbs player quote" "thumbs player quote"
      "deck deck deck" "foot foot foot"; }}
  {source}{share} #{INSPECTOR_ID} {{ overflow: hidden auto; }}
  {source}{share} #visual-timeline,
  {source}{share} #vl-ranges {{ display: none; }}
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #{DECK_ID} {{ min-height: 0; overflow: hidden auto; }}
  #{STAGE_ID}[data-vl-fit="{FIT_ON}"] #{PROGRAM_ID} .tl-frame {{ height: 100%; }}
}}
"""
