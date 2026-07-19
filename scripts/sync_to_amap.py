"""高德地图 amap-gui CLI 桥接器。

输入：plan_route 产出的 route_plan.json（route 模式），或 Case/客户列表（markers / wia-csv）。
输出：调本地 amap-gui CLI 在地图容器画驾车路线 / 聚焦显示客户分布，
      或生成 WIA 批量导入 CSV（手机端外勤用）。

为什么脚本化：subprocess 调本地工具是机械活，LLM 每次拼命令不一致、易漏参数
（waypoints 用 + 分隔、最多 16、仅 driving 这些坑）。脚本固化调用契约、可 diff、可复跑。
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import List, Optional, Tuple

WAYPOINTS_MAX = 16  # amap-gui route --waypoints 上限（仅 driving）


# --- CLI 调用封装 ------------------------------------------------------------
def call_amap(amap_cli: str, args: List[str], runner=subprocess.run) -> dict:
    """调 amap-gui CLI，解析 JSON 返回。shutil.which 让 'amap-gui' 在 Windows
    自动解析到 amap-gui.cmd（subprocess 默认不查 .cmd 扩展名）。runner 可注入便于测试。"""
    resolved = shutil.which(amap_cli) or amap_cli
    result = runner([resolved, *args], capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(
            f"amap-gui 调用失败 (exit {result.returncode}): {result.stderr}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"amap-gui 返回非 JSON: {result.stdout[:200]}") from e


# --- 纯函数：参数构造 / 几何 / CSV -------------------------------------------
def _fmt_loc(loc: dict) -> str:
    return f"{loc['lng']},{loc['lat']}"


def _wp_term(c: dict) -> str:
    """waypoints 搜索词。

    amap-gui --waypoints 实测只支持「地名/POI 关键词 + 逗号分隔」，不支持坐标
    （传坐标会被当搜索词模糊匹配到无关 POI）。优先用公司名（去括号后缀），
    回退地址。
    """
    name = re.sub(r"[（(].*?[)）]", "", c.get("name", "")).strip()
    if name:
        return name
    return (c.get("address") or "").strip()


def build_route_args(route_plan: dict, start: Optional[dict] = None) -> List[str]:
    """把 route_plan 转成 amap-gui route 命令参数列表。

    from = start（或 clients[0]），to = 最后一个客户，waypoints = 中间客户
    （用 + 分隔，最多 16 个，超出截断——实际一天拜访不超 17 客户）。
    """
    clients = route_plan["ordered_clients"]
    args = ["route", "--type", "driving"]
    if start is not None:
        args += ["--from", _fmt_loc(start["location"]),
                 "--from-name", start.get("name", "起点")]
        body = clients
    elif clients:
        args += ["--from", _fmt_loc(clients[0]["location"]),
                 "--from-name", clients[0].get("name", "起点")]
        body = clients[1:]
    else:
        return args
    if not body:
        return args
    *middle, last = body
    middle = middle[:WAYPOINTS_MAX]              # 防御性截断
    args += ["--to", _fmt_loc(last["location"]),
             "--to-name", last.get("name", "终点")]
    if middle:
        args += ["--waypoints", ",".join(_wp_term(c) for c in middle)]
    return args


def compute_center(locs: List[dict]) -> Optional[Tuple[float, float]]:
    """几何中心（经纬度简单平均）。locs 为 [{lng, lat}, ...]，空返回 None。"""
    if not locs:
        return None
    n = len(locs)
    return sum(l["lng"] for l in locs) / n, sum(l["lat"] for l in locs) / n


WIA_IMPORT_URL = "https://wia.amap.com"  # 登录后点「批量导入」上传 CSV


def _open_wia_import() -> None:
    """开浏览器到 WIA 批量导入页（--open 时调）。无头环境开不了不致命。"""
    try:
        webbrowser.open(WIA_IMPORT_URL)
    except Exception:
        pass


WIA_COLUMNS = ["名称", "*经度", "*纬度", "*地址", "颜色", "图标(外轮廓)",
               "图标(填充物)", "描述", "文件夹"]


def build_wia_csv(clients: List[dict]) -> str:
    """生成高德地图小程序(WIA)批量导入 CSV。

    字段对齐 wia.amap.com 官方模板（9 列）：名称/经度/纬度/地址 为核心，
    颜色/图标/描述/文件夹 可选（client dict 的 color/description/folder 可选填）。
    """
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(WIA_COLUMNS)
    for c in clients:
        loc = c.get("location") or {}
        writer.writerow([
            c.get("name", ""),
            loc.get("lng", ""),
            loc.get("lat", ""),
            c.get("address", ""),
            c.get("color", ""),
            "",                              # 图标(外轮廓) 留默认
            "",                              # 图标(填充物) 留默认
            c.get("description", ""),
            c.get("folder", ""),
        ])
    return out.getvalue()


def _load_clients(data: dict) -> List[dict]:
    return data.get("ordered_clients") or data.get("clients") or []


# --- CLI ---------------------------------------------------------------------
def main(argv=None) -> int:
    """CLI:
    route:    python3 scripts/sync_to_amap.py --mode route --input route_plan.json [--start-lng/--start-lat]
    markers:  python3 scripts/sync_to_amap.py --mode markers --input case.json
    wia-csv:  python3 scripts/sync_to_amap.py --mode wia-csv --input case.json --output customers.csv
    前置：route/markers 需先 `amap-gui start` 启动地图容器；wia-csv 纯本地不需要。
    """
    parser = argparse.ArgumentParser(
        description="高德 amap-gui CLI 桥接（路线规划/客户标记/WIA 批量导入）")
    parser.add_argument("--input", required=True, help="route_plan.json 或 case.json")
    parser.add_argument("--mode", choices=["route", "markers", "wia-csv"], required=True)
    parser.add_argument("--amap-cli", default="amap-gui", help="amap-gui 可执行路径，默认 PATH")
    parser.add_argument("--start-name", help="起点名（route 模式，配合 --start-lng/--start-lat）")
    parser.add_argument("--start-lng", type=float)
    parser.add_argument("--start-lat", type=float)
    parser.add_argument("--output", help="wia-csv 输出文件；省略则 stdout")
    parser.add_argument("--open", action="store_true",
                        help="wia-csv 生成后自动开浏览器到 wia.amap.com 批量导入页")
    args = parser.parse_args(argv)

    data = json.loads(Path(args.input).read_text(encoding="utf-8"))

    if args.mode == "wia-csv":
        csv_text = build_wia_csv(_load_clients(data))
        if args.output:
            Path(args.output).write_text(csv_text, encoding="utf-8-sig")  # BOM 便于 Excel
            print(f"✅ 已生成 {args.output}")
            if args.open:
                _open_wia_import()
                print(f"   已打开 {WIA_IMPORT_URL} → 登录后点「批量导入」上传 {Path(args.output).name}")
        else:
            print(csv_text)
        return 0

    if args.mode == "route":
        start = None
        if args.start_lng is not None and args.start_lat is not None:
            start = {"name": args.start_name or "起点",
                     "location": {"lng": args.start_lng, "lat": args.start_lat}}
        elif isinstance(data, dict) and data.get("start"):
            start = data["start"]
        result = call_amap(args.amap_cli, build_route_args(data, start=start))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.mode == "markers":
        clients = _load_clients(data)
        locs = [c["location"] for c in clients if c.get("location")]
        if not locs:
            print("无客户坐标，跳过")
            return 0
        center = compute_center(locs)
        call_amap(args.amap_cli, ["mapState", "--action", "set",
                                  "--center", f"{center[0]},{center[1]}", "--zoom", "11"])
        for c in clients:
            if c.get("name"):
                call_amap(args.amap_cli, ["searchPOI", "--keyword", c["name"]])
        print(f"已聚焦中心并搜索 {len(clients)} 个客户")
        return 0

    return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows 命令行直接运行时强制 UTF-8 输出
    sys.exit(main())
