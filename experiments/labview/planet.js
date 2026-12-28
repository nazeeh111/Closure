// Orthographic Earth, sampled from an equirectangular Natural Earth mask.
// Geographic computations use degrees at the boundary and radians internally.
const rad = Math.PI / 180;
const unit = ([lat, lon]) => [
  Math.cos(lat * rad) * Math.cos(lon * rad),
  Math.cos(lat * rad) * Math.sin(lon * rad),
  Math.sin(lat * rad),
];
const inner = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const normal = (v) => {
  const n = Math.hypot(...v);
  return v.map((k) => k / n);
};
function arc(a, b, t) {
  const u = unit(a),
    v = unit(b),
    D = Math.acos(clamp(inner(u, v), -1, 1));
  if (D < 1e-8) return a;
  const w = normal(u.map((q, i) => q * Math.sin((1 - t) * D) + v[i] * Math.sin(t * D)));
  return [Math.asin(w[2]) / rad, Math.atan2(w[1], w[0]) / rad];
}
function basis(center) {
  const [a, b] = center.map((v) => v * rad);
  return [
    unit(center),
    [-Math.sin(b), Math.cos(b), 0],
    [-Math.sin(a) * Math.cos(b), -Math.sin(a) * Math.sin(b), Math.cos(a)],
  ];
}
let worldMask = null,
  staticBase = null,
  lastKey = "";
function atlas() {
  if (worldMask) return worldMask;
  const c = document.createElement("canvas"),
    w = 3600,
    h = 1800;
  c.width = w;
  c.height = h;
  const g = c.getContext("2d", { willReadFrequently: true });
  g.fillStyle = "#000";
  g.fillRect(0, 0, w, h);
  const geo = data.map;
  g.lineCap = "round";
  g.lineJoin = "round";
  for (const [name, shade, solid] of [
    ["land", 155, true],
    ["lake", 0, true],
    ["border", 200, false],
    ["state", 185, false],
  ]) {
    for (const paths of geo[name]) {
      g.beginPath();
      for (const v of paths) {
        for (let i = 0; i < v.length; i += 2) {
          const x = (180 + v[i] / geo.scale) * 10,
            y = (90 - v[i + 1] / geo.scale) * 10;
          if (i === 0) g.moveTo(x, y);
          else g.lineTo(x, y);
        }
        if (solid) g.closePath();
      }
      if (solid) {
        g.fillStyle = "rgb(" + [shade, shade, shade].join(",") + ")";
        g.fill("evenodd");
      }
      g.lineWidth = solid ? 1.1 : 0.8;
      g.strokeStyle = solid ? "#ededed" : "rgb(" + [shade, shade, shade].join(",") + ")";
      g.stroke();
    }
  }
  const raw = g.getImageData(0, 0, w, h).data;
  const a = new Uint8Array(w * h);
  for (let i = 0; i < a.length; i++) a[i] = raw[i * 4];
  worldMask = a;
  c.width = c.height = 1;
  return a;
}
function sphere(surface, center, cx, cy, radius, sun, index, scale = 1) {
  const { w, h, g, c } = surface,
    [forward, east, north] = basis(center);
  function project(latlon) {
    const v = unit(latlon);
    return {
      x: cx + radius * inner(east, v),
      y: cy - radius * inner(north, v),
      visible: inner(forward, v) > 0,
    };
  }
  const cacheKey = [index, w, h, c.width, center[0], center[1], cx, cy, radius, scale, sun].join("|");
  if (lastKey !== cacheKey) {
    const tex = atlas(),
      layer = document.createElement("canvas");
    const shrink = Math.min(1, 1350 / c.width, 880 / c.height);
    const nx = (layer.width = Math.ceil(c.width * shrink)),
      ny = (layer.height = Math.ceil(c.height * shrink));
    const ctx = layer.getContext("2d"),
      img = ctx.createImageData(nx, ny),
      a = img.data;
    const star = sun ? unit(sun) : null;
    for (let j = 0; j < ny; j++) {
      const up = (cy - ((j + 0.5) * h) / ny) / radius;
      for (let i = 0; i < nx; i++) {
        const right = (((i + 0.5) * w) / nx - cx) / radius;
        const d2 = 1 - up * up - right * right;
        if (d2 <= 0) continue;
        const front = Math.sqrt(d2);
        const vx = front * forward[0] + right * east[0] + up * north[0];
        const vy = front * forward[1] + right * east[1] + up * north[1];
        const vz = front * forward[2] + up * north[2];
        const col = clamp(Math.floor((180 + Math.atan2(vy, vx) / rad) * 10), 0, 3599);
        const row = clamp(Math.floor((90 - Math.asin(clamp(vz, -1, 1)) / rad) * 10), 0, 1799);
        const land = tex[row * 3600 + col],
          d = 4 * (j * nx + i);
        const light = star ? star[0] * vx + star[1] * vy + star[2] * vz : 0.4;
        const lit = light > 0;
        const sea = lit ? [25, 33, 46] : [16, 21, 31];
        const rock = lit ? [72, 86, 102] : [40, 46, 60];
        const k = Math.min(1, land / 155),
          shore = Math.max(0, land - 155);
        for (let ch = 0; ch < 3; ch++) {
          a[d + ch] = sea[ch] + (rock[ch] - sea[ch]) * k + shore * 0.66;
        }
        a[d + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    ctx.scale(nx / w, ny / h);
    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, radius, 0, 2 * Math.PI);
    ctx.clip();
    const strokePath = (fn, n, color, width) => {
      let start = true;
      ctx.beginPath();
      for (let k = 0; k <= n; k++) {
        const v = fn(k / n);
        const dot = inner(forward, v);
        if (dot <= 0) {
          start = true;
          continue;
        }
        const x = cx + radius * inner(east, v),
          y = cy - radius * inner(north, v);
        if (start) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
        start = false;
      }
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.stroke();
    };
    const spacing = radius > 800 ? 5 : 15;
    for (let j = -180; j < 180; j += spacing)
      strokePath((t) => unit([t * 180 - 90, j]), 120, "rgba(192,211,236,.18)", 0.66);
    for (let j = -90 + spacing; j < 90; j += spacing)
      strokePath((t) => unit([j, 360 * t - 180]), 240, "rgba(192,211,236,.18)", 0.66);
    if (star) {
      const [, u, v] = basis(sun);
      strokePath(
        (t) => u.map((a, i) => a * Math.cos(2 * Math.PI * t) + v[i] * Math.sin(2 * Math.PI * t)),
        361,
        "rgba(242,188,101,.72)",
        1.1,
      );
    }
    ctx.restore();
    if (radius < Math.max(w, h)) {
      ctx.beginPath();
      ctx.arc(cx, cy, radius, 0, 2 * Math.PI);
      ctx.strokeStyle = "#788599";
      ctx.lineWidth = 0.9;
      ctx.stroke();
    }
    staticBase = layer;
    lastKey = cacheKey;
  }
  g.drawImage(staticBase, 0, 0, w, h);
  return project;
}
function geoArc(g, project, a, b, col, width = 1.5, dash = []) {
  g.beginPath();
  for (let k = 0; k <= 96; k++) {
    const p = project(arc(a, b, k / 96));
    if (!k) g.moveTo(p.x, p.y);
    else g.lineTo(p.x, p.y);
  }
  g.lineWidth = width;
  g.strokeStyle = col;
  g.setLineDash(dash);
  g.stroke();
  g.setLineDash([]);
}
function placeName(g, s, x, y, align = "center", size = 12, col = colors.ink) {
  g.font = "550 " + size + "px Geist, sans-serif";
  g.textAlign = align;
  g.lineWidth = 3.5;
  g.strokeStyle = "rgba(17,20,28,.90)";
  g.strokeText(s, x, y);
  g.fillStyle = col;
  g.fillText(s, x, y);
}
function drawPath() {
  const surface = canvas("earth");
  if (!surface) return;
  const { w, h, g } = surface,
    rt = data.route[hunt.site],
    [tx, , rx] = rt.coordinates,
    mid = arc(tx, rx, 0.5);
  const nl = hunt.site === "netherlands";
  const latlon = nl ? [43, -35] : [39.5, -92.4];
  const scale = hunt.zoom;
  const radius =
    scale === 0
      ? Math.min(w * 0.465, h * 0.48)
      : scale === 1
        ? Math.min(w * (nl ? 0.87 : 2.22), h * (nl ? 1.46 : 4.1))
        : Math.min(w * (nl ? 2.12 : 5.2), h * (nl ? 2.6 : 6.2));
  const cx = w / 2,
    cy = h / 2;
  const center = scale === 2 ? rx : scale === 1 ? mid : latlon;
  const q = Math.floor(hunt.current / 4) * 4;
  const sun = scale === 2 ? data.sun[q + 2] : arc(data.sun[q + 1], data.sun[q + 2], 0.5);
  const project = sphere(surface, center, cx, cy, radius, sun, "match", scale);
  const sender = project(tx),
    recipient = project(rx);
  geoArc(g, project, tx, rx, colors.gold, 2.1);
  const n = nl ? "CHU" : "WWV",
    dest = nl ? "Netherlands" : "Ohio";
  for (const [pt, source] of [
    [sender, true],
    [recipient, false],
  ]) {
    const { x, y } = pt;
    if (x < -10 || x > w + 10 || y < 0 || y > h) continue;
    const color = source ? colors.gold : colors.blue;
    dot(g, x, y, 8.2, colors.dark, color, 1.3);
    dot(g, x, y, 3.8, color);
    const side = source ? -1 : 1;
    const tx = source ? clamp(x - 19, 15, w / 2 - 5) : clamp(x + 19, w / 2 + 5, w - 15);
    const ty = source ? clamp(y - 47, 22, h - 24) : clamp(y + 46, 22, h - 24);
    segment(g, x, y + side * 10, x, ty, colors.muted);
    segment(g, x, ty, tx, ty, colors.muted);
    const align = source ? (tx > 95 ? "right" : "left") : tx + 100 < w ? "left" : "right";
    const xx = tx + (align === "left" ? 4 : -4);
    placeName(g, source ? n : dest, xx, ty - 7, align, 13);
    placeName(
      g,
      source ? (nl ? "Ottawa" : "Colorado") : "Nodes " + rt.sites.join(" + "),
      xx,
      ty + 10,
      align,
      11.5,
      colors.muted,
    );
  }
  if (scale === 0 && nl) {
    const atl = project([30, -36]);
    placeName(g, "North Atlantic", atl.x, atl.y + 10, "center", 11, "#9caabd");
  }
  if (scale === 0 && !nl) {
    const ocean = project([28, -142]);
    placeName(g, "Pacific", ocean.x, ocean.y, "center", 11, "#9caabd");
  }
}
