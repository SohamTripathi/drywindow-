const API = "https://oinxvwbfehghizmvjyagwoa6440fvrfv.lambda-url.ap-south-1.on.aws/";   // e.g. https://xxxx.lambda-url.ap-south-1.on.aws/
const GEO = "https://geocoding-api.open-meteo.com/v1/search";
const out = document.getElementById("out");
const cityInput = document.getElementById("city");
const list = document.getElementById("cities");
let last = null;
let picks = {};      // "Lucknow, Uttar Pradesh, India" -> place object
let timer = null;

function fmt(iso) {                      // "2026-12-20T12:00:00" -> "20 Dec, 12:00"
  const [d, t] = iso.split("T");
  const [, m, day] = d.split("-");
  const months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  return `${parseInt(day)} ${months[parseInt(m)-1]}, ${t.slice(0,5)}`;
}
function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text) e.textContent = text;
  return e;
}
function why(w) {
  const bits = [];
  if (w.humidity < 45) bits.push("dry air");
  else if (w.humidity > 70) bits.push("humid air");
  if (w.wind_speed >= 8) bits.push("a good breeze");
  else if (w.wind_speed < 3) bits.push("hardly any wind");
  if (w.cloud_cover < 40) bits.push("plenty of sun");
  else if (w.cloud_cover > 80) bits.push("heavy cloud");
  if (!bits.length) return "Mixed conditions.";
  const s = bits.join(", ").replace(/, ([^,]*)$/, " and $1");
  return s.charAt(0).toUpperCase() + s.slice(1) + ".";
}
function render() {
  out.replaceChildren();
  if (!last) return;
  const thick = document.getElementById("thick").checked;
  const where = [last.place, last.region, last.country].filter(Boolean).join(", ");
  out.appendChild(el("h2", "", where));

  if (last.generated_at) {
    out.appendChild(el("div", "small", `Forecast from ${fmt(last.generated_at)} (local time of the place)`));
  }
  if (last.fog) {
    out.appendChild(el("div", "fog", `Fog expected from ${fmt(last.fog.from)} until about ${fmt(last.fog.until)}. Don't hang clothes outside then.`));
  }
  if (!last.windows.length) {
    out.appendChild(el("div", "card poor", "No good drying window in the next 24 hours. Dry indoors with a fan."));
    return;
  }
  for (const w of last.windows) {
    const v = thick ? w.verdict_thick : w.verdict;
    const cls = v.startsWith("Good") ? "good" : v.startsWith("Slow") ? "slow" : "poor";
    const card = el("div", "card " + cls);
    card.appendChild(el("div", "time", `${fmt(w.start)} to ${fmt(w.end).split(", ")[1]}`));
    card.appendChild(el("div", "", v));
    card.appendChild(el("div", "small", why(w)));
    card.appendChild(el("div", "small", `Score ${Math.round(w.score)}/100 · humidity ${Math.round(w.humidity)}% · wind ${w.wind_speed} km/h · cloud ${Math.round(w.cloud_cover)}%`));
    out.appendChild(card);
  }
}

// Live suggestions with state and country
cityInput.addEventListener("input", () => {
  clearTimeout(timer);
  const q = cityInput.value.trim();
  if (q.length < 2) return;
  timer = setTimeout(async () => {
    try {
      const r = await fetch(`${GEO}?name=${encodeURIComponent(q)}&count=6&language=en&format=json`);
      const data = await r.json();
      list.replaceChildren();
      picks = {};
      for (const p of data.results || []) {
        const label = [p.name, p.admin1, p.country].filter(Boolean).join(", ");
        if (picks[label]) continue;
        picks[label] = p;
        const o = document.createElement("option");
        o.value = label;
        list.appendChild(o);
      }
    } catch (e) { /* suggestions are optional, ignore errors */ }
  }, 300);
});

document.getElementById("thick").addEventListener("change", render);
document.getElementById("f").addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = cityInput.value.trim();
  const pick = picks[text];
  const qs = pick
    ? new URLSearchParams({ lat: pick.latitude, lon: pick.longitude, name: pick.name,
                            region: pick.admin1 || "", country: pick.country || "" })
    : new URLSearchParams({ city: text });

  out.replaceChildren(el("p", "", "Checking the forecast..."));
  try {
    const r = await fetch(`${API}?${qs}`);
    const data = await r.json();
    if (!r.ok) {
      last = null;
      const msg = r.status === 404
        ? `${data.error}. Check the spelling or try a bigger nearby town.`
        : (data.error || "Something went wrong");
      out.replaceChildren(el("div", "card poor", msg));
      return;
    }
    last = data; render();
  } catch (err) {
    last = null;
    out.replaceChildren(el("div", "card poor", "Could not reach the server. Try again."));
  }
});