import time
from pymavlink import mavutil
import serial.tools.list_ports

def find_pixhawk(baud=57600, timeout=3):
    ports = serial.tools.list_ports.comports()

    print("Scanning port...")

    for port in ports:
        port_name = port.device
        print(f"Coba {port_name}")

        try:
            master = mavutil.mavlink_connection(port_name, baud=baud)

            start_time = time.time()
            while time.time() - start_time < timeout:
                msg = master.recv_match(type='HEARTBEAT', blocking=False)
                if msg:
                    print(f"✅ Pixhawk ketemu di {port_name}")
                    return master

            master.close()

        except Exception as e:
            print(f"Gagal di {port_name}: {e}")

    return None


# ====== PAKAI ======
master = find_pixhawk()

if not master:
    print("❌ Pixhawk tidak ditemukan")
    exit()

print("Menunggu waypoint...")

# 👉 waypoint yang mau dipakai
TARGET_WP = [1, 2, 3, 5,6,7,9,10,11,12]

while True:
    msg = master.recv_match(type='MISSION_ITEM_REACHED', blocking=True)

    if msg:
        wp = msg.seq

        # hanya print kalau termasuk target
        if wp in TARGET_WP:
            print(f"🚀 Waypoint {wp} dilewati (target)")