(function () {
  const DATA = JSON.parse(document.getElementById("studioData").textContent || "{}");
  const STICKERS = DATA.stickers || [];
  const POSTERS = DATA.posters || [];
  const ALL_ASSETS = DATA.all || [];

  const SIZES = {
    poster: { w: 1080, h: 1350 },
    portrait: { w: 1080, h: 1920 },
    square: { w: 1080, h: 1080 },
    banner: { w: 1200, h: 628 },
  };

  const $ = (id) => document.getElementById(id);
  const stageCanvas = $("stageCanvas");
  const holder = $("canvasHolder");
  const wrap = $("stageWrap");
  const statusEl = $("studioStatus");
  let scale = 1;
  let selectedId = null;
  let history = [];
  let future = [];
  let uidCounter = 1;

  function uid() { uidCounter += 1; return "el" + Date.now().toString(36) + uidCounter; }
  function clone(obj) { return JSON.parse(JSON.stringify(obj)); }
  function setStatus(text) { if (statusEl) statusEl.textContent = text; }

  const TEMPLATES = [
    {
      id: "alert", name: "红蓝警示 · 全民反诈", preview: "linear-gradient(135deg,#10243e 0%,#1c3f63 55%,#ff4d6d 100%)",
      previewText: "全民反诈\n你我同行", bg: "#10243e",
      elements: [
        { type: "shape", shapeKind: "rect", x: 0, y: 0, w: 1080, h: 28, fill: "#ff4d6d" },
        { type: "shape", shapeKind: "pill", x: 80, y: 128, w: 380, h: 64, fill: "#ff4d6d" },
        { type: "text", text: "CAMPUS ANTI-FRAUD", x: 80, y: 128, w: 380, h: 64, fontSize: 28, color: "#ffffff", bold: true, align: "center" },
        { type: "text", text: "全民反诈\n你我同行", x: 80, y: 300, w: 920, h: 420, fontSize: 142, color: "#ffffff", bold: true, align: "left" },
        { type: "shape", shapeKind: "rect", x: 80, y: 780, w: 130, h: 12, fill: "#ffd166" },
        { type: "text", text: "不轻信 · 不透露 · 不转账", x: 80, y: 830, w: 900, h: 90, fontSize: 54, color: "#ffe8ef", bold: true, align: "left" },
        { type: "text", text: "陌生链接不点击，可疑转账先核实，\n遇到诈骗第一时间拨打 96110。", x: 80, y: 960, w: 860, h: 140, fontSize: 36, color: "#c9d9ee", bold: false, align: "left" },
        { type: "shape", shapeKind: "pill", x: 80, y: 1180, w: 560, h: 92, fill: "#ff4d6d" },
        { type: "text", text: "反诈专线 96110", x: 80, y: 1180, w: 560, h: 92, fontSize: 46, color: "#ffffff", bold: true, align: "center" },
      ],
      sticker: { index: 0, x: 760, y: 1000, w: 250, h: 250 },
    },
    {
      id: "brush", name: "刷单返利 · 预警海报", preview: "linear-gradient(135deg,#fff4e8,#ffd9a8 60%,#ff7a59)", bg: "#fff4e8",
      previewText: "刷单返利\n都是诈骗", elements: [
        { type: "shape", shapeKind: "rect", x: 0, y: 0, w: 1080, h: 220, fill: "#ff7a59" },
        { type: "text", text: "反诈预警 · 兼职陷阱", x: 70, y: 70, w: 920, h: 84, fontSize: 48, color: "#ffffff", bold: true, align: "left" },
        { type: "text", text: "刷单返利\n都是诈骗", x: 70, y: 320, w: 940, h: 380, fontSize: 146, color: "#b93822", bold: true, align: "left" },
        { type: "text", text: "凡是要求先垫付本金的兼职一律拒绝！", x: 74, y: 740, w: 920, h: 78, fontSize: 44, color: "#7a3a22", bold: true, align: "left" },
        { type: "shape", shapeKind: "rect", x: 70, y: 860, w: 940, h: 230, fill: "#ffffff", radius: 32 },
        { type: "text", text: "小额返利是诱饵，大额垫付才是目的。\n不交押金、不扫陌生码、不点陌生链接。", x: 104, y: 892, w: 880, h: 170, fontSize: 36, color: "#7c4a32", bold: false, align: "left" },
        { type: "text", text: "发现可疑兼职，请拨打 96110 或向辅导员反映", x: 70, y: 1170, w: 940, h: 70, fontSize: 32, color: "#a35632", bold: true, align: "left" },
      ],
      sticker: { index: 1, x: 780, y: 1010, w: 230, h: 230 },
    },
    {
      id: "kefu", name: "冒充客服 · 蓝白提醒", preview: "linear-gradient(135deg,#eaf7ff,#bfe6ff 60%,#4b9fe0)", bg: "#eaf7ff",
      previewText: "客服退款\n要验证码？", elements: [
        { type: "shape", shapeKind: "ellipse", x: 700, y: -120, w: 540, h: 540, fill: "#cfeaff" },
        { type: "text", text: "冒充客服退款诈骗", x: 70, y: 110, w: 700, h: 70, fontSize: 40, color: "#2d6fa8", bold: true, align: "left" },
        { type: "text", text: "客服退款\n要验证码？", x: 70, y: 250, w: 940, h: 330, fontSize: 126, color: "#173f66", bold: true, align: "left" },
        { type: "text", text: "正规退款原路返回，不需要下载陌生 APP，\n更不会索要银行卡号和短信验证码。", x: 74, y: 620, w: 900, h: 160, fontSize: 40, color: "#27577f", bold: false, align: "left" },
        { type: "shape", shapeKind: "pill", x: 70, y: 850, w: 640, h: 100, fill: "#4b9fe0" },
        { type: "text", text: "不共享屏幕 · 不给验证码", x: 70, y: 850, w: 640, h: 100, fontSize: 40, color: "#ffffff", bold: true, align: "center" },
        { type: "text", text: "拿不准就挂断，通过官方 APP 或客服电话核实。", x: 70, y: 1000, w: 920, h: 70, fontSize: 34, color: "#3a6a8f", bold: true, align: "left" },
      ],
      sticker: { index: 2, x: 790, y: 1030, w: 230, h: 230 },
    },
    {
      id: "loan", name: "注销校园贷 · 紫色警告", preview: "linear-gradient(135deg,#f4eeff,#d9c8ff 60%,#7a5cc9)", bg: "#f4eeff",
      previewText: "注销校园贷？\n先别转账", elements: [
        { type: "shape", shapeKind: "rect", x: 0, y: 0, w: 1080, h: 24, fill: "#7a5cc9" },
        { type: "text", text: "征信安全提醒", x: 80, y: 110, w: 600, h: 70, fontSize: 42, color: "#6b4aa0", bold: true, align: "left" },
        { type: "text", text: "注销校园贷？\n先别转账", x: 80, y: 230, w: 930, h: 360, fontSize: 134, color: "#3e2c6b", bold: true, align: "left" },
        { type: "text", text: "征信不会因“未注销校园贷”而受影响。\n凡是要求借款转入“清算账户”的都是诈骗。", x: 84, y: 650, w: 900, h: 160, fontSize: 40, color: "#584488", bold: false, align: "left" },
        { type: "shape", shapeKind: "rect", x: 80, y: 870, w: 920, h: 190, fill: "#ffffff", radius: 28 },
        { type: "text", text: "遇到自称银保监会、贷款客服要求转账，\n立刻停止操作并拨打 110 或 96110。", x: 112, y: 902, w: 860, h: 130, fontSize: 36, color: "#594184", bold: true, align: "left" },
      ],
      sticker: { index: 3, x: 820, y: 1080, w: 200, h: 200 },
    },
    {
      id: "pastel", name: "反诈小课堂 · 粉彩校园", preview: "linear-gradient(135deg,#ffeaf3,#ffe7cf 55%,#d9f6ee)", bg: "#fff0f6",
      previewText: "反诈小课堂", elements: [
        { type: "shape", shapeKind: "ellipse", x: 730, y: 760, w: 520, h: 520, fill: "#ffe0ec" },
        { type: "shape", shapeKind: "pill", x: 80, y: 130, w: 360, h: 72, fill: "#ff8fb3" },
        { type: "text", text: "校园反诈训练营", x: 80, y: 130, w: 360, h: 72, fontSize: 32, color: "#ffffff", bold: true, align: "center" },
        { type: "text", text: "反诈小课堂", x: 80, y: 300, w: 900, h: 220, fontSize: 150, color: "#57394f", bold: true, align: "left" },
        { type: "text", text: "先停三秒，再核实一下。", x: 84, y: 560, w: 860, h: 90, fontSize: 54, color: "#b24d76", bold: true, align: "left" },
        { type: "text", text: "凡是自称客服退款、公检法办案、老师收费，\n先挂断、先核实、先告诉身边的人。", x: 84, y: 700, w: 860, h: 160, fontSize: 38, color: "#7b5f70", bold: false, align: "left" },
        { type: "shape", shapeKind: "pill", x: 80, y: 1150, w: 560, h: 94, fill: "#8bd7c3" },
        { type: "text", text: "全民反诈 · 从我做起", x: 80, y: 1150, w: 560, h: 94, fontSize: 40, color: "#1f6b5c", bold: true, align: "center" },
      ],
      sticker: { index: 4, x: 760, y: 880, w: 270, h: 270 },
    },
  ];

  let state = {
    width: 1080,
    height: 1350,
    background: { type: "color", color: "#10243e", src: "" },
    elements: [],
  };

  function snapshot() { return JSON.stringify(state); }
  function pushHistory(before) {
    history.push(before || snapshot());
    if (history.length > 60) history.shift();
    future = [];
    syncButtons();
  }
  function syncButtons() {
    $("undoBtn").disabled = history.length === 0;
    $("redoBtn").disabled = future.length === 0;
  }
  function undo() {
    if (!history.length) return;
    future.push(snapshot());
    const prev = JSON.parse(history.pop());
    state = prev;
    if (!state.elements.some((el) => el.id === selectedId)) selectedId = null;
    fit();
    render();
    renderInspector();
    syncButtons();
    setStatus("已撤销");
  }
  function redo() {
    if (!future.length) return;
    history.push(snapshot());
    state = JSON.parse(future.pop());
    if (!state.elements.some((el) => el.id === selectedId)) selectedId = null;
    fit();
    render();
    renderInspector();
    syncButtons();
    setStatus("已重做");
  }

  function selectedEl() { return state.elements.find((el) => el.id === selectedId) || null; }

  function fit() {
    const availW = Math.max(320, wrap.clientWidth - 32);
    const availH = Math.max(420, window.innerHeight - 255);
    scale = Math.min(availW / state.width, availH / state.height, 1);
    stageCanvas.style.width = state.width + "px";
    stageCanvas.style.height = state.height + "px";
    stageCanvas.style.transform = "scale(" + scale + ")";
    holder.style.width = Math.round(state.width * scale) + "px";
    holder.style.height = Math.round(state.height * scale) + "px";
  }

  function applyBackgroundStyle(node) {
    if (state.background.type === "image" && state.background.src) {
      node.style.backgroundColor = "#ffffff";
      node.style.backgroundImage = 'url("' + state.background.src + '")';
      node.style.backgroundSize = "cover";
      node.style.backgroundPosition = "center";
    } else {
      node.style.backgroundImage = "none";
      node.style.backgroundColor = state.background.color || "#10243e";
    }
  }

  function render() {
    applyBackgroundStyle(stageCanvas);
    stageCanvas.innerHTML = "";
    state.elements.forEach((el) => {
      const dom = document.createElement("div");
      dom.className = "studio-el" + (el.id === selectedId ? " is-selected" : "");
      dom.id = "dom-" + el.id;
      dom.style.left = el.x + "px";
      dom.style.top = el.y + "px";
      dom.style.width = el.w + "px";
      dom.style.height = el.h + "px";
      dom.style.transform = "rotate(" + (el.rotation || 0) + "deg)";
      dom.style.opacity = el.opacity == null ? 1 : el.opacity;
      dom.dataset.id = el.id;

      if (el.type === "text") {
        const inner = document.createElement("div");
        inner.className = "el-text";
        inner.style.fontSize = el.fontSize + "px";
        inner.style.color = el.color || "#ffffff";
        inner.style.fontWeight = el.bold ? "800" : "400";
        inner.style.textAlign = el.align || "left";
        inner.style.lineHeight = "1.25";
        inner.style.fontFamily = '"Microsoft YaHei","PingFang SC","Noto Sans SC",sans-serif';
        inner.textContent = el.text || "";
        dom.appendChild(inner);
        dom.addEventListener("dblclick", function (ev) {
          ev.stopPropagation();
          selectedId = el.id;
          render();
          renderInspector();
          const area = $("inspText");
          if (area) { area.focus(); area.select(); }
        });
      } else if (el.type === "shape") {
        const inner = document.createElement("div");
        inner.className = "el-shape";
        inner.style.background = el.fill || "#ff7aa8";
        if (el.shapeKind === "ellipse") inner.style.borderRadius = "50%";
        else if (el.shapeKind === "pill") inner.style.borderRadius = "999px";
        else if (el.shapeKind === "line") inner.style.borderRadius = "999px";
        else inner.style.borderRadius = (el.radius == null ? 14 : el.radius) + "px";
        dom.appendChild(inner);
      } else if (el.type === "image") {
        const img = document.createElement("img");
        img.className = "el-img";
        img.src = el.src;
        img.alt = "";
        img.draggable = false;
        img.style.objectFit = el.fit || "contain";
        dom.appendChild(img);
      }

      if (el.id === selectedId) {
        const resize = document.createElement("span");
        resize.className = "el-handle resize";
        resize.dataset.handle = "resize";
        dom.appendChild(resize);
        const rotate = document.createElement("span");
        rotate.className = "el-handle rotate";
        rotate.dataset.handle = "rotate";
        dom.appendChild(rotate);
        bindHandle(resize, el, "resize");
        bindHandle(rotate, el, "rotate");
      }
      bindDrag(dom, el);
      stageCanvas.appendChild(dom);
    });
  }

  function bindDrag(dom, el) {
    dom.addEventListener("pointerdown", function (ev) {
      if (ev.target.classList.contains("el-handle")) return;
      ev.preventDefault();
      ev.stopPropagation();
      selectedId = el.id;
      render();
      renderInspector();
      const before = snapshot();
      const startX = ev.clientX;
      const startY = ev.clientY;
      const ox = el.x;
      const oy = el.y;
      const node = $("dom-" + el.id);
      let moved = false;
      function onMove(moveEv) {
        const dx = (moveEv.clientX - startX) / scale;
        const dy = (moveEv.clientY - startY) / scale;
        if (!moved && (Math.abs(dx) > 1 || Math.abs(dy) > 1)) {
          moved = true;
          pushHistory(before);
        }
        el.x = Math.round(ox + dx);
        el.y = Math.round(oy + dy);
        if (node) { node.style.left = el.x + "px"; node.style.top = el.y + "px"; }
      }
      function onUp() {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        if (moved) setStatus("已移动元素");
      }
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    });
  }

  function bindHandle(handle, el, kind) {
    handle.addEventListener("pointerdown", function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      const before = snapshot();
      const startX = ev.clientX;
      const startY = ev.clientY;
      const node = $("dom-" + el.id);
      const rect = node.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const startAngle = Math.atan2(ev.clientY - cy, ev.clientX - cx);
      const orig = { w: el.w, h: el.h, rotation: el.rotation || 0 };
      let moved = false;
      function onMove(moveEv) {
        const dx = (moveEv.clientX - startX) / scale;
        const dy = (moveEv.clientY - startY) / scale;
        if (!moved && (Math.abs(dx) > 1 || Math.abs(dy) > 1 || kind === "rotate")) {
          moved = true;
          pushHistory(before);
        }
        if (kind === "resize") {
          el.w = Math.max(40, Math.round(orig.w + dx));
          el.h = Math.max(30, Math.round(orig.h + dy));
          if (el.type === "image" && !moveEv.shiftKey && orig.w && orig.h) {
            const ratio = orig.w / orig.h;
            if (Math.abs(dx) >= Math.abs(dy)) el.h = Math.max(30, Math.round(el.w / ratio));
            else el.w = Math.max(40, Math.round(el.h * ratio));
          }
          if (node) { node.style.width = el.w + "px"; node.style.height = el.h + "px"; }
        } else {
          const angle = Math.atan2(moveEv.clientY - cy, moveEv.clientX - cx);
          let deg = orig.rotation + ((angle - startAngle) * 180) / Math.PI;
          deg = Math.round(((deg + 540) % 360) - 180);
          el.rotation = deg;
          if (node) node.style.transform = "rotate(" + el.rotation + "deg)";
        }
      }
      function onUp() {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        if (moved) { renderInspector(); setStatus(kind === "resize" ? "已调整大小" : "已旋转"); }
      }
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    });
  }

  function addElement(partial) {
    pushHistory();
    const count = state.elements.length % 6;
    const base = {
      id: uid(), type: "text", x: 180 + count * 26, y: 180 + count * 26, w: 600, h: 120,
      rotation: 0, opacity: 1, fontSize: 56, color: "#ffffff", bold: false, align: "left",
      text: "双击或在这里修改文字", fontFamily: '"Microsoft YaHei","PingFang SC",sans-serif',
    };
    const el = Object.assign(base, partial || {});
    state.elements.push(el);
    selectedId = el.id;
    render();
    renderInspector();
    setStatus("已添加元素，可拖拽调整位置");
  }

  function addTemplateElement(partial, tpl) {
    const base = {
      id: uid(), type: "text", x: 100, y: 100, w: 400, h: 100, rotation: 0, opacity: 1,
      fontSize: 48, color: "#ffffff", bold: false, align: "left", text: "",
      fontFamily: '"Microsoft YaHei","PingFang SC","Noto Sans SC",sans-serif',
    };
    const el = Object.assign(base, partial);
    const sticker = tpl.sticker;
    if (partial.type === "image" && sticker) el.fit = "contain";
    return el;
  }

  function applyTemplate(tpl, keepHistory) {
    if (!keepHistory) pushHistory();
    state.width = 1080;
    state.height = 1350;
    state.background = { type: "color", color: tpl.bg || "#10243e", src: "" };
    state.elements = (tpl.elements || []).map((item) => addTemplateElement(item, tpl));
    if (tpl.sticker) {
      const pool = STICKERS.length ? STICKERS : ALL_ASSETS;
      const asset = pool[tpl.sticker.index % Math.max(1, pool.length)];
      if (asset) {
        state.elements.push({
          id: uid(), type: "image", src: asset.url, x: tpl.sticker.x, y: tpl.sticker.y,
          w: tpl.sticker.w, h: tpl.sticker.h, rotation: 0, opacity: 1, fit: "contain",
        });
      }
    }
    selectedId = null;
    const sizeSel = $("canvasSize");
    if (sizeSel) sizeSel.value = "poster";
    fit();
    render();
    renderInspector();
    setStatus("已套用模板：" + tpl.name + "，可继续拖拽或修改文字");
  }

  function renderTemplates() {
    const box = $("templateList");
    box.innerHTML = "";
    TEMPLATES.forEach((tpl) => {
      const card = document.createElement("div");
      card.className = "template-card";
      const preview = document.createElement("div");
      preview.className = "template-preview";
      preview.style.background = tpl.preview;
      preview.textContent = tpl.previewText || tpl.name;
      const label = document.createElement("span");
      label.textContent = tpl.name;
      card.appendChild(preview);
      card.appendChild(label);
      card.addEventListener("click", () => {
        if (state.elements.length && !window.confirm("应用模板会替换当前画布内容，确定继续吗？")) return;
        applyTemplate(tpl);
      });
      box.appendChild(card);
    });
  }

  function renderAssets() {
    const stickerBox = $("stickerList");
    const pool = STICKERS.length ? STICKERS : ALL_ASSETS;
    stickerBox.innerHTML = "";
    if (!pool.length) {
      stickerBox.innerHTML = '<p class="studio-hint">还没有透明底贴纸素材，可在素材库上传 PNG 透明图并选择「素材」分组。</p>';
    } else {
      pool.forEach((asset) => {
        const item = document.createElement("div");
        item.className = "asset-item";
        const img = document.createElement("img");
        img.src = asset.url;
        img.alt = asset.title;
        img.loading = "lazy";
        const name = document.createElement("b");
        name.textContent = asset.title;
        item.appendChild(img);
        item.appendChild(name);
        item.addEventListener("click", () => {
          const width = asset.has_alpha ? 300 : 360;
          const ratio = asset.width && asset.height ? asset.height / asset.width : 1;
          addElement({
            type: "image", src: asset.url, x: state.width / 2 - width / 2 + (Math.random() * 80 - 40),
            y: state.height / 2 - (width * ratio) / 2 + (Math.random() * 80 - 40),
            w: width, h: Math.round(width * ratio), fit: "contain",
          });
        });
        stickerBox.appendChild(item);
      });
    }

    const posterBox = $("posterList");
    posterBox.innerHTML = "";
    if (!POSTERS.length) {
      posterBox.innerHTML = '<p class="studio-hint">暂无海报素材，上传图片并选择「海报」分组或使用创作工坊保存作品。</p>';
    } else {
      POSTERS.forEach((asset) => {
        const row = document.createElement("div");
        row.className = "poster-item";
        const img = document.createElement("img");
        img.src = asset.url;
        img.alt = asset.title;
        img.loading = "lazy";
        const meta = document.createElement("div");
        meta.className = "meta";
        meta.textContent = asset.title;
        const small = document.createElement("small");
        small.textContent = (asset.width || "?") + "×" + (asset.height || "?") + " · " + (asset.category || "");
        meta.appendChild(small);
        const bgBtn = document.createElement("button");
        bgBtn.type = "button";
        bgBtn.textContent = "设为背景";
        bgBtn.addEventListener("click", () => {
          pushHistory();
          state.background = { type: "image", src: asset.url, color: "#ffffff" };
          render();
          setStatus("已将《" + asset.title + "》设为画布背景");
        });
        const addBtn = document.createElement("button");
        addBtn.type = "button";
        addBtn.textContent = "插入";
        addBtn.addEventListener("click", () => {
          const width = Math.min(520, state.width * 0.5);
          const ratio = asset.width && asset.height ? asset.height / asset.width : 1.414;
          addElement({
            type: "image", src: asset.url, x: 60, y: 60, w: width,
            h: Math.round(width * ratio), fit: "contain",
          });
        });
        row.appendChild(img);
        row.appendChild(meta);
        row.appendChild(bgBtn);
        row.appendChild(addBtn);
        posterBox.appendChild(row);
      });
    }
  }

  let bgColorInput = null;
  function ensureBgControl() {
    const panel = document.querySelector(".studio-panel.inspector");
    const title = $("inspectorTitle");
    const row = document.createElement("div");
    row.className = "insp-row";
    row.innerHTML = '<label for="bgColor">画布背景色</label>';
    bgColorInput = document.createElement("input");
    bgColorInput.type = "color";
    bgColorInput.id = "bgColor";
    bgColorInput.value = "#10243e";
    row.appendChild(bgColorInput);
    panel.insertBefore(row, title.nextSibling);
    bgColorInput.addEventListener("input", function () {
      state.background = { type: "color", color: bgColorInput.value, src: "" };
      applyBackgroundStyle(stageCanvas);
    });
  }

  function renderInspector() {
    const el = selectedEl();
    const empty = $("inspectorEmpty");
    const body = $("inspectorBody");
    const title = $("inspectorTitle");
    if (!el) {
      empty.style.display = "block";
      body.style.display = "none";
      title.textContent = "属性面板";
      return;
    }
    empty.style.display = "none";
    body.style.display = "block";
    const isText = el.type === "text";
    const isShape = el.type === "shape";
    $("inspTextWrap").style.display = isText ? "block" : "none";
    $("inspFontSizeWrap").style.display = isText ? "block" : "none";
    $("inspBoldWrap").style.display = isText ? "block" : "none";
    title.textContent = isText ? "文字属性" : (isShape ? "形状属性" : "图片属性");
    if (isText) {
      $("inspText").value = el.text || "";
      $("inspFontSize").value = el.fontSize || 48;
      $("inspFontSizeVal").textContent = el.fontSize || 48;
      $("inspBold").checked = !!el.bold;
      $("inspAlign").value = el.align || "left";
      $("inspColor").value = normalizeColor(el.color || "#ffffff");
    } else {
      $("inspColor").value = normalizeColor(el.fill || "#ff7aa8");
    }
    const colorWrap = $("inspColor").parentElement;
    colorWrap.style.display = (isText || isShape) ? "block" : "none";
    $("inspOpacity").value = Math.round((el.opacity == null ? 1 : el.opacity) * 100);
    $("inspOpacityVal").textContent = Math.round((el.opacity == null ? 1 : el.opacity) * 100) + "%";
    $("inspRotate").value = el.rotation || 0;
    $("inspRotateVal").textContent = (el.rotation || 0) + "°";
    if (bgColorInput && state.background.type === "color") bgColorInput.value = normalizeColor(state.background.color);
  }

  function normalizeColor(value) {
    if (/^#[0-9a-fA-F]{6}$/.test(value || "")) return value;
    if (/^#[0-9a-fA-F]{3}$/.test(value || "")) {
      return "#" + value[1] + value[1] + value[2] + value[2] + value[3] + value[3];
    }
    return "#ffffff";
  }

  function mutateSelected(mutator) {
    const el = selectedEl();
    if (!el) return;
    const before = snapshot();
    mutator(el);
    pushHistory(before);
    render();
    renderInspector();
  }

  function bindInspector() {
    $("inspText").addEventListener("input", function (e) {
      const el = selectedEl();
      if (!el || el.type !== "text") return;
      const before = snapshot();
      el.text = e.target.value;
      pushHistory(before);
      render();
    });
    $("inspFontSize").addEventListener("input", function (e) {
      mutateSelected((el) => { if (el.type === "text") el.fontSize = Number(e.target.value); });
    });
    $("inspBold").addEventListener("change", function (e) {
      mutateSelected((el) => { if (el.type === "text") el.bold = e.target.checked; });
    });
    $("inspAlign").addEventListener("change", function (e) {
      mutateSelected((el) => { if (el.type === "text") el.align = e.target.value; });
    });
    $("inspColor").addEventListener("input", function (e) {
      mutateSelected((el) => {
        if (el.type === "text") el.color = e.target.value;
        else if (el.type === "shape") el.fill = e.target.value;
      });
    });
    $("inspOpacity").addEventListener("input", function (e) {
      mutateSelected((el) => { el.opacity = Number(e.target.value) / 100; });
    });
    $("inspRotate").addEventListener("input", function (e) {
      mutateSelected((el) => { el.rotation = Number(e.target.value); });
    });
    $("layerUpBtn").addEventListener("click", function () {
      const el = selectedEl();
      if (!el) return;
      const idx = state.elements.indexOf(el);
      if (idx < state.elements.length - 1) {
        pushHistory();
        state.elements.splice(idx, 1);
        state.elements.splice(idx + 1, 0, el);
        render();
        setStatus("已上移一层");
      }
    });
    $("layerDownBtn").addEventListener("click", function () {
      const el = selectedEl();
      if (!el) return;
      const idx = state.elements.indexOf(el);
      if (idx > 0) {
        pushHistory();
        state.elements.splice(idx, 1);
        state.elements.splice(idx - 1, 0, el);
        render();
        setStatus("已下移一层");
      }
    });
    $("duplicateBtn").addEventListener("click", function () {
      const el = selectedEl();
      if (!el) return;
      pushHistory();
      const copy = clone(el);
      copy.id = uid();
      copy.x += 36;
      copy.y += 36;
      state.elements.push(copy);
      selectedId = copy.id;
      render();
      renderInspector();
      setStatus("已复制元素");
    });
    $("deleteBtn").addEventListener("click", function () {
      const el = selectedEl();
      if (!el) return;
      pushHistory();
      state.elements = state.elements.filter((item) => item.id !== el.id);
      selectedId = null;
      render();
      renderInspector();
      setStatus("已删除元素");
    });
  }

  function loadImage(src) {
    return new Promise((resolve) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = src;
    });
  }

  function roundRectPath(ctx, x, y, w, h, r) {
    const radius = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.arcTo(x + w, y, x + w, y + h, radius);
    ctx.arcTo(x + w, y + h, x, y + h, radius);
    ctx.arcTo(x, y + h, x, y, radius);
    ctx.arcTo(x, y, x + w, y, radius);
    ctx.closePath();
  }

  function wrapText(ctx, text, maxWidth) {
    const lines = [];
    (text || "").split("\n").forEach((para) => {
      if (!para) { lines.push(""); return; }
      let current = "";
      for (const ch of para) {
        const test = current + ch;
        if (current && ctx.measureText(test).width > maxWidth) {
          lines.push(current);
          current = ch;
        } else {
          current = test;
        }
      }
      lines.push(current);
    });
    return lines;
  }

  async function buildExportCanvas() {
    const canvas = document.createElement("canvas");
    canvas.width = state.width;
    canvas.height = state.height;
    const ctx = canvas.getContext("2d");
    if (state.background.type === "image" && state.background.src) {
      const bg = await loadImage(state.background.src);
      if (bg) {
        const s = Math.max(state.width / bg.width, state.height / bg.height);
        const dw = bg.width * s;
        const dh = bg.height * s;
        ctx.drawImage(bg, (state.width - dw) / 2, (state.height - dh) / 2, dw, dh);
      }
    } else {
      ctx.fillStyle = state.background.color || "#10243e";
      ctx.fillRect(0, 0, state.width, state.height);
    }
    for (const el of state.elements) {
      ctx.save();
      ctx.globalAlpha = el.opacity == null ? 1 : el.opacity;
      ctx.translate(el.x + el.w / 2, el.y + el.h / 2);
      ctx.rotate(((el.rotation || 0) * Math.PI) / 180);
      ctx.translate(-el.w / 2, -el.h / 2);
      if (el.type === "shape") {
        ctx.fillStyle = el.fill || "#ff7aa8";
        if (el.shapeKind === "ellipse") {
          ctx.beginPath();
          ctx.ellipse(el.w / 2, el.h / 2, el.w / 2, el.h / 2, 0, 0, Math.PI * 2);
          ctx.fill();
        } else if (el.shapeKind === "pill") {
          roundRectPath(ctx, 0, 0, el.w, el.h, Math.min(el.w, el.h) / 2);
          ctx.fill();
        } else if (el.shapeKind === "line") {
          roundRectPath(ctx, 0, 0, el.w, el.h, el.h / 2);
          ctx.fill();
        } else {
          roundRectPath(ctx, 0, 0, el.w, el.h, el.radius == null ? 14 : el.radius);
          ctx.fill();
        }
      } else if (el.type === "image") {
        const img = await loadImage(el.src);
        if (img) {
          const fit = el.fit || "contain";
          const scaleImg = fit === "cover"
            ? Math.max(el.w / img.width, el.h / img.height)
            : Math.min(el.w / img.width, el.h / img.height);
          const dw = img.width * scaleImg;
          const dh = img.height * scaleImg;
          ctx.save();
          ctx.beginPath();
          ctx.rect(0, 0, el.w, el.h);
          ctx.clip();
          ctx.drawImage(img, (el.w - dw) / 2, (el.h - dh) / 2, dw, dh);
          ctx.restore();
        }
      } else if (el.type === "text") {
        const size = el.fontSize || 48;
        ctx.font = (el.bold ? "800 " : "400 ") + size + 'px "Microsoft YaHei","PingFang SC","Noto Sans SC",sans-serif';
        ctx.fillStyle = el.color || "#ffffff";
        ctx.textBaseline = "middle";
        ctx.textAlign = el.align === "center" ? "center" : (el.align === "right" ? "right" : "left");
        const padX = 12;
        const lines = wrapText(ctx, el.text || "", Math.max(20, el.w - padX * 2));
        const lineH = size * 1.28;
        const totalH = lines.length * lineH;
        let y = (el.h - totalH) / 2 + lineH / 2;
        const x = el.align === "center" ? el.w / 2 : (el.align === "right" ? el.w - padX : padX);
        lines.forEach((line) => {
          ctx.fillText(line, x, y);
          y += lineH;
        });
      }
      ctx.restore();
    }
    return canvas;
  }

  async function downloadPng() {
    setStatus("正在导出 PNG…");
    const canvas = await buildExportCanvas();
    const title = ($("studioTitle").value || "antifraud-design").trim();
    canvas.toBlob(function (blob) {
      if (!blob) { setStatus("导出失败，请重试"); return; }
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = title + ".png";
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 4000);
      setStatus("PNG 已导出：" + title + ".png");
    }, "image/png");
  }

  async function saveWork() {
    const title = ($("studioTitle").value || "").trim() || "我的反诈设计作品";
    setStatus("正在保存到素材库…");
    const canvas = await buildExportCanvas();
    const dataUrl = canvas.toDataURL("image/png");
    try {
      const resp = await fetch("/materials/studio/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: title, data_url: dataUrl }),
      });
      const body = await resp.json();
      if (!resp.ok) {
        setStatus(body.error || "保存失败，请稍后重试");
        return;
      }
      setStatus(body.message || "作品已保存，等待审核");
    } catch (err) {
      setStatus("网络异常，保存失败");
    }
  }

  function clearCanvas() {
    if (state.elements.length && !window.confirm("确定清空当前画布吗？")) return;
    pushHistory();
    state.elements = [];
    selectedId = null;
    render();
    renderInspector();
    setStatus("画布已清空，可从左侧添加模板或元素");
  }

  function bindControls() {
    $("undoBtn").addEventListener("click", undo);
    $("redoBtn").addEventListener("click", redo);
    $("clearBtn").addEventListener("click", clearCanvas);
    $("downloadBtn").addEventListener("click", downloadPng);
    $("saveBtn").addEventListener("click", saveWork);
    $("canvasSize").addEventListener("change", function (e) {
      const size = SIZES[e.target.value];
      if (!size) return;
      pushHistory();
      state.width = size.w;
      state.height = size.h;
      fit();
      render();
      setStatus("画布尺寸已切换为 " + size.w + "×" + size.h);
    });

    document.querySelectorAll("#studioTabs button").forEach((btn) => {
      btn.addEventListener("click", function () {
        document.querySelectorAll("#studioTabs button").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        document.querySelectorAll(".studio-pane").forEach((pane) => {
          pane.classList.toggle("active", pane.dataset.pane === btn.dataset.tab);
        });
      });
    });

    document.querySelectorAll("[data-add]").forEach((btn) => {
      btn.addEventListener("click", function () {
        const kind = btn.dataset.add;
        const cx = state.width / 2;
        const cy = state.height / 2;
        if (kind === "title") {
          addElement({ type: "text", text: "在这里输入大标题", x: cx - 420, y: cy - 150, w: 840, h: 180, fontSize: 108, bold: true, align: "center", color: "#ffffff" });
        } else if (kind === "subtitle") {
          addElement({ type: "text", text: "副标题 / 宣传语", x: cx - 350, y: cy - 40, w: 700, h: 96, fontSize: 52, bold: true, align: "center", color: "#ffd166" });
        } else if (kind === "body") {
          addElement({ type: "text", text: "在这里输入正文内容：\n不轻信、不透露、不转账。", x: cx - 380, y: cy + 60, w: 760, h: 170, fontSize: 34, bold: false, align: "left", color: "#ffffff" });
        } else if (kind === "rect") {
          addElement({ type: "shape", shapeKind: "rect", x: cx - 170, y: cy - 110, w: 340, h: 220, fill: "#ff7aa8" });
        } else if (kind === "ellipse") {
          addElement({ type: "shape", shapeKind: "ellipse", x: cx - 130, y: cy - 130, w: 260, h: 260, fill: "#ffd166" });
        } else if (kind === "pill") {
          addElement({ type: "shape", shapeKind: "pill", x: cx - 260, y: cy - 45, w: 520, h: 90, fill: "#8bd7c3" });
        } else if (kind === "line") {
          addElement({ type: "shape", shapeKind: "line", x: cx - 300, y: cy, w: 600, h: 8, fill: "#ffffff" });
        } else if (kind === "badge") {
          addElement({ type: "shape", shapeKind: "rect", x: cx - 190, y: cy + 230, w: 380, h: 76, fill: "#e8485f", radius: 38 });
          addElement({ type: "text", text: "反诈专线 96110", x: cx - 190, y: cy + 230, w: 380, h: 76, fontSize: 34, bold: true, align: "center", color: "#ffffff" });
        }
      });
    });

    $("uploadImage").addEventListener("change", function (e) {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = function () {
        const src = reader.result;
        const img = new Image();
        img.onload = function () {
          const maxW = Math.min(700, state.width * 0.7);
          const width = Math.min(maxW, img.width);
          const height = Math.round((img.height / img.width) * width);
          addElement({
            type: "image", src: src, x: (state.width - width) / 2, y: (state.height - height) / 2,
            w: width, h: height, fit: "contain",
          });
        };
        img.src = src;
      };
      reader.readAsDataURL(file);
      e.target.value = "";
    });

    stageCanvas.addEventListener("pointerdown", function (ev) {
      if (!ev.target.closest(".studio-el")) {
        selectedId = null;
        render();
        renderInspector();
      }
    });

    document.addEventListener("keydown", function (ev) {
      const tag = (ev.target.tagName || "").toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select") return;
      const el = selectedEl();
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "z") {
        ev.preventDefault();
        if (ev.shiftKey) redo(); else undo();
        return;
      }
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "y") {
        ev.preventDefault();
        redo();
        return;
      }
      if (!el) return;
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "d") {
        ev.preventDefault();
        $("duplicateBtn").click();
        return;
      }
      if (ev.key === "Delete" || ev.key === "Backspace") {
        ev.preventDefault();
        $("deleteBtn").click();
        return;
      }
      const step = ev.shiftKey ? 10 : 2;
      if (ev.key === "ArrowLeft") { ev.preventDefault(); el.x -= step; }
      else if (ev.key === "ArrowRight") { ev.preventDefault(); el.x += step; }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); el.y -= step; }
      else if (ev.key === "ArrowDown") { ev.preventDefault(); el.y += step; }
      else return;
      render();
    });

    window.addEventListener("resize", function () {
      fit();
    });
  }

  function init() {
    ensureBgControl();
    renderTemplates();
    renderAssets();
    bindInspector();
    bindControls();
    render();
    renderInspector();
    syncButtons();
    if (TEMPLATES.length) {
      applyTemplate(TEMPLATES[0], true);
      history = [];
      future = [];
      syncButtons();
      setStatus("已加载示例模板，可拖拽文字/贴纸或点击「保存到素材库」");
    }
    window.setTimeout(fit, 60);
  }

  init();
})();
