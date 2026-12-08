"""Translate a fixed set of web controls to the pinned Probe Station UI."""
from math import isfinite
from pathlib import Path
from unittest.mock import patch

from probe_station.motion.hardware_map import THREE_SWITCH_INPUTS

from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QMessageBox, QSpinBox


class Controls:
    def __init__(self, window):
        self.window = window
        self.motion = m = window.motion_panel
        self.daq = d = window.measurement_panel
        self.buttons = {
            "motion": {
                "refresh_ports": m.refresh_ports_button, "connect": m.connect_button,
                "disconnect": m.disconnect_button, "read": m.refresh_commissioning_button,
                "unlock": m.unlock_button, "switch_test": m.input_test_settings_button,
                "apply_home": m.enable_homing_settings_button,
                "home_x": m.home_axis_buttons["x"], "home_y": m.home_axis_buttons["y"],
                "hold": m.hold_button, "cancel": m.cancel_button,
                "cancel_home": m.cancel_home_button,
            },
            "daq": {
                "connect_daq": d.daq_connect_button, "disconnect_daq": d.daq_disconnect_button,
                "refresh_channels": d.refresh_channels_button, "sweep": d.run_sweep_button,
                "stop_sweep": d.stop_sweep_button,
            },
        }
        for button in m._jog_buttons:
            key = f"{button.property('jog_axis')}{button.property('jog_direction'):+d}"
            self.buttons["motion"][key] = button
        self.fields = {
            "motion": {
                "port": ("Arduino USB 포트", m.port_combo),
                "arm": ("이동 경로를 확인했고 이동을 허용합니다", m.real_motion_arm),
                "direction": ("각 축 방향과 X1/X2 동행을 확인했습니다", m.home_direction_confirm),
                "switches": ("설치된 스위치를 시험했고 모두 해제했습니다", m.home_sensor_confirm),
                "clearance": ("시료·배선을 제거했고 HOME 경로가 비어 있습니다", m.home_clearance_confirm),
                "home_seek": ("HOME 탐색 속도 (mm/min)", m.home_seek_spin),
                "home_touch": ("HOME 재접촉 속도 (mm/min)", m.home_touch_spin),
                "feed": ("조그 속도 (mm/min)", m.feed_spin),
                "z_arm": ("Z+ 접근 간격을 현장에서 확인했습니다", m.z_guard),
                "z_step": ("Z 한 단계 (mm)", m.z_wheel_step),
            },
            "daq": {
                "terminals": ("단자 구성", d.terminal_mode),
                "ao": ("스윕 AO", d.ao_channel), "ai": ("전류 AI", d.ai_channel),
                "bias_ao": ("고정 바이어스 AO", d.fixed_bias_ao_channel),
                "bias": ("고정 바이어스 (V)", d.fixed_bias_voltage),
                "start": ("시작 (V)", d.sweep_start), "end": ("종료 (V)", d.sweep_stop),
                "step": ("간격 (V)", d.sweep_step), "direction_iv": ("스윕 방향", d.sweep_direction),
                "rate": ("샘플 속도 (Hz)", d.sample_rate),
                "samples": ("포인트당 샘플", d.sample_count),
                "settle": ("안정화 시간 (s)", d.source_settle),
                "repeats": ("포인트당 취득 횟수", d.point_repeats),
                "protection": ("외부 전류 보호와 DUT 배선을 확인했습니다", d.real_daq_arm),
            },
        }

    @property
    def mock(self):
        return self.window.motion.mode == "mock"

    def _field_state(self, name, label, widget):
        field = {"name": name, "label": label, "enabled": widget.isEnabled() and not widget.isHidden()}
        if isinstance(widget, QCheckBox):
            return field | {"kind": "check", "value": widget.isChecked()}
        if isinstance(widget, QComboBox):
            return field | {"kind": "choice", "value": widget.currentIndex(),
                            "options": [widget.itemText(i) for i in range(widget.count())]}
        return field | {"kind": "number", "value": widget.value(), "min": widget.minimum(),
                        "max": widget.maximum(), "step": 10 ** -widget.decimals()
                        if isinstance(widget, QDoubleSpinBox) else 1}

    def state(self):
        m, d, w = self.motion, self.daq, self.window
        fields = {group: [self._field_state(name, label, widget)
                          for name, (label, widget) in items.items()]
                  for group, items in self.fields.items()}
        fields["motion"].append({"name": "amount", "label": "XY 한 단계 (mm)", "kind": "number",
                                 "value": float(m.step_combo.currentText().split()[0]),
                                 "min": 0.001, "max": 10, "step": 0.001, "enabled": True})
        buttons = {group: {name: button.isEnabled() for name, button in items.items()}
                   for group, items in self.buttons.items()}
        buttons["motion"]["z+1"] = m.z_wheel_pad.isEnabled() and m.z_guard.isChecked()
        buttons["motion"]["z-1"] = m.z_wheel_pad.isEnabled()
        profile_ready = self.mock or w.motion.three_switch_inputs == THREE_SWITCH_INPUTS
        if not profile_ready:
            for name in ("arm", "direction", "switches", "clearance", "z_arm"):
                next(field for field in fields["motion"] if field["name"] == name)["enabled"] = False
            for name in ("unlock", "switch_test", "apply_home"):
                buttons["motion"][name] = False
        if d.busy or not profile_ready:
            for name in ("home_x", "home_y", "x+1", "x-1", "y+1", "y-1", "z+1", "z-1"):
                buttons["motion"][name] = False
        if w.motion.connected and self.motion_active:
            buttons["daq"]["sweep"] = False
            buttons["motion"]["disconnect"] = False
        return {
            "mock": self.mock, "motion_connected": w.motion.connected,
            "motion_state": w.motion.state.value, "daq_connected": w.daq.connected,
            "position": {axis: m.mpos_labels[axis].text() for axis in "xyz"},
            "work": {axis: m.wpos_labels[axis].text() for axis in "xyz"},
            "homed": sorted(w.motion.home_axes),
            "limits": sorted(w.motion.individual_limit_inputs)
                      if w.motion.individual_limit_inputs is not None else None,
            "fields": fields, "buttons": buttons,
            "measurement": d.state_value.text(), "progress": d.progress_value.text(),
            "detail": d.result_detail.text(), "points": d._iv_points[-2000:],
            "files": sorted(self.files()), "log": w.log.toPlainText().splitlines()[-18:],
        }

    @property
    def motion_active(self):
        return (self.window.motion.state.name in {"RUN", "JOG", "HOME", "HOLD"}
                or self.motion._home_calibration_active or self.window.motion.limit_escape_pending
                or (not self.mock and self.window.motion.real._pending_operation is not None))

    def files(self):
        paths = self.daq._last_sweep_files
        if not paths:
            return {}
        summary, raw = map(Path, paths)
        metadata = summary.with_name(summary.name.removesuffix("_summary.csv") + "_metadata.json")
        return {p.name: p for p in (summary, raw, metadata) if p.is_file()}

    def set_field(self, name, value):
        if name == "amount":
            if type(value) not in (int, float) or not 0.001 <= value <= 10:
                raise ValueError("XY 이동량은 0.001–10 mm 범위여야 합니다.")
            self.motion.step_combo.setEditText(f"{value:g} mm")
            return
        entry = next((fields[name] for fields in self.fields.values() if name in fields), None)
        if entry is None:
            raise ValueError("알 수 없는 입력입니다.")
        _, widget = entry
        if not any(field["enabled"] for group in self.state()["fields"].values()
                   for field in group if field["name"] == name):
            raise ValueError("현재 변경할 수 없는 입력입니다.")
        if isinstance(widget, QCheckBox) and type(value) is bool:
            widget.setChecked(value)
        elif isinstance(widget, QComboBox) and type(value) is int and 0 <= value < widget.count():
            widget.setCurrentIndex(value)
        elif (isinstance(widget, (QSpinBox, QDoubleSpinBox)) and type(value) in (float, int)
              and isfinite(value) and widget.minimum() <= value <= widget.maximum()):
            if isinstance(widget, QSpinBox) and type(value) is not int:
                raise ValueError("정수 값을 입력하세요.")
            widget.setValue(value)
        else:
            raise ValueError("입력 형식 또는 범위를 확인하세요.")

    def action(self, name, confirmed):
        m = self.motion
        enabled = self.state()["buttons"]
        if not any(group.get(name) for group in enabled.values()):
            raise ValueError("현재 사용할 수 없는 조작입니다. 연결 상태와 확인 항목을 확인하세요.")
        if name.startswith("home_"):
            if confirmed is not True:
                raise ValueError("HOME의 실제 이동을 확인하세요.")

            # The browser supplies the deliberate confirmation. Other Qt prompts fail closed.
            def confirm(parent, title, *_args):
                return (QMessageBox.StandardButton.Yes
                        if parent is m and title == "Start HOME calibration"
                        else QMessageBox.StandardButton.No)

            with patch.object(QMessageBox, "warning", side_effect=confirm):
                self.buttons["motion"][name].click()
        elif name in ("z+1", "z-1"):
            direction = 1 if name == "z+1" else -1
            try:
                m._jog("z", direction, m.z_wheel_step.value())
            finally:
                if direction > 0:
                    m.z_guard.setChecked(False)
        else:
            for group in self.buttons.values():
                if name in group:
                    group[name].click()
                    break

    def disarm(self):
        if self.motion_active:
            self.window.motion.abort_motion()
        self.motion.real_motion_arm.setChecked(False)
        self.motion.z_guard.setChecked(False)
        self.daq.real_daq_arm.setChecked(False)
        if self.daq.stop_sweep_button.isEnabled():
            self.daq.stop_sweep_button.click()
