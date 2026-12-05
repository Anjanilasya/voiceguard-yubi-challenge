function highlight(text, excerpts) {
  let html = text;
  for (const excerpt of excerpts) {
    const clip = (excerpt || "").slice(0, 80);
    if (!clip) continue;
    html = html.replaceAll(clip, `<mark>${clip}</mark>`);
  }
  return html;
}

async function load() {
  const id = window.VOICEGUARD_CONVERSATION_ID;
  const data = await window.vg.get("/api/conversations/" + encodeURIComponent(id));
  const a = data.audit || {};
  document.getElementById("detailKpis").innerHTML = [
    ["Risk score", a.risk_score ?? "—"],
    ["Risk band", a.risk_category || "—"],
    ["Violations", a.violation_count ?? 0],
    ["Highest severity", a.highest_severity || "—"],
  ].map(([label, value]) => `<article class="kpi"><div class="label">${label}</div><div class="value">${value}</div></article>`).join("");

  const excerpts = (data.findings || []).filter((f) => f.classification !== "mention").map((f) => f.excerpt);
  document.getElementById("transcript").innerHTML = (data.turns || []).map((turn) => `
    <div class="turn ${turn.speaker}">
      <div class="who">${turn.speaker}</div>
      <div>${highlight(turn.text || "", excerpts)}</div>
    </div>
  `).join("") || "<p class='muted'>No turns stored. This record may be a processing failure.</p>";

  if (data.status === "failed") {
    document.getElementById("findings").innerHTML = `<div class="finding"><strong>Processing failed</strong><p>${data.failure_reason || "Unknown error"}</p><p>This conversation is not classified as safe.</p></div>`;
    return;
  }
  document.getElementById("findings").innerHTML = (data.findings || []).map((f) => `
    <div class="finding">
      <div class="meta">
        ${window.vg.badge(f.category)}
        ${window.vg.badge(f.severity)}
        ${window.vg.badge(f.classification)}
        <span class="muted">${f.speaker}</span>
      </div>
      <p>${f.explanation}</p>
      <div class="excerpt">${f.excerpt}</div>
      <p><strong>Corrective action:</strong> ${f.corrective_action}</p>
    </div>
  `).join("") || "<p class='muted'>No findings. Conversation scored as policy-clear under current detectors.</p>";
}

load();
