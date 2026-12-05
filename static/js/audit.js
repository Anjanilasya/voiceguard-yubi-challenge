const resultCard = document.getElementById("resultCard");
const resultPre = document.getElementById("resultPre");

function show(data) {
  resultCard.hidden = false;
  resultPre.textContent = JSON.stringify(data, null, 2);
}

document.getElementById("singleForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const res = await fetch("/api/audit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      conversation_id: fd.get("conversation_id"),
      timestamp: fd.get("timestamp"),
      transcript: fd.get("transcript"),
    }),
  });
  show(await res.json());
});

document.getElementById("csvForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const res = await fetch("/api/upload", { method: "POST", body: fd });
  show(await res.json());
});

document.getElementById("batchForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  e.preventDefault();
  const raw = new FormData(e.target).get("batch");
  let payload;
  try {
    payload = JSON.parse(raw);
  } catch {
    show({ error: "Batch JSON is invalid" });
    return;
  }
  const res = await fetch("/api/audit/batch", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  show(await res.json());
});
