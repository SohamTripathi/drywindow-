const API = "https://oinxvwbfehghizmvjyagwoa6440fvrfv.lambda-url.ap-south-1.on.aws/"; 
const out = document.getElementById("out");
let last = null;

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
function render() {
  out.replaceChildren();
  if (!last) return;
  const thick = document.getElementById("thick").checked;
  out.appendChild(el("h2", "", `${last.place}${last.country ? ", " + last.country : ""}`));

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
    card.appendChild(el("div", "small", `Score ${Math.round(w.score)}/100 · humidity ${Math.round(w.humidity)}% · wind ${w.wind_speed} km/h · cloud ${Math.round(w.cloud_cover)}%`));
    out.appendChild(card);
  }
}
document.getElementById("thick").addEventListener("change", render);
document.getElementById("f").addEventListener("submit", async (e) => {
  e.preventDefault();
  const city = document.getElementById("city").value.trim();
  out.replaceChildren(el("p", "", "Checking the forecast..."));
  try {
    const r = await fetch(`${API}?city=${encodeURIComponent(city)}`);
    const data = await r.json();
    if (!r.ok) { last = null; out.replaceChildren(el("div", "card poor", data.error || "Something went wrong")); return; }
    last = data; render();
  } catch (err) {
    last = null;
    out.replaceChildren(el("div", "card poor", "Could not reach the server. Try again."));
  }
});