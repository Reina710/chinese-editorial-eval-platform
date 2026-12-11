const $ = (id) => document.getElementById(id);
let review;
let example;
let downloadUrl;

async function api(path, method = "GET", body) {
  const options = { method };
  if (body) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  const resp = await fetch(path, options);
  const value = await resp.json();
  if (!resp.ok) {
    if (resp.status === 409 && review) {
      review = await api("/api/reviews/" + review.id);
      render();
    }
    throw new Error(typeof value.detail === "string" ? value.detail : "请求失败，请重试。");
  }
  return value;
}

function action(fn) {
  return async () => {
    try { await fn(); }
    catch (error) { $("status").textContent = error.message; }
  };
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function showOriginal() {
  const chars = Array.from(review.document);
  const root = $("annotated");
  root.replaceChildren();
  let last = 0;
  for (const edit of [...review.edits].sort((a, b) => a.start - b.start)) {
    root.append(chars.slice(last, edit.start).join(""), el("mark", chars.slice(edit.start, edit.end).join("")));
    last = edit.end;
  }
  root.append(chars.slice(last).join(""));
}

async function decide(edit, choice) {
  const body = { expected_version: review.version, action: choice };
  if (choice === "edit") {
    const replacement = window.prompt("输入替换文字", edit.after);
    if (replacement === null) return;
    body.replacement = replacement;
  }
  review = await api(`/api/reviews/${review.id}/decisions/${edit.id}`, "PATCH", body);
  $("output").hidden = true;
  $("status").textContent = "已保存本次终审决定。";
  render();
}

function render() {
  $("inbox").hidden = true;
  $("desk").hidden = false;
  $("review-title").textContent = review.title;
  $("format").textContent = review.format_checks.join(" · ");
  $("risk").textContent = review.risk.note;
  $("proof-count").textContent = review.edits.length + " 条改字建议";
  $("counter").textContent = Object.keys(review.decisions).length + " / " + review.edits.length + " 已处理";
  $("ref").textContent = "审稿记录 " + review.id.slice(0, 10) + " · 版本 " + review.version;
  showOriginal();
  const list = $("edits");
  list.replaceChildren();
  const labels = { accept: "已采纳", reject: "已保留原文", edit: "已手改" };
  for (const edit of review.edits) {
    const item = el("div", undefined, "edit");
    const line = el("div", undefined, "change");
    line.append(el("span", edit.context), el("span", "→"), el("strong", edit.context.replace(edit.before, edit.after)),
                el("small", edit.votes.length === 3 ? "三路校对意见一致" : "两种提示一致"));
    const actions = el("div", undefined, "actions");
    const saved = review.decisions[edit.id];
    if (saved) actions.append(el("span", labels[saved.action], "decision"));
    for (const [choice, title] of [["accept", "采纳"], ["reject", "保留原文"], ["edit", "手改"]]) {
      const btn = el("button", title, choice === "accept" ? "" : "secondary");
      btn.dataset.edit = edit.id;
      btn.dataset.choice = choice;
      btn.disabled = saved?.action === choice && choice !== "edit";
      btn.onclick = action(() => decide(edit, choice));
      actions.append(btn);
    }
    item.append(line, actions);
    list.append(item);
  }
}

async function submit() {
  review = await api("/api/submissions", "POST", { message_id: example.message_id });
  $("status").textContent = review.reused ? "已打开同一条审稿记录，版本和编辑决定保留。" : "成稿已进入审稿台。";
  render();
}
$("send").onclick = action(submit);
$("repeat").onclick = action(submit);
$("export").onclick = action(async () => {
  const result = await api("/api/reviews/" + review.id + "/export", "POST", { expected_version: review.version });
  $("final-text").textContent = result.text;
  $("snapshot").textContent = "首次导出快照 · 版本 " + result.first_export.version;
  if (downloadUrl) URL.revokeObjectURL(downloadUrl);
  downloadUrl = URL.createObjectURL(new Blob([result.text], { type: "text/plain;charset=utf-8" }));
  $("download").href = downloadUrl;
  $("output").hidden = false;
  $("status").textContent = "终稿已生成，首份反馈快照可回查。";
  $("output").scrollIntoView({ block: "center", behavior: "smooth" });
});
action(async () => {
  example = await api("/api/example");
  $("case-title").textContent = example.title;
  $("message").textContent = example.document;
  $("send").disabled = false;
})();
