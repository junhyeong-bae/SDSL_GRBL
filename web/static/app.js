"use strict";

const byId = id => document.getElementById(id);
const labels = {
  refresh_ports: "포트 새로고침", connect: "GRBL 연결", disconnect: "GRBL 해제",
  read: "펌웨어 / 설정 읽기", unlock: "잠금 해제", switch_test: "스위치 테스트 설정",
  apply_home: "HOME 설정 적용", home_x: "X HOME", home_y: "Y HOME",
  hold: "Feed Hold", cancel: "조그 정지", cancel_home: "HOME 정지",
  "x-1": "X−", "x+1": "X+", "y-1": "Y−", "y+1": "Y+", "z-1": "Z−", "z+1": "Z+",
  connect_daq: "NI-DAQ 연결", disconnect_daq: "NI-DAQ 해제",
  refresh_channels: "채널 새로고침", sweep: "I–V 스윕 시작", stop_sweep: "현재 포인트 후 정지"
};
const confirmations = {
  home_x: "X축이 HOME 방향으로 움직입니다. 현장에서 안전한 이동 경로를 확인했습니까?",
  home_y: "Y축이 HOME 방향으로 움직입니다. 현장에서 안전한 이동 경로를 확인했습니까?",
  z_arm: "Z+는 프로브에 접근합니다. 현장에서 간격을 확인했습니까?",
  sweep: "선택한 채널에 전압을 인가합니다. 배선과 전류 보호를 확인했습니까?"
};
const fields = new Map();
const buttons = new Map();
let token = "";
let active = Promise.resolve();
let pending = 0;

function message(value) {
  byId("message").textContent = value;
  byId("message").hidden = !value;
}

async function request(path, payload) {
  const headers = {Authorization: `Bearer ${token}`};
  if (payload) headers["Content-Type"] = "application/json";
  const result = await fetch(path, {
    method: payload ? "POST" : "GET",
    headers,
    body: payload ? JSON.stringify(payload) : undefined,
    signal: AbortSignal.timeout(6500)
  });
  if (!result.ok) throw Error((await result.json()).error);
  return path.startsWith("/api/files/") ? result.blob() : result.json();
}

function update(path, payload) {
  if (!token || (!payload && pending)) return active;
  if (payload && path === "/api/action") {
    for (const button of buttons.values()) button.disabled = true;
  }
  pending += 1;
  active = active.then(() => performUpdate(path, payload));
  return active;
}

async function performUpdate(path, payload) {
  try {
    render(await request(path, payload));
    if (payload) message("");
  } catch (error) {
    byId("connection").textContent = "요청 실패";
    for (const button of buttons.values()) button.disabled = true;
    message(error.message);
  } finally {
    pending -= 1;
  }
}

function draw(points) {
  const canvas = byId("chart");
  const context = canvas.getContext("2d");
  const {width, height} = canvas;
  context.clearRect(0, 0, width, height);
  context.fillStyle = "#acd1d4";
  context.font = "15px system-ui";
  context.fillText("I (A)", 12, 21);
  context.fillText("명령 전압 (V)", width - 104, height - 12);
  if (!points.length) return;
  const xs = points.map(point => point[0]);
  const ys = points.map(point => point[1]);
  const left = Math.min(...xs), right = Math.max(...xs);
  const bottom = Math.min(...ys), top = Math.max(...ys);
  const coordinate = (value, low, high) => high === low ? .5 : (value - low) / (high - low);
  context.fillText(top.toExponential(2), 12, 45);
  context.fillText(bottom.toExponential(2), 12, height - 47);
  context.fillText(left.toPrecision(3), 100, height - 12);
  context.fillText(right.toPrecision(3), width - 75, height - 33);
  context.strokeStyle = "#48646c";
  context.strokeRect(100, 38, width - 128, height - 84);
  context.beginPath();
  points.forEach(([voltage, current], index) => {
    const x = 100 + coordinate(voltage, left, right) * (width - 128);
    const y = height - 46 - coordinate(current, bottom, top) * (height - 84);
    if (index) context.lineTo(x, y); else context.moveTo(x, y);
    if (points.length === 1) { context.moveTo(x + 3, y); context.arc(x, y, 3, 0, Math.PI * 2); }
  });
  context.strokeStyle = "#81edce";
  context.lineWidth = 2;
  context.stroke();
}

function renderField(group, field) {
  let input = fields.get(field.name);
  if (!input) {
    const label = document.createElement("label");
    label.append(field.label);
    input = document.createElement(field.kind === "choice" ? "select" : "input");
    if (field.kind === "check") {
      input.type = "checkbox";
      label.className = "check";
      label.prepend(input);
    } else {
      if (field.kind === "number") input.type = "number";
      label.append(input);
    }
    input.addEventListener("change", () => {
      const value = field.kind === "check" ? input.checked : Number(input.value);
      if (field.kind === "number" && (!input.value || !input.checkValidity())) {
        message("입력 범위를 확인하세요.");
        return;
      }
      if (value === true && confirmations[field.name] && !confirm(confirmations[field.name])) {
        input.checked = false;
        return;
      }
      update("/api/field", {name: field.name, value});
    });
    byId(`${group}-fields`).append(label);
    fields.set(field.name, input);
  }
  input.disabled = !field.enabled;
  if (field.kind === "choice" && JSON.stringify(field.options) !== input.dataset.options) {
    input.replaceChildren(...field.options.map((name, i) => new Option(name, i)));
    input.dataset.options = JSON.stringify(field.options);
  }
  if (document.activeElement !== input || pending <= 1) {
    if (field.kind === "check") input.checked = field.value;
    else if (field.kind === "choice" || document.activeElement !== input) input.value = field.value;
  }
  if (field.kind === "number") {
    input.min = field.min;
    input.max = field.max;
    input.step = field.step;
  }
}

function render(state) {
  byId("login").hidden = true;
  byId("console").hidden = false;
  byId("connection").textContent = state.mock ? "모의 장비" : "실장비 LAN";
  byId("motion-status").textContent = state.motion_connected ? state.motion_state : "연결 해제";
  byId("daq-status").textContent = state.daq_connected ? "연결됨" : "연결 해제";
  const limits = state.limits === null ? "미확인" : state.limits.join(", ") || "해제";
  byId("references").textContent = `${state.homed.join(", ").toUpperCase() || "미설정"} / ${limits}`;
  byId("measurement").textContent = `${state.measurement} · ${state.progress}`;
  byId("detail").textContent = state.detail;
  byId("log").textContent = state.log.join("\n");
  for (const [row, position] of [["machine", state.position], ["work", state.work]]) {
    [...byId(row).querySelectorAll("td")].forEach((cell, i) => { cell.textContent = position["xyz"[i]]; });
  }
  for (const [group, list] of Object.entries(state.fields)) list.forEach(field => renderField(group, field));
  for (const [group, items] of Object.entries(state.buttons)) {
    for (const [name, enabled] of Object.entries(items)) {
      let button = buttons.get(name);
      if (!button) {
        button = document.createElement("button");
        button.type = "button";
        button.textContent = labels[name] || name;
        if (confirmations[name] || name.includes("stop") || name.includes("cancel")) button.dataset.critical = "";
        button.addEventListener("click", () => {
          if (!confirmations[name] || confirm(confirmations[name])) {
            update("/api/action", {name, confirmed: Boolean(confirmations[name])});
          }
        });
        byId(`${group}-actions`).append(button);
        buttons.set(name, button);
      }
      button.disabled = !enabled;
    }
  }
  if (JSON.stringify(state.files) !== byId("files").dataset.files) {
    byId("files").dataset.files = JSON.stringify(state.files);
    byId("files").replaceChildren(...state.files.map(name => {
      const button = document.createElement("button");
      button.textContent = name.endsWith("_summary.csv") ? "요약 CSV" :
        name.endsWith("_raw.csv") ? "원본 CSV" : "측정 설정 JSON";
      button.addEventListener("click", async () => {
        try {
          const link = document.createElement("a");
          link.href = URL.createObjectURL(await request(`/api/files/${encodeURIComponent(name)}`));
          link.download = name;
          link.click();
          setTimeout(() => URL.revokeObjectURL(link.href), 1000);
        } catch (error) { message(error.message); }
      });
      return button;
    }));
  }
  draw(state.points);
}

byId("login").addEventListener("submit", async event => {
  event.preventDefault();
  token = byId("key").value.trim();
  byId("key").value = "";
  await update("/api/state");
  if (byId("login").hidden) message("");
  else token = "";
});
byId("logout").addEventListener("click", async () => {
  await update("/api/disarm", {});
  location.reload();
});
setInterval(() => update("/api/state"), 1000);
