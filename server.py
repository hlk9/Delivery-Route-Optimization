from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Any, Dict

from map_processor import MapProcessor
from algorithms import RouteFinder
from models import Order

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

processor = MapProcessor("maps/small_map.osm")
G = processor.load_graph()
nodes_dict = processor.extract_nodes()
finder = RouteFinder(G)


class OrderItem(BaseModel):
    id: str
    p_lat: float
    p_lon: float
    d_lat: float
    d_lon: float
    already_picked_up: bool = False


class MultiOrderRequest(BaseModel):
    shipper_lat: float
    shipper_lon: float
    orders: List[OrderItem]


@app.post("/optimize-route")
def optimize_route(req: MultiOrderRequest) -> Dict[str, Any]:
    if not req.orders:
        raise HTTPException(status_code=400, detail="Cần ít nhất một đơn hàng")

    start_node_id = finder.nearest_graph_node(nodes_dict, req.shipper_lat, req.shipper_lon)

    orders: List[Order] = []
    order_meta: List[Dict[str, Any]] = []
    for o in req.orders:
        p_id = finder.nearest_graph_node(nodes_dict, o.p_lat, o.p_lon)
        d_id = finder.nearest_graph_node(nodes_dict, o.d_lat, o.d_lon)
        ord_obj = Order(o.id, p_id, d_id)
        if o.already_picked_up:
            ord_obj.status = "PICKED_UP"
        orders.append(ord_obj)
        order_meta.append(
            {
                "id": o.id,
                "pickup": {"lat": o.p_lat, "lon": o.p_lon},
                "delivery": {"lat": o.d_lat, "lon": o.d_lon},
            }
        )

    # 🔥 ĐÃ SỬA: Hứng thêm biến node_distances từ thuật toán nhả về
    full_path, events, node_distances = finder.optimize_multi_delivery_with_events(
        start_node_id, orders, nodes_dict
    )

    if not full_path:
        raise HTTPException(status_code=404, detail="Không tìm thấy đường đi")

    if any(o.status != "DELIVERED" for o in orders):
        raise HTTPException(
            status_code=422,
            detail="Không hoàn thành được tất cả đơn (đồ thị không liên thông tới một số điểm).",
        )

    route_coords = []
    for nid in full_path:
        node_info = nodes_dict.get(nid)
        if node_info:
            route_coords.append({"lat": node_info.lat, "lon": node_info.lon})

    start_info = nodes_dict.get(start_node_id)
    markers: List[Dict[str, Any]] = []
    if start_info:
        markers.append(
            {
                "kind": "start",
                "lat": start_info.lat,
                "lon": start_info.lon,
                "label": "Xuất phát",
            }
        )
    for m in order_meta:
        markers.append(
            {
                "kind": "pickup",
                "lat": m["pickup"]["lat"],
                "lon": m["pickup"]["lon"],
                "label": f"Lấy — {m['id']}",
            }
        )
        markers.append(
            {
                "kind": "delivery",
                "lat": m["delivery"]["lat"],
                "lon": m["delivery"]["lon"],
                "label": f"Giao — {m['id']}",
            }
        )

    # 🔥 ĐÃ SỬA: Bổ sung "node_distances" vào JSON trả về cho Frontend
    return {
        "path": route_coords,
        "events": events,
        "node_distances": node_distances,
        "markers": markers,
        "algorithm": "Greedy (chi phí đường Dijkstra) + A* từng chặng",
    }


app.mount("/", StaticFiles(directory=".", html=True), name="static")