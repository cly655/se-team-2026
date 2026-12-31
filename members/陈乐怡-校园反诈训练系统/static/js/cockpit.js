(function () {
  const dataEl = document.getElementById("cockpitData");
  if (!dataEl) return;
  const data = JSON.parse(dataEl.textContent);

  function setupCanvas(canvas, cssHeight) {
    const dpr = window.devicePixelRatio || 1;
    const width = canvas.parentElement.clientWidth - 36;
    canvas.width = width * dpr;
    canvas.height = cssHeight * dpr;
    canvas.style.height = cssHeight + "px";
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    return { ctx, width, height: cssHeight };
  }

  function drawBar() {
    const canvas = document.getElementById("ckBar");
    if (!canvas) return;
    const items = (data.type_stats || []).slice(0, 8);
    const cssHeight = Math.max(220, items.length * 27 + 24);
    const { ctx, width, height } = setupCanvas(canvas, cssHeight);
    ctx.clearRect(0, 0, width, height);
    if (!items.length) {
      ctx.fillStyle = "#8c82ad";
      ctx.font = "13px 'Microsoft YaHei'";
      ctx.fillText("暂无训练数据", 12, 40);
      return;
    }
    const left = 106, right = 44, maxValue = 100;
    const rowH = (height - 20) / items.length;
    items.forEach((item, i) => {
      const y = 12 + i * rowH;
      ctx.fillStyle = "#d8d0f0";
      ctx.font = "12px 'Microsoft YaHei'";
      ctx.textAlign = "right";
      ctx.textBaseline = "middle";
      const label = item.fraud_type.length > 7 ? item.fraud_type.slice(0, 7) + "…" : item.fraud_type;
      ctx.fillText(label, left - 10, y + rowH / 2);
      const barW = width - left - right;
      ctx.fillStyle = "rgba(255,255,255,.08)";
      ctx.beginPath();
      ctx.roundRect(left, y + rowH / 2 - 7, barW, 14, 7);
      ctx.fill();
      const value = Math.max(2, Math.min(maxValue, item.avg_score));
      const fillW = (barW * value) / maxValue;
      const grad = ctx.createLinearGradient(left, 0, left + barW, 0);
      grad.addColorStop(0, "#ff7aa8");
      grad.addColorStop(1, "#ffbe6b");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.roundRect(left, y + rowH / 2 - 7, fillW, 14, 7);
      ctx.fill();
      ctx.fillStyle = "#ffd38a";
      ctx.textAlign = "left";
      ctx.font = "700 12px 'Microsoft YaHei'";
      ctx.fillText(item.avg_score + "分", left + barW + 8, y + rowH / 2);
    });
  }

  function drawTrend() {
    const canvas = document.getElementById("ckTrend");
    if (!canvas) return;
    const { ctx, width, height } = setupCanvas(canvas, 240);
    const items = data.trend || [];
    ctx.clearRect(0, 0, width, height);
    const padL = 34, padR = 18, padT = 18, padB = 30;
    const chartW = width - padL - padR;
    const chartH = height - padT - padB;
    const maxCount = Math.max(1, ...items.map((it) => it.count));
    // 网格与 Y 轴
    ctx.strokeStyle = "rgba(255,255,255,.08)";
    ctx.fillStyle = "#8c82ad";
    ctx.font = "11px 'Microsoft YaHei'";
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (let i = 0; i <= 3; i++) {
      const y = padT + (chartH * i) / 3;
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(width - padR, y); ctx.stroke();
      ctx.fillText(String(Math.round(maxCount * (1 - i / 3))), padL - 6, y);
    }
    const stepX = items.length > 1 ? chartW / (items.length - 1) : chartW;
    // 训练次数柱
    items.forEach((it, i) => {
      const x = padL + i * stepX;
      const bh = (it.count / maxCount) * chartH;
      const grad = ctx.createLinearGradient(0, padT + chartH - bh, 0, padT + chartH);
      grad.addColorStop(0, "rgba(124,108,240,.9)");
      grad.addColorStop(1, "rgba(124,108,240,.25)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.roundRect(x - 12, padT + chartH - bh, 24, bh, 6);
      ctx.fill();
      ctx.fillStyle = "#8c82ad";
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      ctx.fillText(it.date, x, padT + chartH + 8);
    });
    // 平均分折线
    ctx.beginPath();
    items.forEach((it, i) => {
      const x = padL + i * stepX;
      const y = padT + chartH - (Math.min(100, it.avg_score) / 100) * chartH;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = "#4dc9b0";
    ctx.lineWidth = 2.4;
    ctx.stroke();
    items.forEach((it, i) => {
      const x = padL + i * stepX;
      const y = padT + chartH - (Math.min(100, it.avg_score) / 100) * chartH;
      ctx.beginPath();
      ctx.arc(x, y, 3.6, 0, Math.PI * 2);
      ctx.fillStyle = it.count ? "#4dc9b0" : "rgba(77,201,176,.3)";
      ctx.fill();
    });
    ctx.fillStyle = "#8c82ad";
    ctx.textAlign = "left";
    ctx.textBaseline = "top";
    ctx.fillText("柱：训练次数    线：平均分", padL, 2);
  }

  function heatColor(avg) {
    if (avg === null || avg === undefined) return "rgba(255,255,255,.05)";
    if (avg >= 85) return "rgba(57, 181, 148, .82)";
    if (avg >= 70) return "rgba(77, 180, 201, .78)";
    if (avg >= 60) return "rgba(240, 162, 58, .82)";
    return "rgba(232, 72, 95, .85)";
  }

  function drawHeatmap() {
    const box = document.getElementById("ckHeatmap");
    if (!box) return;
    const heat = data.heatmap || { classes: [], types: [], cells: [] };
    if (!heat.classes.length || !heat.types.length) {
      box.innerHTML = '<div class="ck-empty">暂无热力图数据</div>';
      return;
    }
    const table = document.createElement("table");
    table.className = "ck-heat";
    const thead = document.createElement("thead");
    const trHead = document.createElement("tr");
    const corner = document.createElement("th");
    corner.textContent = "班级 / 类型";
    corner.className = "row-head";
    trHead.appendChild(corner);
    heat.types.forEach((type) => {
      const th = document.createElement("th");
      th.textContent = type;
      trHead.appendChild(th);
    });
    thead.appendChild(trHead);
    table.appendChild(thead);
    const tbody = document.createElement("tbody");
    heat.classes.forEach((cls) => {
      const tr = document.createElement("tr");
      const th = document.createElement("th");
      th.className = "row-head";
      th.textContent = cls;
      tr.appendChild(th);
      heat.types.forEach((type) => {
        const cell = heat.cells.find((c) => c.class_name === cls && c.fraud_type === type) || {};
        const td = document.createElement("td");
        td.textContent = cell.avg === null || cell.avg === undefined ? "—" : cell.avg;
        td.style.background = heatColor(cell.avg);
        td.style.color = cell.avg === null || cell.avg === undefined ? "#8c82ad" : "#101322";
        if (cell.count) td.title = cls + " · " + type + "：平均 " + cell.avg + " 分，" + cell.count + " 次训练";
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    box.innerHTML = "";
    box.appendChild(table);
  }

  function drawRisky() {
    const box = document.getElementById("ckRisky");
    if (!box) return;
    const items = data.top_risky || [];
    if (!items.length) {
      box.innerHTML = '<div class="ck-empty">暂无高风险选择记录</div>';
      return;
    }
    const maxTimes = Math.max(...items.map((it) => it.times));
    box.innerHTML = "";
    items.forEach((item) => {
      const wrap = document.createElement("div");
      wrap.className = "ck-risky-item";
      const title = document.createElement("div");
      title.className = "t";
      title.textContent = "《" + item.scenario_title + "》 " + item.option_text;
      const barRow = document.createElement("div");
      barRow.className = "ck-risky-bar";
      const bar = document.createElement("i");
      bar.style.width = Math.max(8, (item.times / maxTimes) * 78) + "%";
      const num = document.createElement("span");
      num.textContent = item.times + " 次";
      barRow.appendChild(bar);
      barRow.appendChild(num);
      wrap.appendChild(title);
      wrap.appendChild(barRow);
      box.appendChild(wrap);
    });
  }

  function drawWeak() {
    const box = document.getElementById("ckWeak");
    if (!box) return;
    const items = data.weak_students || [];
    if (!items.length) {
      box.innerHTML = '<div class="ck-empty">暂无学生数据</div>';
      return;
    }
    box.innerHTML = "";
    items.forEach((student) => {
      const row = document.createElement("div");
      row.className = "ck-weak-row";
      const name = document.createElement("span");
      const strong = document.createElement("strong");
      strong.textContent = student.real_name;
      name.appendChild(strong);
      const cls = document.createElement("span");
      cls.textContent = student.class_name;
      const avg = document.createElement("span");
      avg.textContent = student.total ? student.avg_score + " 分" : "—";
      const total = document.createElement("span");
      total.textContent = student.total + " 次";
      const pill = document.createElement("span");
      pill.className = "pill ck-pill-" + student.tone;
      pill.textContent = student.status;
      row.appendChild(name); row.appendChild(cls); row.appendChild(avg); row.appendChild(total); row.appendChild(pill);
      row.title = "用户名：" + student.username + " · 高风险选择 " + student.risky_count + " 次 · 测验最高 " + student.quiz_best + " 分";
      box.appendChild(row);
    });
  }

  drawBar();
  drawTrend();
  drawHeatmap();
  drawRisky();
  drawWeak();
  window.addEventListener("resize", function () { drawBar(); drawTrend(); });
})();
