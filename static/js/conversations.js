let page = 1;

function query() {
  const fd = new FormData(document.getElementById("filters"));
  const params = new URLSearchParams(fd);
  params.set("page", String(page));
  params.set("page_size", "20");
  document.getElementById("exportLink").href = "/api/export?" + new URLSearchParams(fd).toString();
  return params;
}

async function load() {
  const data = await window.vg.get("/api/conversations?" + query().toString());
  document.getElementById("tableBody").innerHTML = data.items.map((row) => `
    <tr>
      <td><a href="/conversations/${row.conversation_id}">${row.conversation_id}</a></td>
      <td>${row.timestamp || ""}</td>
      <td>${window.vg.badge(row.status)}</td>
      <td>${row.risk_score ?? "—"}</td>
      <td>${window.vg.badge(row.risk_category)}</td>
      <td>${window.vg.badge(row.highest_severity)}</td>
      <td>${row.violation_count}</td>
    </tr>
  `).join("") || `<tr><td colspan="7">No conversations match the filters.</td></tr>`;
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  document.getElementById("pageMeta").textContent = `Page ${data.page} of ${pages} · ${data.total} records`;
  document.getElementById("prevPage").disabled = data.page <= 1;
  document.getElementById("nextPage").disabled = data.page >= pages;
}

document.getElementById("filters").addEventListener("submit", (e) => {
  e.preventDefault();
  page = 1;
  load();
});
document.getElementById("prevPage").addEventListener("click", () => { page = Math.max(1, page - 1); load(); });
document.getElementById("nextPage").addEventListener("click", () => { page += 1; load(); });

const params = new URLSearchParams(window.location.search);
if (params.get("flagged")) document.querySelector('[name="flagged"]').value = params.get("flagged");
load();
