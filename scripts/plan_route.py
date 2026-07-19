"""多客户拜访路线规划器（TSP）。

输入：N 个客户（每个含 name + location{lng,lat}），可选起点 start。
输出：最优访问顺序 ordered_clients + 总距离 total_distance_km + 分段 legs。

为什么脚本化：TSP 是 NP-hard，LLM 拍脑袋排序每次结果不一样且容易绕远。
脚本用 haversine 直线距离 + 暴力/启发式求最优，可复跑、距离可审计。
城市内直线距离与驾车距离高度相关，排序够准；最后由 sync_to_amap 调
高德路径规划拿真实驾车路线呈现给用户。采用开放路径模型（不强制回起点）。
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from itertools import permutations
from pathlib import Path
from typing import List, Optional, Tuple

_EARTH_RADIUS_M = 6371000.0  # 地球平均半径，米


# --- 距离计算 ----------------------------------------------------------------
def haversine(lng1: float, lat1: float, lng2: float, lat2: float) -> float:
    """两点（经纬度）间球面距离，米。"""
    rlat1, rlat2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlng / 2) ** 2
    return 2 * _EARTH_RADIUS_M * math.asin(math.sqrt(a))


def distance_matrix(points: List[Tuple[float, float]]) -> List[List[float]]:
    """N×N 距离矩阵（米），对称，对角线 0。points 为 [(lng, lat), ...]。"""
    n = len(points)
    m = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            d = haversine(points[i][0], points[i][1], points[j][0], points[j][1])
            m[i][j] = d
            m[j][i] = d
    return m


# --- TSP 求解 ----------------------------------------------------------------
def _path_distance(matrix: List[List[float]], order: List[int]) -> float:
    return sum(matrix[order[i]][order[i + 1]] for i in range(len(order) - 1))


def _solve_brute(matrix: List[List[float]], start: int) -> Tuple[List[int], float]:
    """暴力全排列：固定 start 起点，开放路径（不回起点）。N≤8 用。"""
    rest = [i for i in range(len(matrix)) if i != start]
    best_order, best_dist = [start] + rest, float("inf")
    for perm in permutations(rest):
        order = [start] + list(perm)
        dist = _path_distance(matrix, order)
        if dist < best_dist:
            best_dist, best_order = dist, order
    return best_order, best_dist


def _nearest_neighbor(matrix: List[List[float]], start: int) -> List[int]:
    """最近邻贪心初解，开放路径。"""
    n = len(matrix)
    visited = [False] * n
    order = [start]
    visited[start] = True
    for _ in range(n - 1):
        last = order[-1]
        nxt = min((i for i in range(n) if not visited[i]),
                  key=lambda i: matrix[last][i])
        order.append(nxt)
        visited[nxt] = True
    return order


def _two_opt(matrix: List[List[float]], order: List[int]) -> List[int]:
    """2-opt 局部优化，开放路径，起点 order[0] 固定不参与反转。"""
    n = len(order)
    improved = True
    while improved:
        improved = False
        for i in range(1, n - 1):              # i 从 1 起，保护起点
            for j in range(i + 1, n):
                a, b = order[i - 1], order[i]
                c = order[j]
                d = order[j + 1] if j + 1 < n else None
                before = matrix[a][b] + (matrix[c][d] if d is not None else 0)
                after = matrix[a][c] + (matrix[b][d] if d is not None else 0)
                if after < before - 1e-9:
                    order[i:j + 1] = order[i:j + 1][::-1]
                    improved = True
    return order


def solve_tsp(matrix: List[List[float]], start: int = 0) -> Tuple[List[int], float]:
    """对距离矩阵求最优开放访问顺序。返回 (order, total_distance_m)。"""
    n = len(matrix)
    if n == 0:
        return [], 0.0
    if n == 1:
        return [start], 0.0
    if n <= 8:                                 # N≤8 暴力（start 外最多 7 个，7!=5040）
        return _solve_brute(matrix, start)
    order = _two_opt(matrix, _nearest_neighbor(matrix, start))
    return order, _path_distance(matrix, order)


# --- 高层封装 ----------------------------------------------------------------
def _leg(name_from: str, name_to: str, meters: float) -> dict:
    return {"from": name_from, "to": name_to, "km": round(meters / 1000, 2)}


def plan_route(clients: List[dict], start: Optional[dict] = None) -> dict:
    """规划多客户拜访路线。

    clients: [{name, location:{lng,lat}, ...透传字段}, ...]
    start:   同结构可选起点；None 时用 clients[0] 作起点。
    返回 {ordered_clients, total_distance_km, legs}，开放路径（不回起点）。
    """
    if not clients:
        return {"ordered_clients": [], "total_distance_km": 0.0, "legs": []}

    if start is not None:
        # points[0] = start，points[1..N] = clients
        points = [(start["location"]["lng"], start["location"]["lat"])] + \
                 [(c["location"]["lng"], c["location"]["lat"]) for c in clients]
        matrix = distance_matrix(points)
        order, total_m = solve_tsp(matrix, start=0)       # order[0]=0(start)，其余是 clients 索引+1
        client_visit_order = [i - 1 for i in order[1:]]   # 映射回 clients 下标
        ordered_clients = [clients[i] for i in client_visit_order]
        names = [start["name"]] + [c["name"] for c in ordered_clients]
        legs = [_leg(names[k], names[k + 1],
                     haversine(*points[order[k]], *points[order[k + 1]]))
                for k in range(len(order) - 1)]
    else:
        # 无显式起点：用 clients[0] 作起点排序全体
        points = [(c["location"]["lng"], c["location"]["lat"]) for c in clients]
        matrix = distance_matrix(points)
        order, total_m = solve_tsp(matrix, start=0)
        ordered_clients = [clients[i] for i in order]
        legs = [_leg(clients[order[k]]["name"], clients[order[k + 1]]["name"],
                     matrix[order[k]][order[k + 1]])
                for k in range(len(order) - 1)]

    return {
        "ordered_clients": ordered_clients,
        "total_distance_km": round(total_m / 1000, 2),
        "legs": legs,
    }


def main(argv=None) -> int:
    """CLI: python3 scripts/plan_route.py --input clients.json --output route_plan.json
    输入 JSON: {"start":{name,location}, "clients":[{name,location},...]} 或纯 clients 列表。"""
    parser = argparse.ArgumentParser(description="多客户拜访路线规划（TSP，haversine 直线距离）")
    parser.add_argument("--input", help="客户 JSON 文件；省略则读 stdin")
    parser.add_argument("--output", help="输出 JSON 文件；省略则写 stdout")
    parser.add_argument("--start-name", help="起点显示名（配合 --start-lng/--start-lat）")
    parser.add_argument("--start-lng", type=float, help="起点经度")
    parser.add_argument("--start-lat", type=float, help="起点纬度")
    args = parser.parse_args(argv)

    text = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    data = json.loads(text)
    clients = data["clients"] if isinstance(data, dict) and "clients" in data else data

    start = None
    if args.start_lng is not None and args.start_lat is not None:
        start = {"name": args.start_name or "起点",
                 "location": {"lng": args.start_lng, "lat": args.start_lat}}
    elif isinstance(data, dict) and data.get("start"):
        start = data["start"]

    result = plan_route(clients, start=start)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows 命令行直接运行时强制 UTF-8 输出
    sys.exit(main())
