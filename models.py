class MapNode:
    def __init__(self, node_id, lat, lon):
        self.id = node_id
        self.lat = lat
        self.lon = lon

class MapEdge:
    def __init__(self, u, v, length, oneway=False):
        self.u = u
        self.v = v
        self.length = length
        self.oneway = oneway

class Order:
    def __init__(self, order_id, pickup_node_id, delivery_node_id):
        self.id = order_id
        self.pickup_node_id = pickup_node_id
        self.delivery_node_id = delivery_node_id
        self.status = "PENDING"
