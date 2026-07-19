"""plan_route 测试 —— TSP 多客户拜访排序。

haversine 用已知城市间距离对校验（北京-上海≈1067km）；
solve_tsp 测覆盖性、最优性与共线点顺序；plan_route 测整体结构。
采用开放路径模型（start → c1 → ... → cN，不强制回起点）。
"""
import pytest

from scripts.plan_route import haversine, distance_matrix, solve_tsp, plan_route


# --- haversine ---------------------------------------------------------------
def test_haversine_zero_for_same_point():
    assert haversine(120.0, 30.0, 120.0, 30.0) == 0.0


def test_haversine_symmetric():
    d1 = haversine(116.40, 39.90, 121.47, 31.23)
    d2 = haversine(121.47, 31.23, 116.40, 39.90)
    assert d1 == d2


def test_haversine_beijing_to_shanghai_about_1067km():
    """已知距离对：北京-上海直线 ≈ 1067km。"""
    d_km = haversine(116.40, 39.90, 121.47, 31.23) / 1000
    assert 1050 < d_km < 1090, f"北京-上海应≈1067km，得到 {d_km:.1f}km"


def test_haversine_hangzhou_to_shanghai_about_165km():
    """已知距离对：杭州-上海直线 ≈ 165km。"""
    d_km = haversine(120.15, 30.28, 121.47, 31.23) / 1000
    assert 160 < d_km < 175, f"杭州-上海应≈165km，得到 {d_km:.1f}km"


# --- distance_matrix ---------------------------------------------------------
def test_distance_matrix_diagonal_zero_and_symmetric():
    pts = [(116.40, 39.90), (121.47, 31.23), (120.15, 30.28)]
    m = distance_matrix(pts)
    assert len(m) == 3 and all(len(r) == 3 for r in m)
    for i in range(3):
        assert m[i][i] == 0.0
        for j in range(3):
            assert m[i][j] == m[j][i], "距离矩阵必须对称"


# --- solve_tsp ---------------------------------------------------------------
def test_solve_tsp_returns_all_points_with_fixed_start():
    pts = [(116.40, 39.90), (121.47, 31.23), (120.15, 30.28), (118.78, 32.06)]
    m = distance_matrix(pts)
    order, total = solve_tsp(m, start=0)
    assert sorted(order) == [0, 1, 2, 3], "顺序必须覆盖所有点不重不漏"
    assert order[0] == 0, "起点必须是索引 0"
    assert total > 0


def test_solve_tsp_brute_force_no_worse_than_naive_order():
    """N=4 走暴力全排列，最优总距离应 ≤ 朴素输入顺序 [0,1,2,3]。"""
    pts = [(116.40, 39.90), (121.47, 31.23), (120.15, 30.28), (118.78, 32.06)]
    m = distance_matrix(pts)
    _order, total = solve_tsp(m, start=0)
    naive = m[0][1] + m[1][2] + m[2][3]  # 0->1->2->3 开放路径
    assert total <= naive + 1e-6, f"TSP 总距离 {total:.1f} 应 ≤ 朴素 {naive:.1f}"


def test_solve_tsp_collinear_points_walk_in_order():
    """3 个共线东西向点 A(西)-B(中)-C(东)，从 A 出发最优是 A→B→C，不回头。"""
    pts = [(120.0, 30.0), (120.1, 30.0), (120.2, 30.0)]
    m = distance_matrix(pts)
    order, _total = solve_tsp(m, start=0)
    assert order == [0, 1, 2], f"共线点应顺序经过，得到 {order}"


def test_solve_tsp_large_n_uses_heuristic_and_covers_all():
    """N=12 触发最近邻+2-opt（>8 不走暴力），仍要覆盖所有点、不差于朴素顺序。"""
    # 12 个点：沿经线分布，最优是顺序走完
    pts = [(120.0, 30.0 + i * 0.05) for i in range(12)]
    m = distance_matrix(pts)
    order, total = solve_tsp(m, start=0)
    assert sorted(order) == list(range(12)), "必须覆盖全部 12 点"
    naive = sum(m[i][i + 1] for i in range(11))  # 0->1->...->11
    assert total <= naive + 1e-6, f"启发式总距离 {total:.1f} 应 ≤ 朴素 {naive:.1f}"


# --- plan_route（高层封装）---------------------------------------------------
def test_plan_route_structure_and_coverage_with_start():
    clients = [
        {"name": "北京客户", "location": {"lng": 116.40, "lat": 39.90}},
        {"name": "上海客户", "location": {"lng": 121.47, "lat": 31.23}},
        {"name": "杭州客户", "location": {"lng": 120.15, "lat": 30.28}},
        {"name": "南京客户", "location": {"lng": 118.78, "lat": 32.06}},
    ]
    start = {"name": "公司总部(苏州)", "location": {"lng": 120.62, "lat": 31.32}}
    result = plan_route(clients, start=start)
    assert {c["name"] for c in result["ordered_clients"]} == \
           {"北京客户", "上海客户", "杭州客户", "南京客户"}
    assert result["total_distance_km"] > 0
    assert len(result["legs"]) == len(clients), "legs 段数 = 客户数（start→c1→...→cN）"
    assert result["legs"][0]["from"] == "公司总部(苏州)"
    assert result["legs"][-1]["to"] == result["ordered_clients"][-1]["name"]


def test_plan_route_no_start_uses_first_client_as_origin():
    clients = [
        {"name": "A", "location": {"lng": 116.40, "lat": 39.90}},
        {"name": "B", "location": {"lng": 121.47, "lat": 31.23}},
    ]
    result = plan_route(clients, start=None)
    assert len(result["ordered_clients"]) == 2
    assert len(result["legs"]) == 1, "2 客户开放路径只有 1 段"
    assert result["legs"][0]["from"] == "A"


def test_plan_route_preserves_extra_client_fields():
    """客户 dict 的非坐标字段（如 priority/contact）应透传到 ordered_clients。"""
    clients = [
        {"name": "A", "location": {"lng": 116.40, "lat": 39.90}, "priority": "high",
         "contact": "张总"},
        {"name": "B", "location": {"lng": 121.47, "lat": 31.23}, "priority": "low"},
    ]
    by_name = {c["name"]: c for c in plan_route(clients)["ordered_clients"]}
    assert by_name["A"]["contact"] == "张总"
    assert by_name["B"]["priority"] == "low"
