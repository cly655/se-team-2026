document.addEventListener("DOMContentLoaded", function () {
  var widget = document.getElementById("assistantWidget");
  var panel = document.getElementById("assistantPanel");
  var toggle = document.getElementById("assistantToggle");
  var closeBtn = document.getElementById("assistantClose");
  var form = document.getElementById("assistantForm");
  var input = document.getElementById("assistantQuestion");
  var sendBtn = document.getElementById("assistantSend");
  var messages = document.getElementById("assistantMessages");
  if (!widget || !panel) return;

  var history = [];
  var busy = false;

  function scrollBottom() {
    messages.scrollTop = messages.scrollHeight;
  }

  function openPanel() {
    widget.classList.add("open");
    panel.setAttribute("aria-hidden", "false");
    window.setTimeout(function () { input && input.focus(); }, 80);
    scrollBottom();
  }

  function closePanel() {
    widget.classList.remove("open");
    panel.setAttribute("aria-hidden", "true");
  }

  toggle.addEventListener("click", function (event) {
    event.stopPropagation();
    if (widget.classList.contains("open")) closePanel(); else openPanel();
  });
  closeBtn.addEventListener("click", closePanel);

  function appendUser(text) {
    var box = document.createElement("div");
    box.className = "assistant-msg is-user";
    var p = document.createElement("p");
    p.textContent = text;
    box.appendChild(p);
    messages.appendChild(box);
    scrollBottom();
  }

  function appendTyping() {
    var box = document.createElement("div");
    box.className = "assistant-msg is-bot";
    box.id = "assistantTyping";
    box.innerHTML = '<span class="assistant-typing"><i></i><i></i><i></i> 正在检索知识库…</span>';
    messages.appendChild(box);
    scrollBottom();
    return box;
  }

  function appendBot(data) {
    var box = document.createElement("div");
    box.className = "assistant-msg is-bot";

    var p = document.createElement("p");
    p.textContent = data.answer || "";
    box.appendChild(p);

    var meta = document.createElement("div");
    meta.className = "assistant-meta";
    var intentPill = document.createElement("span");
    intentPill.className = "assistant-pill" + (data.intent === "emergency" ? " is-warm" : (data.intent === "scam_check" ? " is-green" : ""));
    intentPill.textContent = data.intent_label || "反诈咨询";
    meta.appendChild(intentPill);
    if (data.intent !== "blocked") {
      var confPill = document.createElement("span");
      confPill.className = "assistant-pill";
      confPill.textContent = "置信度 " + (data.confidence_label || "—") + (typeof data.confidence === "number" ? "（" + Math.round(data.confidence * 100) + "%）" : "");
      meta.appendChild(confPill);
    }
    box.appendChild(meta);

    if (Array.isArray(data.citations) && data.citations.length) {
      var list = document.createElement("div");
      list.className = "assistant-citations";
      data.citations.forEach(function (item) {
        var link = document.createElement("a");
        link.className = "assistant-citation";
        link.href = item.url || "#";
        var title = document.createElement("b");
        title.textContent = "[" + item.index + "] " + (item.type_label ? item.type_label + " · " : "") + item.title;
        var snip = document.createElement("span");
        snip.textContent = item.snippet || "";
        link.appendChild(title);
        link.appendChild(snip);
        list.appendChild(link);
      });
      box.appendChild(list);
    }

    if (Array.isArray(data.followups) && data.followups.length) {
      var chips = document.createElement("div");
      chips.className = "assistant-chips";
      data.followups.forEach(function (text) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = text;
        btn.addEventListener("click", function () { ask(text); });
        chips.appendChild(btn);
      });
      box.appendChild(chips);
    }
    messages.appendChild(box);
    scrollBottom();
  }

  function appendError(text) {
    var box = document.createElement("div");
    box.className = "assistant-msg is-error";
    var p = document.createElement("p");
    p.textContent = text;
    box.appendChild(p);
    messages.appendChild(box);
    scrollBottom();
  }

  function ask(question) {
    var text = (question || "").trim();
    if (!text || busy) return;
    busy = true;
    sendBtn.disabled = true;
    appendUser(text);
    input.value = "";
    var typing = appendTyping();
    fetch("/api/assistant/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: text, history: history.slice(-6) }),
    })
      .then(function (res) {
        return res.json().then(function (data) { return { ok: res.ok, data: data }; });
      })
      .then(function (result) {
        if (typing && typing.parentNode) typing.parentNode.removeChild(typing);
        if (!result.ok) {
          appendError(result.data.error || "助手暂时无法回答，请稍后再试。");
          return;
        }
        history.push({ role: "user", content: text });
        history.push({ role: "assistant", content: result.data.answer || "" });
        appendBot(result.data);
      })
      .catch(function () {
        if (typing && typing.parentNode) typing.parentNode.removeChild(typing);
        appendError("网络开小差了，请稍后再试。");
      })
      .finally(function () {
        busy = false;
        sendBtn.disabled = false;
        if (widget.classList.contains("open")) input.focus();
      });
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    ask(input.value);
  });

  messages.addEventListener("click", function (event) {
    var target = event.target.closest("[data-question]");
    if (target) {
      if (!widget.classList.contains("open")) openPanel();
      ask(target.getAttribute("data-question"));
    }
  });
});
