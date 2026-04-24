from pymavlink import mavutil

PORT = 'COM3'  # sesuaikan
BAUD = 115200

master = mavutil.mavlink_connection(PORT, baud=BAUD)
print("🔌 Menunggu heartbeat...")
master.wait_heartbeat()
print("✅ Terhubung!\n")

while True:
    msg = master.recv_match(blocking=True, timeout=2)
    if msg is None:
        continue
    
    msg_type = msg.get_type()
    
    # filter hanya pesan penting
    if msg_type == 'HEARTBEAT':
        print(f"💓 HEARTBEAT")
        print(f"   base_mode   : {msg.base_mode}")
        print(f"   custom_mode : {msg.custom_mode}")
        print(f"   armed flag  : {msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED}")
        print(f"   system_status: {msg.system_status}")
        print()

    elif msg_type == 'RC_CHANNELS':
        print(f"🕹️  RC_CHANNELS")
        for i in range(1, 17):
            pwm = getattr(msg, f'chan{i}_raw', 0)
            if pwm > 0:
                print(f"   CH{i:02d}: {pwm}")
        print()