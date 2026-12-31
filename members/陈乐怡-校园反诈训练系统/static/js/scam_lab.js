(function () {
  const btn = document.getElementById("detectBtn");
  const clearBtn = document.getElementById("clearBtn");
  const input = document.getElementById("scamText");
  const hint = document.getElementById("detectHint");
  const placeholder = document.getElementById("labPlaceholder");
  const resultBox = document.getElementById("labResult");
  const errorBox = document.getElementById("labError");
  if (!btn || !input) return;

  const $ = (id) => document.getElementById(id);

  function setLoading(loading) {
    btn.disabled = loading;
    btn.textContent = loading ? "AI 分析中…" : "开始 AI 检测";
  }

  function render(data) {
    placeholder.style.display = "none";
    errorBox.style.display = "none";
    resultBox.style.display = "block";
    const colors = { high: "#e8485f", medium: "#f0a23a", low: "#4b8fe0", safe: "#39b594" };
    const color = colors[data.tone] || "#ff7aa8";
    $("riskScore").textContent = data.risk_score;
    const circle = $("riskCircle");
    const total = 289;
    circle.style.stroke = color;
    circle.style.strokeDashoffset = String(total - (total * data.risk_score) / 100);
    const level = $("riskLevel");
    level.textContent = data.level + "风险";
    level.className = "level-pill level-" + data.tone;
    $("scamProb").textContent = "诈骗概率 " + data.scam_probability + "%";
    $("riskSummary").textContent = data.summary;

    const bars = $("typeBars");
    bars.innerHTML = "";
    (data.top_types || []).forEach(function (item) {
      const row = document.createElement("div");
      row.className = "prob-row";
      const name = document.createElement("span");
      name.textContent = item.label;
      const track = document.createElement("div");
      track.className = "prob-track";
      const fill = document.createElement("div");
      fill.className = "prob-fill";
      fill.style.width = Math.max(2, Math.min(100, item.prob)) + "%";
      track.appendChild(fill);
      const val = document.createElement("strong");
      val.textContent = item.prob + "%";
      row.appendChild(name);
      row.appendChild(track);
      row.appendChild(val);
      bars.appendChild(row);
    });

    const tactics = $("tactics");
    tactics.innerHTML = "";
    if (!data.tactics || !data.tactics.length) {
      const tip = document.createElement("p");
      tip.className = "stat-note";
      tip.textContent = "未检测到明显的话术操控特征。";
      tactics.appendChild(tip);
    } else {
      data.tactics.forEach(function (item) {
        const chip = document.createElement("span");
        chip.className = "tactic-chip";
        chip.textContent = item.category;
        const small = document.createElement("small");
        small.textContent = item.words.join("、");
        chip.appendChild(small);
        tactics.appendChild(chip);
      });
    }

    $("highlightBox").innerHTML = data.highlighted_html || "";
    const similar = $("similarCases");
    similar.innerHTML = "";
    if (!data.similar_cases || !data.similar_cases.length) {
      const empty = document.createElement("p");
      empty.className = "stat-note";
      empty.textContent = "暂无相似案例。";
      similar.appendChild(empty);
    } else {
      data.similar_cases.forEach(function (item) {
        const link = document.createElement("a");
        link.className = "similar-item";
        link.href = item.url || "#";
        const title = document.createElement("strong");
        title.textContent = item.title;
        const meta = document.createElement("span");
        meta.textContent = item.kind + " · " + item.fraud_type + " · 相似度 " + item.score + "%";
        const p = document.createElement("p");
        p.textContent = item.snippet;
        link.appendChild(title);
        link.appendChild(meta);
        link.appendChild(p);
        similar.appendChild(link);
      });
    }
    const advice = $("adviceList");
    advice.innerHTML = "";
    (data.advice || []).forEach(function (line) {
      const li = document.createElement("li");
      li.textContent = line;
      advice.appendChild(li);
    });
  }

  function detect() {
    const text = input.value.trim();
    errorBox.style.display = "none";
    if (!text) {
      errorBox.textContent = "请先输入需要检测的短信或聊天内容。";
      errorBox.style.display = "block";
      input.focus();
      return;
    }
    setLoading(true);
    hint.textContent = "正在计算 TF-IDF 特征并进行分类推理…";
    fetch("/api/scam/detect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text }),
    })
      .then(function (resp) { return resp.json().then(function (body) { return { ok: resp.ok, body: body }; }); })
      .then(function (res) {
        if (!res.ok) {
          errorBox.textContent = (res.body && res.body.error) || "检测失败，请稍后重试";
          errorBox.style.display = "block";
          return;
        }
        render(res.body);
        hint.textContent = "检测完成：本地模型没有上传任何数据。";
      })
      .catch(function () {
        errorBox.textContent = "网络异常，请确认服务已启动后重试。";
        errorBox.style.display = "block";
      })
      .finally(function () { setLoading(false); });
  }

  btn.addEventListener("click", detect);
  clearBtn.addEventListener("click", function () {
    input.value = "";
    input.focus();
    resultBox.style.display = "none";
    errorBox.style.display = "none";
    placeholder.style.display = "flex";
    hint.textContent = "本地离线模型，内容不会上传到外部服务器。";
  });
  input.addEventListener("keydown", function (event) {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") detect();
  });
  document.querySelectorAll("[data-example]").forEach(function (el) {
    el.addEventListener("click", function () {
      input.value = el.getAttribute("data-example") || "";
      detect();
    });
  });
})();
