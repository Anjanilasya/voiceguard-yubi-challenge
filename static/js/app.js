window.vg = {
  async get(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
  badge(value) {
    const v = value == null || value === "" ? "—" : String(value);
    return `<span class="badge ${v}">${v}</span>`;
  },
  fmt(n) {
    if (n == null || Number.isNaN(Number(n))) return "0";
    return Number(n).toLocaleString();
  },
};
