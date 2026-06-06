import math
from heapq import heappush, heappop

from models import MapNode


class RouteFinder:
    def __init__(self, graph):
        self.graph = graph

    def nearest_graph_node(self, nodes_dict, lat, lon):
        q = MapNode("__query__", lat, lon)
        best_id = None
        best_d = float("inf")
        for nid, n in nodes_dict.items():
            d = self.haversine_distance(n, q)
            if d < best_d:
                best_d = d
                best_id = nid
        return best_id

    def haversine_distance(self, node1, node2):
        R = 6371000
        phi1, phi2 = math.radians(node1.lat), math.radians(node2.lat)
        dphi = math.radians(node2.lat - node1.lat)
        dlambda = math.radians(node2.lon - node1.lon)
        a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return R * c

    def _min_edge_length(self, u, v):
        edge_data = self.graph.get_edge_data(u, v)
        if not edge_data:
            return float("inf")
        best = float("inf")
        for attrs in edge_data.values():
            L = attrs.get("length")
            if L is not None:
                best = min(best, float(L))
        return best

    def _heuristic(self, node_a_id, node_b_id, nodes_dict):
        return self.haversine_distance(nodes_dict[node_a_id], nodes_dict[node_b_id])

    def a_star(self, start_id, goal_id, nodes_dict):
        if start_id == goal_id:
            return [start_id]

        open_set = []
        heappush(open_set, (self._heuristic(start_id, goal_id, nodes_dict), start_id))
        came_from = {}
        g_score = {n: float("inf") for n in self.graph.nodes}
        g_score[start_id] = 0.0

        while open_set:
            f_pop, current = heappop(open_set)
            h_cur = self._heuristic(current, goal_id, nodes_dict)
            if f_pop > g_score[current] + h_cur:
                continue
            if current == goal_id:
                path = [current]
                while current in came_from:
                    current = came_from[current]
                    path.append(current)
                return path[::-1]

            for neighbor in self.graph.successors(current):
                w = self._min_edge_length(current, neighbor)
                if w == float("inf") or w <= 0:
                    continue
                tentative_g = g_score[current] + w
                if tentative_g < g_score[neighbor]:
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g
                    f_score = tentative_g + self._heuristic(neighbor, goal_id, nodes_dict)
                    heappush(open_set, (f_score, neighbor))
        return None

    def _dijkstra_distances_from(self, source_id):
        dist = {source_id: 0.0}
        pq = [(0.0, source_id)]
        while pq:
            d, u = heappop(pq)
            if d > dist.get(u, float("inf")):
                continue
            for v in self.graph.successors(u):
                w = self._min_edge_length(u, v)
                if w == float("inf") or w <= 0:
                    continue
                nd = d + w
                if nd < dist.get(v, float("inf")):
                    dist[v] = nd
                    heappush(pq, (nd, v))
        return dist

   # algorithms.py (Cập nhật đoạn cuối hàm optimize_multi_delivery_with_events)

    def optimize_multi_delivery_with_events(self, start_node_id, orders, nodes_dict):
        full_path = [start_node_id]
        events = []
        current_pos = start_node_id
        
        total_distance_meters = 0.0
        # MẢNG MỚI: Node đầu tiên ứng với 0.0 mét đã đi
        node_distances = [0.0] 

        while any(o.status != "DELIVERED" for o in orders):
            road_dist = self._dijkstra_distances_from(current_pos)
            candidates = []
            for o in orders:
                if o.status == "PENDING":
                    tid = o.pickup_node_id
                    candidates.append((road_dist.get(tid, float("inf")), o, "PICKUP", tid))
                elif o.status == "PICKED_UP":
                    tid = o.delivery_node_id
                    candidates.append((road_dist.get(tid, float("inf")), o, "DELIVERY", tid))

            if not candidates:
                break

            candidates.sort(key=lambda x: x[0])
            segment = None
            best_order = None
            action = None
            target_node = None
            chosen_cost = float("inf")

            for cost, o, act, tid in candidates:
                if cost == float("inf"):
                    continue
                seg = self.a_star(current_pos, tid, nodes_dict)
                if seg:
                    segment = seg
                    best_order = o
                    action = act
                    target_node = tid
                    chosen_cost = cost
                    break

            if not segment or best_order is None:
                break

            # --- TÍNH TOÁN LŨY KẾ THEO TỪNG NODE TRONG SEGMENT ---
            # Duyệt qua từng cặp node liên tiếp trong chặng để lấy chiều dài thực tế
            for idx in range(len(segment) - 1):
                u = segment[idx]
                v = segment[idx + 1]
                edge_w = self._min_edge_length(u, v)
                if edge_w != float("inf") and edge_w > 0:
                    total_distance_meters += edge_w
                # Đổi sang Km và nạp vào mảng lịch sử node
                node_distances.append(round(total_distance_meters / 1000.0, 3))

            full_path.extend(segment[1:])
            segment_km = chosen_cost / 1000.0
            total_km = total_distance_meters / 1000.0
            current_pos = target_node
            
            if action == "PICKUP":
                best_order.status = "PICKED_UP"
                msg = f"📦 Lấy hàng — Đơn {best_order.id}"
            else:
                best_order.status = "DELIVERED"
                msg = f"✅ Giao hàng — Đơn {best_order.id}"

            events.append({
                "step_index": len(full_path) - 1,
                "msg": msg,
                "action": action,
                "order_id": str(best_order.id),
                "segment_distance_km": round(segment_km, 2)
            })

        # TRẢ VỀ THÊM MẢNG KHOẢNG CÁCH CHI TIẾT CỦA TỪNG NODE
        return full_path, events, node_distances