####################################################
# DVrouter.py
# Name:
# HUID:
#####################################################

import json
from router import Router
from packet import Packet


class DVrouter(Router):
    """Distance vector routing protocol implementation."""

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        
        # Bảng chuyển tiếp (Forwarding Table): {địa_chỉ_đích: cổng_ra}
        self.forwarding_table = {}
        
        # Distance Vector của chính router này: {địa_chỉ_đích: chi_phí}
        self.distance_vector = {self.addr: 0}
        
        # Lưu thông tin các liên kết trực tiếp kết nối vào cổng: {port: (endpoint, cost)}
        self.local_links = {}
        
        # Bộ nhớ lưu trữ Distance Vector của các hàng xóm: {neighbor_addr: {đích: chi_phí}}
        self.neighbor_vectors = {}

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        # 1. Nếu là gói tin traceroute (Dữ liệu người dùng thông thường)
        if packet.is_traceroute:
            if packet.dst_addr in self.forwarding_table:
                next_port = self.forwarding_table[packet.dst_addr]
                self.send(next_port, packet)
                
        # 2. Nếu là gói tin định tuyến (Routing packet)
        elif packet.is_routing:
            neighbor_addr = packet.src_addr
            try:
                # Giải mã chuỗi JSON string thành dictionary
                received_dv = json.loads(packet.content)
                self.neighbor_vectors[neighbor_addr] = received_dv
                
                # Cập nhật và tính toán lại bảng
                self.update_routing()
            except Exception:
                pass

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        # Cập nhật cấu trúc liên kết cục bộ
        self.local_links[port] = (endpoint, cost)
        
        # Đồng bộ hóa ngay lập tức: Ép node mới vào vector cục bộ với chi phí trực tiếp
        if endpoint not in self.distance_vector or cost < self.distance_vector[endpoint]:
            self.distance_vector[endpoint] = cost
            self.forwarding_table[endpoint] = port
            
        # Tính toán lại toàn bộ đồ thị mạng và phát sóng
        self.update_routing()
        self.broadcast_dv()

    def handle_remove_link(self, port):
        """Handle removed link."""
        if port in self.local_links:
            endpoint, _ = self.local_links[port]
            if endpoint in self.neighbor_vectors:
                del self.neighbor_vectors[endpoint]
            del self.local_links[port]
            
        self.update_routing()
        self.broadcast_dv()

    def handle_time(self, time_ms):
        """Handle current time."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.broadcast_dv()

    def update_routing(self):
        """Thuật toán Bellman-Ford xử lý vấn đề Count-to-Infinity (Infinity = 16)"""
        INF = 16  # Quy định của bài Lab
        
        # Khởi tạo bản đồ tính toán mới, luôn bắt đầu bằng chính nó
        new_dv = {self.addr: 0}
        new_ft = {}
        
        # Thu thập toàn bộ các node đích khả thi từ thông tin hàng xóm và liên kết vật lý
        all_destinations = set([self.addr])
        for n_addr in self.neighbor_vectors:
            all_destinations.update(self.neighbor_vectors[n_addr].keys())
        for port, (endpoint, cost) in self.local_links.items():
            all_destinations.add(endpoint)
            
        # Duyệt tìm đường đi ngắn nhất tới từng đích theo Bellman-Ford
        for dst in all_destinations:
            if dst == self.addr:
                continue
                
            min_cost = INF
            best_port = None
            
            # Quét qua từng cổng liên kết vật lý trực tiếp đang hoạt động
            for port, (endpoint, current_link_cost) in self.local_links.items():
                # Nếu đích chính là endpoint kết nối trực tiếp, chi phí cơ sở là 0
                if dst == endpoint:
                    cost_from_neighbor = 0
                else:
                    cost_from_neighbor = self.neighbor_vectors.get(endpoint, {}).get(dst, INF)
                
                total_cost = current_link_cost + cost_from_neighbor
                if total_cost < min_cost:
                    min_cost = total_cost
                    best_port = port
            
            # Cập nhật bảng nếu tìm thấy đường đi hợp lệ
            if min_cost < INF:
                new_dv[dst] = min_cost
                new_ft[dst] = best_port
                
        # Nếu có biến động hoặc cập nhật mới, tiến hành đồng bộ hóa
        if new_dv != self.distance_vector or new_ft != self.forwarding_table:
            self.distance_vector = new_dv
            self.forwarding_table = new_ft

    def broadcast_dv(self):
        """Đóng gói Distance Vector hiện tại thành JSON String và gửi qua các cổng trực tiếp"""
        # Nếu chưa được nạp bất kỳ liên kết nào, không làm gì cả để tránh lãng phí chu kỳ luồng
        if not self.local_links:
            return

        packet_content = json.dumps(self.distance_vector)
        
        for port, (endpoint, cost) in self.local_links.items():
            packet = Packet(kind=Packet.ROUTING, src_addr=self.addr, dst_addr=endpoint, content=packet_content)
            self.send(port, packet)

    def __repr__(self):
        """Representation for debugging in the network visualizer."""
        return f"DVrouter(addr={self.addr}, DV={self.distance_vector})"