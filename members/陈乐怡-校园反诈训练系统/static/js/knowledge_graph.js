(function () {
  const dataEl = document.getElementById("graphData");
  const svg = document.getElementById("graphSvg");
  const panel = document.getElementById("graphPanel");
  if (!dataEl || !svg || !panel) return;
  const data = JSON.parse(dataEl.textContent);
  const W = 900, H = 640;
  svg.setAttribute("viewBox", "0 0 " + W + " " + H);
  svg.setAttribute("preserveAspectRatio", "xMidYMid meet");

  const GROUPS = {
    type: { color: "#ff7aa8", name: "诈骗类型" },
    scenario: { color: "#ffb347", name: "训练情景" },
    challenge: { color: "#7c6cf0", name: "情景挑战" },
    tactic: { color: "#2fbfa0", name: "话术特征" },
    knowledge: { color: "#5b9cf0", name: "知识条目" },
  };
  const ns = "http://www.w3.org/2000/svg";
  const make = (tag, attrs) => {
    const el = document.createElementNS(ns, tag);
    Object.keys(attrs || {}).forEach((k) => el.setAttribute(k, attrs[k]));
    return el;
  };

  const nodes = data.nodes.map((n, i) => {
    const angle = (i / data.nodes.length) * Math.PI * 2;
    const radius = 90 + ((i * 37) % 190);
    return Object.assign({}, n, {
      x: W / 2 + Math.cos(angle) * radius,
      y: H / 2 + Math.sin(angle) * radius * 0.82,
      vx: 0,
      vy: 0,
      r: 6 + Math.min(11, (n.rank || 0) * 155),
    });
  });
  const byId = {};
  nodes.forEach((n) => { byId[n.id] = n; });
  const links = data.links
    .filter((l) => byId[l.source] && byId[l.target])
    .map((l) => Object.assign({}, l, { s: byId[l.source], t: byId[l.target] }));

  const viewport = make("g", {});
  const edgeLayer = make("g", {});
  const nodeLayer = make("g", {});
  viewport.appendChild(edgeLayer);
  viewport.appendChild(nodeLayer);
  svg.appendChild(viewport);

  links.forEach((link) => {
    link.el = make("line", { stroke: "#d7cbe8", "stroke-width": 1.2, "stroke-opacity": 0.65 });
    edgeLayer.appendChild(link.el);
  });
  nodes.forEach((node) => {
    const color = (GROUPS[node.group] || {}).color || "#999";
    node.g = make("g", { style: "cursor:pointer" });
    node.circle = make("circle", {
      r: node.r, fill: color, stroke: "#ffffff", "stroke-width": 2.2,
      style: "filter: drop-shadow(0 3px 5px rgba(90,70,130,.18))",
    });
    node.labelEl = make("text", {
      "text-anchor": "middle", "font-size": 11, "font-weight": 700,
      fill: "#4b3a44", y: node.r + 13, style: "pointer-events:none;paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round",
    });
    node.labelEl.textContent = node.label.length > 12 ? node.label.slice(0, 11) + "…" : node.label;
    node.g.appendChild(node.circle);
    node.g.appendChild(node.labelEl);
    nodeLayer.appendChild(node.g);
    node.g.addEventListener("pointerdown", (event) => startDrag(event, node));
    node.g.addEventListener("click", (event) => { event.stopPropagation(); selectNode(node); });
  });

  let selected = null;
  let query = "";
  const activeGroups = { type: true, scenario: true, challenge: true, tactic: true, knowledge: true };
  const visible = (node) => activeGroups[node.group] !== false;

  function selectNode(node) {
    selected = node;
    const neighbors = new Set();
    links.forEach((link) => {
      if (link.s === node || link.t === node) {
        neighbors.add(link.s === node ? link.t : link.s);
      }
    });
    nodes.forEach((n) => {
      const on = !selected || n === selected || neighbors.has(n);
      n.g.style.opacity = on ? "1" : "0.16";
      n.circle.setAttribute("stroke-width", n === selected ? "3.5" : "2.2");
    });
    links.forEach((link) => {
      const related = !selected || link.s === selected || link.t === selected;
      link.el.style.opacity = related ? "1" : "0.07";
      link.el.setAttribute("stroke", related && selected ? (GROUPS[node.group] || {}).color || "#a78bfa" : "#d7cbe8");
      link.el.setAttribute("stroke-width", related && selected ? 2 : 1.2);
    });
    renderPanel(node, neighbors);
  }

  function renderPanel(node, neighbors) {
    const group = GROUPS[node.group] || { name: node.group };
    const meta = node.meta || {};
    panel.innerHTML = "";
    const title = document.createElement("h3");
    title.textContent = node.label;
    panel.appendChild(title);
    const tag = document.createElement("span");
    tag.className = "badge";
    tag.textContent = group.name;
    panel.appendChild(tag);
    const rank = document.createElement("span");
    rank.className = "badge badge-gray";
    rank.style.marginLeft = "6px";
    rank.textContent = "PageRank " + (node.rank || 0).toFixed(4);
    panel.appendChild(rank);

    const desc = document.createElement("p");
    desc.className = "meta-line";
    desc.style.marginTop = "10px";
    desc.textContent = meta.desc || "该实体关联反诈训练中的多种情景与知识。";
    panel.appendChild(desc);

    if (meta.fraud_type) appendMeta("所属类型", meta.fraud_type);
    if (meta.difficulty) appendMeta("难度", meta.difficulty);
    if (meta.keywords && meta.keywords.length) appendMeta("关键词", meta.keywords.join("、"));
    if (meta.tactics && meta.tactics.length) appendMeta("战术标签", meta.tactics.join("、"));
    if (node.group === "type" && meta.quiz_count !== undefined) appendMeta("相关测验题", meta.quiz_count + " 道");

    if (meta.url) {
      const link = document.createElement("a");
      link.className = "btn btn-solid btn-sm";
      link.href = meta.url;
      link.textContent = node.group === "scenario" ? "进入该情景" : "查看知识库";
      link.style.marginTop = "8px";
      panel.appendChild(link);
    }

    const relatedTitle = document.createElement("p");
    relatedTitle.className = "meta-line";
    relatedTitle.style.marginTop = "14px";
    relatedTitle.innerHTML = "<strong>关联节点（" + neighbors.size + "）</strong>";
    panel.appendChild(relatedTitle);
    const list = document.createElement("ul");
    list.className = "graph-related";
    Array.from(neighbors).slice(0, 14).forEach((n) => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      const dot = document.createElement("span");
      dot.className = "graph-dot";
      dot.style.background = (GROUPS[n.group] || {}).color || "#999";
      const text = document.createElement("span");
      text.textContent = n.label;
      btn.appendChild(dot);
      btn.appendChild(text);
      btn.addEventListener("click", () => selectNode(n));
      li.appendChild(btn);
      list.appendChild(li);
    });
    if (!neighbors.size) {
      const empty = document.createElement("li");
      empty.className = "graph-empty";
      empty.textContent = "暂无关联节点";
      list.appendChild(empty);
    }
    panel.appendChild(list);
  }

  function appendMeta(label, value) {
    const p = document.createElement("p");
    p.className = "meta-line";
    p.style.margin = "4px 0 0";
    const strong = document.createElement("strong");
    strong.textContent = label + "：";
    p.appendChild(strong);
    p.appendChild(document.createTextNode(value));
    panel.appendChild(p);
  }

  // --- 拖拽 / 缩放 / 平移 ---
  let dragNode = null, dragOffset = { x: 0, y: 0 };
  let panning = false, panStart = { x: 0, y: 0, tx: 0, ty: 0 };
  let scale = 1, tx = 0, ty = 0;
  const screenToWorld = (event) => {
    const rect = svg.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / rect.width) * W;
    const y = ((event.clientY - rect.top) / rect.height) * H;
    return { x: (x - tx) / scale, y: (y - ty) / scale };
  };
  function startDrag(event, node) {
    event.stopPropagation();
    const p = screenToWorld(event);
    dragNode = node;
    dragOffset = { x: p.x - node.x, y: p.y - node.y };
    svg.setPointerCapture && svg.setPointerCapture(event.pointerId);
  }
  svg.addEventListener("pointermove", (event) => {
    if (dragNode) {
      const p = screenToWorld(event);
      dragNode.x = Math.max(20, Math.min(W - 20, p.x - dragOffset.x));
      dragNode.y = Math.max(20, Math.min(H - 20, p.y - dragOffset.y));
      dragNode.vx = 0; dragNode.vy = 0;
    } else if (panning) {
      const rect = svg.getBoundingClientRect();
      tx = panStart.tx + ((event.clientX - panStart.x) / rect.width) * W;
      ty = panStart.ty + ((event.clientY - panStart.y) / rect.height) * H;
    }
  });
  svg.addEventListener("pointerup", () => { dragNode = null; panning = false; });
  svg.addEventListener("pointerdown", (event) => {
    if (event.target === svg || event.target.closest("svg") === svg) {
      panning = true;
      panStart = { x: event.clientX, y: event.clientY, tx: tx, ty: ty };
    }
  });
  svg.addEventListener("wheel", (event) => {
    event.preventDefault();
    const factor = event.deltaY < 0 ? 1.1 : 0.9;
    scale = Math.max(0.55, Math.min(2.4, scale * factor));
  }, { passive: false });
  svg.addEventListener("dblclick", () => {
    scale = 1; tx = 0; ty = 0;
    nodes.forEach((n, i) => {
      const angle = (i / nodes.length) * Math.PI * 2;
      n.x = W / 2 + Math.cos(angle) * 190;
      n.y = H / 2 + Math.sin(angle) * 160;
    });
  });

  // --- 搜索与分组过滤 ---
  const search = document.getElementById("graphSearch");
  if (search) {
    search.addEventListener("input", () => {
      query = search.value.trim().toLowerCase();
      nodes.forEach((n) => {
        const match = !query || n.label.toLowerCase().indexOf(query) >= 0 || (n.group || "").indexOf(query) >= 0;
        if (query && match) {
          n.g.style.opacity = "1";
          n.circle.setAttribute("stroke", "#ff7aa8");
          n.circle.setAttribute("stroke-width", "3");
        } else if (!query) {
          n.circle.setAttribute("stroke", "#ffffff");
          n.circle.setAttribute("stroke-width", "2.2");
          if (!selected) n.g.style.opacity = "1";
        } else {
          n.g.style.opacity = "0.12";
        }
      });
      if (query && !selected) links.forEach((l) => { l.el.style.opacity = "0.35"; });
    });
  }
  document.querySelectorAll(".graph-filter").forEach((el) => {
    el.addEventListener("change", () => {
      activeGroups[el.value] = el.checked;
      nodes.forEach((n) => {
        const show = visible(n);
        n.g.style.display = show ? "" : "none";
        n.visible = show;
      });
      links.forEach((l) => {
        l.el.style.display = (l.s.visible !== false && l.t.visible !== false) ? "" : "none";
      });
      if (!selected) {
        nodes.forEach((n) => { n.g.style.opacity = "1"; });
      }
    });
  });

  // --- 力导向布局 ---
  function step() {
    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j];
        let dx = a.x - b.x, dy = a.y - b.y;
        let dist = Math.sqrt(dx * dx + dy * dy) || 0.1;
        const rep = 1500 / (dist * dist);
        dx /= dist; dy /= dist;
        a.vx += dx * rep; a.vy += dy * rep;
        b.vx -= dx * rep; b.vy -= dy * rep;
      }
    }
    links.forEach((link) => {
      const dx = link.t.x - link.s.x, dy = link.t.y - link.s.y;
      const dist = Math.sqrt(dx * dx + dy * dy) || 0.1;
      const target = link.relation === "包含情景" || link.relation === "包含挑战" ? 110 : 86;
      const force = (dist - target) * 0.008;
      const fx = (dx / dist) * force, fy = (dy / dist) * force;
      link.s.vx += fx; link.s.vy += fy;
      link.t.vx -= fx; link.t.vy -= fy;
    });
    nodes.forEach((n) => {
      n.vx += (W / 2 - n.x) * 0.004;
      n.vy += (H / 2 - n.y) * 0.004;
      if (n === dragNode) { n.vx = 0; n.vy = 0; } else {
        n.vx *= 0.86; n.vy *= 0.86;
        n.x += Math.max(-4, Math.min(4, n.vx));
        n.y += Math.max(-4, Math.min(4, n.vy));
        n.x = Math.max(24, Math.min(W - 24, n.x));
        n.y = Math.max(24, Math.min(H - 28, n.y));
      }
      n.g.setAttribute("transform", "translate(" + n.x.toFixed(1) + "," + n.y.toFixed(1) + ")");
      n.circle.setAttribute("r", n.r.toFixed(1));
      n.labelEl.setAttribute("y", (n.r + 13).toFixed(1));
    });
    links.forEach((link) => {
      link.el.setAttribute("x1", link.s.x.toFixed(1));
      link.el.setAttribute("y1", link.s.y.toFixed(1));
      link.el.setAttribute("x2", link.t.x.toFixed(1));
      link.el.setAttribute("y2", link.t.y.toFixed(1));
    });
    viewport.setAttribute("transform", "translate(" + tx.toFixed(1) + "," + ty.toFixed(1) + ") scale(" + scale.toFixed(3) + ")");
    requestAnimationFrame(step);
  }
  selectNode(nodes.find((n) => n.group === "tactic") || nodes[0]);
  step();
})();
