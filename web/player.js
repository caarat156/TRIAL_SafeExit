// Pemutar simulasi: menggambar denah dan rekaman tiap detik di Canvas.
// Seluruh rekaman dihitung dulu oleh Python, jadi animasi tidak menunggu server.

const CELL_COLORS = {
  OPEN: "#ffffff", WALL: "#33474a", DOOR: "#e9c46a", STAIR: "#b9a6d3", EXIT: "#00754a",
};
const MARGIN = 1; // sel kosong di sekeliling gedung
const MAX_SCREEN_SHARE = 0.62; // bagian tinggi layar untuk denah
const MIN_CELL_PX = 7; // di ponsel denah digulir ke samping, tidak mengecil terus
const players = new WeakMap(); // satu pemutar per komponen, bertahan saat Streamlit rerun

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let player = players.get(parentElement);
  if (!player) {
    player = createPlayer(parentElement);
    players.set(parentElement, player);
  }
  player.pickFire = (cell) => setTriggerValue("fire", cell);
  player.update(data);
  return () => {
    player.destroy();
    players.delete(parentElement);
  };
}

function createPlayer(root) {
  const find = (selector) => root.querySelector(selector);
  const map = find(".map");
  const canvas = find("canvas");
  const button = find(".controls button");
  const floorBar = find(".floors");
  const slider = find("input");
  const speed = find("select");
  const smoothMotion = !matchMedia("(prefers-reduced-motion: reduce)").matches;

  let data = null;
  let floor = null; // lantai yang sedang ditampilkan
  let view = null; // bagian grid lantai itu yang berisi gedung
  let fireCell = ""; // titik api terakhir, untuk tahu kapan ia berpindah
  let time = 0; // indeks frame, boleh pecahan saat diputar
  let playing = false;
  let lastBurn = new Map();
  let previousIndex = -1;
  let previousFloor = null;
  let lastPaint = 0;
  let request = 0;

  const frames = () => data.frames;
  const lastIndex = () => Math.max(frames().length - 1, 0);

  function update(newData) {
    const isNewRun = !data || newData.run_id !== data.run_id;
    const isNewBuilding = !data || newData.building_id !== data.building_id;
    data = newData;
    if (isNewBuilding) buildFloorBar();
    // Titik api baru dari panel kiri langsung diperlihatkan lantainya.
    const newFireCell = data.fire_point.join();
    if (isNewBuilding || newFireCell !== fireCell) showFloor(data.fire_point[0]);
    fireCell = newFireCell;
    previousIndex = -1;
    if (isNewRun || isNewBuilding) {
      lastBurn = indexFire(frames());
      time = 0;
      slider.max = lastIndex();
      setPlaying(frames().length > 0);
    }
    button.disabled = slider.disabled = frames().length === 0;
    paint();
  }

  function buildFloorBar() {
    floorBar.replaceChildren(...data.floors.map(({ floor_id, name }) => {
      const item = document.createElement("button");
      item.type = "button";
      item.dataset.floor = floor_id;
      const title = document.createElement("span");
      title.textContent = name.replace(/^Lantai /, "").split(" ")[0];
      item.append(title, document.createElement("small"));
      item.onclick = () => {
        showFloor(floor_id);
        paint();
      };
      return item;
    }));
  }

  function showFloor(floorId) {
    floor = data.floors.find(({ floor_id }) => floor_id === floorId);
    view = findBuildingArea(floor.cells);
  }

  function setPlaying(value) {
    playing = value;
    button.textContent = playing ? "Jeda" : time >= lastIndex() && time > 0 ? "Putar ulang" : "Putar";
    cancelAnimationFrame(request);
    if (playing) {
      lastPaint = performance.now();
      request = requestAnimationFrame(advance);
    }
  }

  function advance(now) {
    time = Math.min(time + ((now - lastPaint) / 1000) * Number(speed.value), lastIndex());
    lastPaint = now;
    paint();
    if (time >= lastIndex()) setPlaying(false);
    else request = requestAnimationFrame(advance);
  }

  function paint() {
    if (!map.clientWidth || !data) return;
    // Lantai lebar mengikuti lebar halaman; lantai tinggi dibatasi agar tombol tetap terlihat.
    const maxHeight = Math.max(420, window.innerHeight * MAX_SCREEN_SHARE);
    const size = Math.max(Math.min(map.clientWidth / view.cols, maxHeight / view.rows), MIN_CELL_PX);
    const ratio = window.devicePixelRatio || 1;
    const width = size * view.cols;
    const height = size * view.rows;
    if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(ratio * size, 0, 0, ratio * size, -view.col * size * ratio, -view.row * size * ratio);
    ctx.clearRect(view.col, view.row, view.cols, view.rows);

    // Mulai di sini 1 satuan gambar = 1 sel, dengan x = kolom dan y = baris.
    const index = Math.floor(time);
    const frame = frames()[index];
    if (view.gap) {
      // Lewati hanya deretan VOID di antara sayap dan tangga luar. Koordinat
      // simulasi tetap utuh, termasuk titik api dan orang di bordes selatan.
      const { start, skip } = view.gap;
      for (const [row, end, offset] of [[view.row, start, 0], [start + 3, view.row + view.rows, skip]]) {
        ctx.save();
        ctx.beginPath();
        ctx.rect(view.col, row, view.cols, end - row);
        ctx.clip();
        ctx.translate(0, -offset);
        drawFloor(ctx, frame, index);
        ctx.restore();
      }
      ctx.font = "1.25px Barlow, sans-serif";
      ctx.fillStyle = "#465b5d";
      ctx.textAlign = "center";
      ctx.fillText(`⋯   ${skip} baris kosong disingkat   ⋯`, view.col + view.cols / 2, start + 1.9);
    } else {
      drawFloor(ctx, frame, index);
    }
    if (previousIndex !== index || previousFloor !== floor) {
      showStatus(frame);
      previousIndex = index;
      previousFloor = floor;
    }
  }

  function drawFloor(ctx, frame, index) {
    drawCells(ctx, floor.cells);
    if (frame) {
      const now = frame.floors[floor.floor_id];
      const next = smoothMotion ? frames()[index + 1]?.floors[floor.floor_id] : null;
      drawScars(ctx, lastBurn.get(floor.floor_id), index);
      drawSmoke(ctx, now.smoke);
      drawRoutes(ctx, now.routes);
      drawFlames(ctx, now.fire, smoothMotion ? time : index);
      drawPeople(ctx, now, next, time - index);
    }
    drawRoomLabels(ctx, floor.labels);
    if (data.fire_point[0] === floor.floor_id && (!frame || index === 0)) drawFireMarker(ctx, data.fire_point);
  }

  function showStatus(frame) {
    find(".clock").textContent = `Detik ${frame ? frame.tick : 0}`;
    find(".count").textContent = frame ? `${data.occupants - frame.inside} dari ${data.occupants} orang sudah keluar` : "";
    find(".stairs").textContent = frame?.on_stairs ? `${frame.on_stairs} orang di dalam tangga` : "";
    const selected = frame?.floors[floor.floor_id];
    find(".current-floor").textContent = floor.name + (selected ? ` · ${selected.people.length} orang` : "");
    const ignition = data.floors.find((f) => f.floor_id === data.fire_point[0]);
    find(".fire-floor").textContent = `Titik api di ${ignition.name}`;
    find(".fire-count").textContent = selected ? `${selected.fire.length} sel api aktif di lantai ini` : "";
    for (const [i, item] of Array.from(floorBar.children).entries()) {
      const { name, floor_id } = data.floors[i];
      const count = frame?.floors[floor_id].people.length;
      const label = frame ? `${name}, ${count} orang` : name;
      item.lastElementChild.textContent = count ?? "";
      item.dataset.ignition = floor_id === ignition.floor_id;
      item.title = label;
      item.setAttribute("aria-label", label);
      item.setAttribute("aria-pressed", floor_id === floor.floor_id);
    }
    slider.value = Math.floor(time);
  }

  function cellAt(event) {
    const box = canvas.getBoundingClientRect();
    const size = box.width / view.cols;
    let row = Math.floor((event.clientY - box.top) / size) + view.row;
    if (view.gap && row >= view.gap.start + 3) row += view.gap.skip;
    const col = Math.floor((event.clientX - box.left) / size) + view.col;
    const type = floor.cells[row]?.[col];
    return type && type !== "VOID" ? { row, col, type } : null;
  }

  canvas.onpointermove = (event) => {
    const cell = cellAt(event);
    if (!cell) return (find(".readout").textContent = "");
    const room = floor.rooms[floor.room_id[cell.row][cell.col]] ?? "";
    const place = cell.type === "WALL" ? "Dinding" : `${room}. Klik untuk menaruh titik api`;
    find(".readout").textContent = `${place} (baris ${cell.row}, kolom ${cell.col})`;
  };
  canvas.onpointerleave = () => (find(".readout").textContent = "");
  canvas.onclick = (event) => {
    const cell = cellAt(event);
    if (cell && cell.type !== "WALL") player.pickFire({ floor_id: floor.floor_id, row: cell.row, col: cell.col });
  };
  button.onclick = () => {
    if (!playing && time >= lastIndex()) time = 0;
    setPlaying(!playing);
  };
  slider.oninput = () => {
    time = Number(slider.value);
    setPlaying(false);
    paint();
  };

  const resizeObserver = new ResizeObserver(paint);
  resizeObserver.observe(map);
  document.fonts.ready.then(paint);

  const player = {
    update,
    pickFire: () => {},
    destroy() {
      cancelAnimationFrame(request);
      resizeObserver.disconnect();
    },
  };
  return player;
}

function findBuildingArea(cells) {
  let top = Infinity, left = Infinity, bottom = 0, right = 0;
  cells.forEach((line, r) => line.forEach((type, c) => {
    if (type === "VOID") return;
    top = Math.min(top, r);
    bottom = Math.max(bottom, r);
    left = Math.min(left, c);
    right = Math.max(right, c);
  }));
  let gap = null;
  let last = top;
  for (let row = top + 1; row <= bottom; row++) {
    if (cells[row].every((cell) => cell === "VOID")) continue;
    if (row - last > 12) gap = { start: last + 1, skip: row - last - 4 };
    last = row;
  }
  return {
    row: top - MARGIN, col: left - MARGIN, gap,
    rows: bottom - top + 1 + 2 * MARGIN - (gap?.skip ?? 0), cols: right - left + 1 + 2 * MARGIN,
  };
}

function drawCells(ctx, cells) {
  cells.forEach((line, r) => line.forEach((type, c) => {
    if (type === "VOID") return;
    ctx.fillStyle = CELL_COLORS[type];
    ctx.fillRect(c, r, 1.03, 1.03); // sedikit lebih besar agar tidak ada garis celah
  }));
}

// Setiap sel hanya bisa terbakar sekali. Waktu terakhir disimpan agar slider
// bisa mundur tanpa menggambar bekas api yang belum terjadi.
function indexFire(frames) {
  const byFloor = new Map();
  frames.forEach(({ floors }, index) => {
    for (const [id, view] of Object.entries(floors)) {
      if (!view.fire.length) continue;
      if (!byFloor.has(id)) byFloor.set(id, new Map());
      const cells = byFloor.get(id);
      for (const [r, c] of view.fire) cells.set(r + "," + c, { r, c, index });
    }
  });
  return byFloor;
}

function drawScars(ctx, cells, index) {
  if (!cells) return;
  ctx.fillStyle = "rgba(134, 83, 45, 0.45)";
  for (const cell of cells.values()) {
    if (cell.index < index) ctx.fillRect(cell.c, cell.r, 1, 1);
  }
}

// Batasi tekstur ke sel simulasi, termasuk saat berdampingan dengan dinding.
function clipCells(ctx, cells, color) {
  ctx.beginPath();
  for (const [r, c] of cells) ctx.rect(c, r, 1, 1);
  ctx.fillStyle = color;
  ctx.fill();
  ctx.clip();
}

function drawSmoke(ctx, cells) {
  if (!cells.length) return;
  ctx.save();
  clipCells(ctx, cells, "rgba(80, 91, 95, 0.32)");
  ctx.fillStyle = "rgba(58, 70, 75, 0.11)";
  for (const [r, c] of cells) {
    const phase = Math.sin(r * 17 + c * 41) * 57;
    ctx.beginPath();
    ctx.arc(c + 0.5 + 0.4 * Math.sin(phase), r + 0.5, 0.55 + 0.38 * Math.cos(phase), 0, 2 * Math.PI);
    ctx.fill();
  }
  ctx.restore();
}

function drawFlames(ctx, cells, time) {
  if (!cells.length) return;
  ctx.save();
  clipCells(ctx, cells, "#ce321c");
  // Fase animasi tiap sel tetap sehingga hasil saat slider digeser bisa diulang.
  for (const [r, c] of cells) {
    const phase = Math.sin(r * 13 + c * 47) * 97;
    const lean = 0.22 * Math.sin(time * 1.7 + phase);
    const heat = Math.sin(phase * 1.4 + time * 1.2);
    const x = c + 0.5 + Math.cos(phase) * 0.3;
    const y = r + 0.8 + Math.sin(phase) * 0.3;
    const height = 0.87 + heat * 0.39;
    ctx.fillStyle = "rgba(255, 110, 16, 0.49)";
    ctx.beginPath();
    ctx.ellipse(x, y - 0.25, 0.68 + lean, height, lean, 0, 2 * Math.PI);
    ctx.fill();
    if (heat < 0.05 && cells.length > 5) continue;
    ctx.fillStyle = "#ff9c25";
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.bezierCurveTo(x - 0.70, y, x - 0.23, y - 0.48, x + lean, y - height);
    ctx.bezierCurveTo(x + 0.18, y - 0.39, x + 0.72, y - 0.16, x, y);
    ctx.fill();
    ctx.fillStyle = "#ffe485";
    ctx.beginPath();
    ctx.arc(x, y - 0.23, 0.12 + 0.08 * heat, 0, 2 * Math.PI);
    ctx.fill();
  }
  ctx.restore();
}

function drawRoutes(ctx, routes) {
  ctx.strokeStyle = "#5fb894";
  ctx.lineCap = "round";
  for (const [r1, c1, r2, c2, count] of routes) {
    ctx.lineWidth = Math.min(0.12 + 0.1 * Math.sqrt(count), 0.95);
    ctx.beginPath();
    ctx.moveTo(c1 + 0.5, r1 + 0.5);
    ctx.lineTo(c2 + 0.5, r2 + 0.5);
    ctx.stroke();
  }
}

function drawPeople(ctx, frame, nextFrame, progress) {
  const next = new Map((nextFrame?.people ?? []).map(([id, r, c]) => [id, [r, c]]));
  ctx.fillStyle = "#1b4f9c";
  for (const [id, r, c] of frame.people) {
    const [nextRow, nextCol] = next.get(id) ?? [r, c];
    ctx.beginPath();
    ctx.arc(c + 0.5 + (nextCol - c) * progress, r + 0.5 + (nextRow - r) * progress, 0.38, 0, 2 * Math.PI);
    ctx.fill();
  }
}

function drawRoomLabels(ctx, labels) {
  ctx.font = "600 1.5px Barlow, sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.lineWidth = 0.4;
  ctx.strokeStyle = "rgba(255, 255, 255, 0.85)";
  ctx.fillStyle = "#17292b";
  for (const [text, r, c, width] of labels) {
    ctx.strokeText(text, c + 0.5, r + 0.5, width);
    ctx.fillText(text, c + 0.5, r + 0.5, width);
  }
}

function drawFireMarker(ctx, [, r, c]) {
  ctx.strokeStyle = "#d6361f";
  ctx.lineWidth = 0.3;
  ctx.beginPath();
  ctx.arc(c + 0.5, r + 0.5, 1.1, 0, 2 * Math.PI);
  ctx.stroke();
}
