(function () {
  const dataEl = document.getElementById("pathData");
  const canvas = document.getElementById("radarChart");
  if (!dataEl || !canvas) return;
  const data = JSON.parse(dataEl.textContent);
  const labels = (data.radar && data.radar.labels) || [];
  const values = (data.radar && data.radar.values) || [];
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const width = 540, height = 440;
  canvas.width = width * dpr;
  canvas.height = height * dpr;
  ctx.scale(dpr, dpr);

  const cx = width / 2, cy = height / 2 + 6;
  const radius = 145;
  const total = Math.max(labels.length, 3);
  const point = (index, ratio) => {
    const angle = -Math.PI / 2 + (index / total) * Math.PI * 2;
    return [cx + Math.cos(angle) * radius * ratio, cy + Math.sin(angle) * radius * ratio];
  };

  function draw() {
    ctx.clearRect(0, 0, width, height);
    // 背景网格
    for (let ring = 1; ring <= 5; ring++) {
      ctx.beginPath();
      for (let i = 0; i < total; i++) {
        const p = point(i, ring / 5);
        if (i === 0) ctx.moveTo(p[0], p[1]); else ctx.lineTo(p[0], p[1]);
      }
      ctx.closePath();
      ctx.strokeStyle = ring === 5 ? "#d9cef2" : "#ede5f8";
      ctx.lineWidth = ring === 5 ? 1.6 : 1;
      ctx.stroke();
    }
    // 轴线
    for (let i = 0; i < total; i++) {
      const p = point(i, 1);
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(p[0], p[1]);
      ctx.strokeStyle = "#e6def5";
      ctx.lineWidth = 1;
      ctx.stroke();
    }
    // 数据多边形
    if (values.length) {
      ctx.beginPath();
      values.forEach((value, i) => {
        const p = point(i, Math.max(0.02, Math.min(1, value / 100)));
        if (i === 0) ctx.moveTo(p[0], p[1]); else ctx.lineTo(p[0], p[1]);
      });
      ctx.closePath();
      const gradient = ctx.createLinearGradient(cx - radius, cy - radius, cx + radius, cy + radius);
      gradient.addColorStop(0, "rgba(255, 126, 178, 0.34)");
      gradient.addColorStop(1, "rgba(124, 108, 240, 0.34)");
      ctx.fillStyle = gradient;
      ctx.fill();
      ctx.strokeStyle = "#e85d8a";
      ctx.lineWidth = 2.4;
      ctx.stroke();
      values.forEach((value, i) => {
        const p = point(i, Math.max(0.02, Math.min(1, value / 100)));
        ctx.beginPath();
        ctx.arc(p[0], p[1], 4.2, 0, Math.PI * 2);
        ctx.fillStyle = "#ffffff";
        ctx.fill();
        ctx.strokeStyle = value >= 80 ? "#2fbfa0" : value >= 50 ? "#f0a23a" : "#e85d8a";
        ctx.lineWidth = 2.2;
        ctx.stroke();
      });
    }
    // 标签
    ctx.font = "700 12px 'Microsoft YaHei', sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    labels.forEach((label, i) => {
      const angle = -Math.PI / 2 + (i / total) * Math.PI * 2;
      const lx = cx + Math.cos(angle) * (radius + 34);
      const ly = cy + Math.sin(angle) * (radius + 30);
      const text = label.length > 6 ? label.slice(0, 6) : label;
      ctx.fillStyle = "#5c4b70";
      ctx.fillText(text + " " + (values[i] || 0) + "%", lx, ly);
    });
    ctx.textAlign = "left";
    ctx.fillStyle = "#9b7c8b";
    ctx.font = "600 12px 'Microsoft YaHei', sans-serif";
    ctx.fillText(data.algorithm || "", 16, height - 16);
  }
  draw();
})();
