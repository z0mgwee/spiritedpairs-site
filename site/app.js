// Spirited Pairs: renders the episode list from data.json (written by update.py).
(async function () {
  const $ = (id) => document.getElementById(id);
  const watchUrl = (id) => `https://www.youtube.com/watch?v=${id}`;
  const thumb = (id, size) => `https://i.ytimg.com/vi/${id}/${size}.jpg`;
  const fmtDate = (iso) => iso
    ? new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })
    : "";

  // "Spirited Pairs - Cigar Name with Whiskey" -> { cigar, spirit }
  function splitPair(v) {
    if (v.cigar || v.spirit) return { cigar: v.cigar || "", spirit: v.spirit || "" };
    const t = v.title.replace(/^\s*spirited\s*pairs\s*(?:[-–—:|]+\s*)?/i, "").replace(/\s+/g, " ").trim();
    const iv = t.match(/interviews?\s*[-–—:|]\s*(.+)$/i);
    if (iv) return { cigar: `Interview with ${iv[1]}`, spirit: "" };
    for (const sep of [/\s+(?:paired with|with(?: the)?|w\/)\s+/i, /\s+(?:and(?: the)?|&|\+)\s+/i]) {
      const m = t.match(sep);
      if (m) return { cigar: t.slice(0, m.index), spirit: t.slice(m.index + m[0].length) };
    }
    return { cigar: t, spirit: "" };
  }

  function fillTitle(el, v) {
    const { cigar, spirit } = splitPair(v);
    el.textContent = cigar;
    if (spirit) {
      const w = document.createElement("span");
      w.className = "with"; w.textContent = "paired with";
      const s = document.createElement("span");
      s.className = "spirit"; s.textContent = spirit;
      el.append(w, s);
    }
  }

  let data;
  try {
    const res = await fetch("data.json", { cache: "no-cache" });
    data = await res.json();
  } catch (err) {
    $("count").textContent = "Episodes are loading slowly. Try refreshing, or watch on YouTube.";
    return;
  }

  const site = data.site || {};
  const videos = data.videos || [];
  const channel = data.channel_url || "https://www.youtube.com/@SpiritedPairs";

  // Site text
  if (site.about) $("about-text").textContent = site.about;
  // The address arrives scrambled (see update.py) and is only assembled when clicked.
  if (Array.isArray(data.contact) && data.contact.length === 2) {
    const c = $("contact");
    c.href = "#about";
    c.hidden = false;
    c.addEventListener("click", (e) => {
      e.preventDefault();
      const [domain, user] = data.contact.map((s) => [...s].reverse().join(""));
      const address = `${user}@${domain}`;
      c.textContent = address; // shown too, for visitors without an email app
      window.location.href = `mailto:${address}?subject=${encodeURIComponent("Spirited Pairs")}`;
    });
  }
  document.querySelectorAll("[data-channel]").forEach((a) => (a.href = `${channel}?sub_confirmation=1`));
  $("year").textContent = new Date().getFullYear();

  const labels = { youtube: "YouTube", instagram: "Instagram", facebook: "Facebook", tiktok: "TikTok", x: "X" };
  for (const [key, url] of Object.entries(data.social || {})) {
    if (!url) continue;
    const li = document.createElement("li");
    const a = document.createElement("a");
    a.href = url; a.target = "_blank"; a.rel = "noopener";
    a.textContent = labels[key] || key;
    li.append(a);
    $("social").append(li);
  }

  // Featured episode with a click-to-play player (no YouTube scripts until clicked)
  const featured = videos.find((v) => v.id === data.featured) || videos[0];
  if (featured) {
    const img = $("hero-img");
    img.onload = () => { if (img.naturalWidth <= 120) img.src = thumb(featured.id, "hqdefault"); };
    img.src = thumb(featured.id, "maxresdefault");
    fillTitle($("hero-title"), featured);
    $("hero-meta").textContent = fmtDate(featured.published);
    $("hero-desc").textContent = (featured.description || "").split(/\n\s*\n/)[0];
    $("hero-link").href = watchUrl(featured.id);
    if (featured.id !== videos[0].id) $("hero-eyebrow").textContent = "Featured pairing";
    $("play").addEventListener("click", () => {
      const f = document.createElement("iframe");
      f.src = `https://www.youtube-nocookie.com/embed/${featured.id}?autoplay=1&rel=0`;
      f.title = featured.title;
      f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
      f.allowFullscreen = true;
      $("player").replaceChildren(f);
    });
  }

  // Episode grid
  const tpl = $("card");
  const cards = videos.map((v) => {
    const node = tpl.content.firstElementChild.cloneNode(true);
    const a = node.querySelector("a");
    a.href = v.is_short ? `https://www.youtube.com/shorts/${v.id}` : watchUrl(v.id);
    a.setAttribute("aria-label", `${v.title} (opens YouTube)`);
    node.querySelector("img").src = thumb(v.id, "hqdefault");
    fillTitle(node.querySelector("h3"), v);
    node.querySelector(".meta").textContent = fmtDate(v.published);
    $("grid").append(node);
    return { node, v, tagEl: node.querySelector(".tag"),
             text: `${v.title} ${v.description || ""}`.toLowerCase() };
  });

  // Category chips appear only once there is more than one kind of video
  const cats = [...new Set(videos.map((v) => v.category).filter(Boolean))];
  let activeCat = "";
  if (cats.length > 1) {
    cards.forEach((c) => (c.tagEl.textContent = c.v.category));
    for (const name of ["All", ...cats]) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "chip"; b.textContent = name;
      b.setAttribute("aria-pressed", String(name === "All"));
      b.addEventListener("click", () => {
        activeCat = name === "All" ? "" : name;
        $("chips").querySelectorAll(".chip").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
        apply();
      });
      $("chips").append(b);
    }
  }

  function apply() {
    const terms = $("q").value.toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const c of cards) {
      const ok = (!activeCat || c.v.category === activeCat) && terms.every((t) => c.text.includes(t));
      c.node.hidden = !ok;
      if (ok) shown++;
    }
    $("empty").hidden = shown > 0;
    $("count").textContent = shown === cards.length
      ? `${cards.length} episodes, newest first`
      : `${shown} of ${cards.length} episodes`;
  }
  $("q").addEventListener("input", apply);
  apply();
})();
