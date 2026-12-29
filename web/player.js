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
    if (isNewRun) {
      time = 0;
      slider.max = lastIndex();
      setPlaying(frames().length > 0);
    }
    button.disabled = slider.disabled = frames().length === 0;
    paint();
  }

  function buildFloorBar() {
    floorBar.replaceChildren(...data.floors.map(({ floor_id }) => {
      const item = document.createElement("button");
      item.type = "button";
      item.dataset.floor = floor_id;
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
    drawCells(ctx, floor.cells);
    const index = Math.floor(time);
    const frame = frames()[index];
    if (frame) {
      const now = frame.floors[floor.floor_id];
      const next = smoothMotion ? frames()[index + 1]?.floors[floor.floor_id] : null;
      fillCells(ctx, now.smoke, "rgba(90, 99, 102, 0.45)");
      drawRoutes(ctx, now.routes);
      fillCells(ctx, now.fire, "#d6361f");
      drawPeople(ctx, now, next, time - index);
    }
    drawRoomLabels(ctx, floor.labels);
    if (data.fire_point[0] === floor.floor_id) drawFireMarker(ctx, data.fire_point);
    showStatus(frame);
  }

  function showStatus(frame) {
    find(".clock").textContent = `Detik ${frame ? frame.tick : 0}`;
    find(".count").textContent = frame ? `${data.occupants - frame.inside} dari ${data.occupants} orang sudah keluar` : "";
    find(".stairs").textContent = frame?.on_stairs ? `${frame.on_stairs} orang di dalam tangga` : "";
    for (const item of floorBar.children) {
      const { name } = data.floors.find(({ floor_id }) => floor_id === item.dataset.floor);
      const people = frame ? `: ${frame.floors[item.dataset.floor].people.length} orang` : "";
      item.textContent = name + people;
      item.setAttribute("aria-pressed", item.dataset.floor === floor.floor_id);
    }
    slider.value = Math.floor(time);
  }

  function cellAt(event) {
    const box = canvas.getBoundingClientRect();
    const size = box.width / view.cols;
    const row = Math.floor((event.clientY - box.top) / size) + view.row;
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
  return {
    row: top - MARGIN, col: left - MARGIN,
    rows: bottom - top + 1 + 2 * MARGIN, cols: right - left + 1 + 2 * MARGIN,
  };
}

function drawCells(ctx, cells) {
  cells.forEach((line, r) => line.forEach((type, c) => {
    if (type === "VOID") return;
    ctx.fillStyle = CELL_COLORS[type];
    ctx.fillRect(c, r, 1.03, 1.03); // sedikit lebih besar agar tidak ada garis celah
  }));
}

function fillCells(ctx, cells, color) {
  ctx.fillStyle = color;
  for (const [r, c] of cells) ctx.fillRect(c, r, 1.03, 1.03);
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
  for (const [text, r, c] of labels) {
    ctx.strokeText(text, c + 0.5, r + 0.5);
    ctx.fillText(text, c + 0.5, r + 0.5);
  }
}

function drawFireMarker(ctx, [, r, c]) {
  ctx.strokeStyle = "#d6361f";
  ctx.lineWidth = 0.3;
  ctx.beginPath();
  ctx.arc(c + 0.5, r + 0.5, 1.1, 0, 2 * Math.PI);
  ctx.stroke();
}
