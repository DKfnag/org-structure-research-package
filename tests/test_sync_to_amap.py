"""sync_to_amap 测试 —— 高德 amap-gui CLI 桥接器。

call_amap 用依赖注入的 runner 测（跨平台，不依赖真 amap-gui 已 start、
也不踩 Windows .bat 的 subprocess 坑）；build_route_args / compute_center /
build_wia_csv 是纯函数直接测；另有一个 subprocess 独立运行测试仿现有惯例。
"""
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.sync_to_amap import (
    call_amap, build_route_args, compute_center, build_wia_csv, WAYPOINTS_MAX,
)


# --- call_amap（注入 runner）-------------------------------------------------
class _FakeResult:
    def __init__(self, stdout="", returncode=0, stderr=""):
        self.stdout = stdout
        self.returncode = returncode
        self.stderr = stderr


def test_call_amap_parses_json_and_forwards_args():
    captured = {}

    def fake_runner(cmd, **kw):
        captured["cmd"] = cmd
        captured["kw"] = kw
        return _FakeResult('{"success": true, "data": {"x": 1}}')

    out = call_amap("fake-amap-cli", ["route", "--from", "A"], runner=fake_runner)
    assert out == {"success": True, "data": {"x": 1}}
    assert captured["cmd"] == ["fake-amap-cli", "route", "--from", "A"]
    assert captured["kw"]["capture_output"] is True
    assert captured["kw"]["text"] is True
    assert captured["kw"]["encoding"] == "utf-8"


def test_call_amap_raises_on_nonzero_exit():
    def fake_runner(cmd, **kw):
        return _FakeResult("", returncode=1, stderr="boom")

    with pytest.raises(RuntimeError, match="boom"):
        call_amap("fake-amap-cli", ["x"], runner=fake_runner)


def test_call_amap_raises_on_invalid_json():
    def fake_runner(cmd, **kw):
        return _FakeResult("not json")

    with pytest.raises(RuntimeError):
        call_amap("fake-amap-cli", ["x"], runner=fake_runner)


# --- build_route_args（waypoints + 拼接 + 16 上限）---------------------------
def _client(name, lng, lat):
    return {"name": name, "location": {"lng": lng, "lat": lat}}


def test_build_route_args_with_start_uses_place_names_comma_separated():
    """waypoints 用客户名（地名）+ 逗号分隔；from/to 仍用坐标（精确）。

    amap-gui --waypoints 实测只支持地名 POI 搜索，不支持坐标。
    """
    route_plan = {"ordered_clients": [_client("A", 120.0, 30.0),
                                      _client("B", 120.1, 30.0),
                                      _client("C", 120.2, 30.0)]}
    args = build_route_args(route_plan,
                            start={"name": "公司", "location": {"lng": 119.9, "lat": 30.0}})
    assert args[0] == "route"
    assert "--type" in args and args[args.index("--type") + 1] == "driving"
    assert "--from" in args and "119.9" in args[args.index("--from") + 1]   # from 用坐标
    assert "--to" in args and "120.2" in args[args.index("--to") + 1]       # to 用坐标
    # waypoints 用客户名（地名），逗号分隔
    wp = args[args.index("--waypoints") + 1]
    assert wp == "A,B"


def test_build_route_args_strips_paren_suffix_from_waypoint_name():
    """客户名 '(杭州)' 这类括号后缀要去掉，避免干扰 POI 搜索。"""
    route_plan = {"ordered_clients": [
        {"name": "双环传动(杭州)", "location": {"lng": 120.15, "lat": 30.28}},
        {"name": "汇川技术（苏州）", "location": {"lng": 120.72, "lat": 31.32}},
    ]}
    args = build_route_args(route_plan)
    # 只 2 客户：from=A, to=B，无 waypoints
    assert "--waypoints" not in args
    # 验证 _wp_term 去括号（通过 3 客户场景）
    route_plan3 = {"ordered_clients": [
        {"name": "双环传动(杭州)", "location": {"lng": 120.1, "lat": 30.0}},
        {"name": "汇川技术（苏州）", "location": {"lng": 120.2, "lat": 30.0}},
        {"name": "黑湖科技(上海)", "location": {"lng": 120.3, "lat": 30.0}},
    ]}
    wp = build_route_args(route_plan3)[build_route_args(route_plan3).index("--waypoints") + 1]
    assert wp == "汇川技术"  # middle 只有汇川（from=双环, to=黑湖）


def test_build_route_args_without_start_uses_first_client_as_from():
    route_plan = {"ordered_clients": [_client("A", 120.0, 30.0),
                                      _client("B", 120.1, 30.0)]}
    args = build_route_args(route_plan)
    # 无 start：clients[0]=A 作 from，clients[1]=B 作 to，无 waypoints
    assert "--from" in args and "120.0" in args[args.index("--from") + 1]
    assert "--to" in args and "120.1" in args[args.index("--to") + 1]
    assert "--waypoints" not in args


def test_build_route_args_caps_waypoints_at_max():
    """amap-gui waypoints 上限 16，超出截断（防御性，实际拜访一天不超 17 客户）。"""
    clients = [_client(f"c{i}", 120.0 + i * 0.01, 30.0) for i in range(WAYPOINTS_MAX + 5)]
    route_plan = {"ordered_clients": clients}
    args = build_route_args(route_plan)
    wp = args[args.index("--waypoints") + 1]
    assert wp.count(",") == WAYPOINTS_MAX - 1, f"逗号分隔，截断后应正好 {WAYPOINTS_MAX} 个点"


# --- compute_center（几何中心，简单平均）-------------------------------------
def test_compute_center_is_centroid():
    locs = [{"lng": 0, "lat": 0}, {"lng": 10, "lat": 0},
            {"lng": 0, "lat": 10}, {"lng": 10, "lat": 10}]
    cx, cy = compute_center(locs)
    assert cx == pytest.approx(5.0)
    assert cy == pytest.approx(5.0)


def test_compute_center_single_point():
    cx, cy = compute_center([{"lng": 120.1, "lat": 30.2}])
    assert cx == 120.1 and cy == 30.2


def test_compute_center_empty_returns_none():
    assert compute_center([]) is None


# --- build_wia_csv（骨架，字段以 wia.amap.com 模板为准，阶段0确认后对齐）-----
def test_build_wia_csv_has_header_and_one_row_per_client():
    clients = [
        {"name": "客户A", "location": {"lng": 120.0, "lat": 30.0}, "address": "杭州A路"},
        {"name": "客户B", "location": {"lng": 121.0, "lat": 31.0}},
    ]
    csv_text = build_wia_csv(clients)
    lines = [ln for ln in csv_text.strip().split("\n") if ln.strip()]
    assert len(lines) == 1 + len(clients), "表头 + 每客户一行"
    assert "客户A" in lines[1]
    assert "客户B" in lines[2]


def test_build_wia_csv_includes_coordinates():
    clients = [{"name": "X", "location": {"lng": 120.5, "lat": 30.5}}]
    csv_text = build_wia_csv(clients)
    assert "120.5" in csv_text and "30.5" in csv_text


def test_build_wia_csv_uses_official_wia_columns():
    """字段对齐 wia.amap.com 官方模板 9 列。"""
    from scripts.sync_to_amap import WIA_COLUMNS
    csv_text = build_wia_csv([{"name": "X", "location": {"lng": 1, "lat": 2}, "address": "a"}])
    header = csv_text.strip().split("\n")[0]
    assert header.split(",") == WIA_COLUMNS
    assert WIA_COLUMNS[0] == "名称" and WIA_COLUMNS[1] == "*经度"


def test_wia_csv_open_flag_launches_browser(tmp_path, monkeypatch):
    """--open 生成 CSV 后自动开浏览器到 wia.amap.com。"""
    import scripts.sync_to_amap as m
    opened = []
    monkeypatch.setattr(m.webbrowser, "open", lambda url: opened.append(url))
    clients_json = tmp_path / "c.json"
    clients_json.write_text(
        '{"clients":[{"name":"X","location":{"lng":1,"lat":2},"address":"a"}]}',
        encoding="utf-8")
    out = tmp_path / "out.csv"
    rc = m.main(["--input", str(clients_json), "--mode", "wia-csv",
                 "--output", str(out), "--open"])
    assert rc == 0
    assert opened and "wia.amap.com" in opened[0]
    assert out.exists()


def test_wia_csv_without_open_does_not_launch_browser(tmp_path, monkeypatch):
    """不带 --open 不开浏览器。"""
    import scripts.sync_to_amap as m
    opened = []
    monkeypatch.setattr(m.webbrowser, "open", lambda url: opened.append(url))
    clients_json = tmp_path / "c.json"
    clients_json.write_text('{"clients":[{"name":"X","location":{"lng":1,"lat":2}}]}', encoding="utf-8")
    out = tmp_path / "out.csv"
    m.main(["--input", str(clients_json), "--mode", "wia-csv", "--output", str(out)])
    assert not opened


# --- 独立运行（subprocess，仿 test_render_battlecard 惯例）--------------------
def test_script_runs_standalone_via_command_line():
    root = Path(__file__).resolve().parent.parent
    r = subprocess.run(
        [sys.executable, str(root / "scripts" / "sync_to_amap.py"), "--help"],
        capture_output=True, text=True, cwd=str(root), encoding="utf-8")
    assert r.returncode == 0, f"命令行直接运行失败: {r.stderr}"
    assert "mode" in r.stdout
