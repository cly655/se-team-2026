(function () {
  const btn = document.getElementById("urlDetectBtn");
  const clearBtn = document.getElementById("urlClearBtn");
  const input = document.getElementById("urlText");
  const hint = document.getElementById("urlHint");
  const placeholder = document.getElementById("urlPlaceholder");
  const resultBox = document.getElementById("urlResult");
  const errorBox = document.getElementById("urlError");
  if (!btn || !input) return;

  const $ = (id) => document.getElementById(id);

  function setLoading(loading) {
    btn.disabled = loading;
    btn.textContent = loading ? "检测中…" : "开始链接检测";
  }

  document.querySelectorAll("[data-example]").forEach(function (el) {
    el.addEventListener("click", function () {
      input.value = el.getAttribute("data-example");
      detect();
    });
  });

  function render(data) {
    placeholder.style.display = "none";
    errorBox.style.display = "none";
    resultBox.style.display = "block";
    const colors = { high: "#e8485f", medium: "#f0a23a", low: "#4b8fe0", safe: "#39b594" };
    const color = colors[data.tone] || "#ff7aa8";
    $("urlRiskScore").textContent = data.risk_score;
    const circle = $("urlRiskCircle");
    const total = 289;
    circle.style.stroke = color;
    circle.style.strokeDashoffset = String(total - (total * data.risk_score) / 100);
    const level = $("urlRiskLevel");
    level.textContent = data.level;
    level.className = "level-pill level-" + data.tone;
    $("urlSummary").textContent = data.summary;

    const meta = $("urlMeta");
    meta.innerHTML = "";
    [["主机", data.host], ["主域名", data.registrable_domain], ["协议", data.scheme.toUpperCase()]].forEach(function (pair) {
      const span = document.createElement("span");
      span.textContent = pair[0] + "：" + pair[1];
      meta.appendChild(span);
    });

    const brandBox = $("urlBrandAlert");
    if (data.similar_brand) {
      const b = data.similar_brand;
      brandBox.textContent = "疑似仿冒「" + b.brand + "」：官方域名是 " + b.official + "，当前链接指向 " + b.target + "。" + b.detail;
      brandBox.style.display = "block";
    } else if (data.is_official) {
      brandBox.textContent = "已核对：该域名属于收录的「" + data.official_brand + "」官方域名。";
      brandBox.style.background = "#eefaf4";
      brandBox.style.borderColor = "#bde9d8";
      brandBox.style.color = "#237a64";
      brandBox.style.display = "block";
    } else {
      brandBox.style.display = "none";
    }

    const features = $("urlFeatures");
    features.innerHTML = "";
    if (!data.features || !data.features.length) {
      const p = document.createElement("p");
      p.className = "stat-note";
      p.textContent = "未命中风险特征。";
      features.appendChild(p);
    } else {
      data.features.forEach(function (item) {
        const row = document.createElement("div");
        row.className = "feature-row";
        const name = document.createElement("strong");
        name.textContent = item.label;
        const desc = document.createElement("div");
        desc.className = "feature-desc";
        const p = document.createElement("p");
        p.textContent = item.detail;
        desc.appendChild(p);
        const points = document.createElement("span");
        points.className = "feature-points";
        points.textContent = "+" + item.points;
        row.appendChild(name);
        row.appendChild(desc);
        row.appendChild(points);
        features.appendChild(row);
      });
    }

    const safeWrap = $("urlSafeWrap");
    const safeList = $("urlSafeSignals");
    safeList.innerHTML = "";
    if (data.safe_signals && data.safe_signals.length) {
      safeWrap.style.display = "block";
      data.safe_signals.forEach(function (line) {
        const li = document.createElement("li");
        li.textContent = line;
        safeList.appendChild(li);
      });
    } else {
      safeWrap.style.display = "none";
    }

    const advice = $("urlAdvice");
    advice.innerHTML = "";
    (data.advice || []).forEach(function (line) {
      const li = document.createElement("li");
      li.textContent = line;
      advice.appendChild(li);
    });
  }

  function detect() {
    const value = input.value.trim();
    errorBox.style.display = "none";
    if (!value) {
      errorBox.textContent = "请先输入需要检测的链接或域名。";
      errorBox.style.display = "block";
      input.focus();
      return;
    }
    setLoading(true);
    hint.textContent = "正在解析域名结构并计算仿冒相似度…";
    fetch("/api/url/detect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: value }),
    })
      .then(function (resp) { return resp.json().then(function (body) { return { ok: resp.ok, body: body }; }); })
      .then(function (res) {
        if (!res.ok) {
          errorBox.textContent = (res.body && res.body.error) || "检测失败，请稍后重试";
          errorBox.style.display = "block";
          return;
        }
        render(res.body);
        hint.textContent = "检测完成：未访问该链接。";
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
    resultBox.style.display = "none";
    errorBox.style.display = "none";
    placeholder.style.display = "flex";
    input.focus();
  });
  input.addEventListener("keydown", function (event) {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") detect();
  });
})();
