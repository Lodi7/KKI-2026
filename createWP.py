from pymavlink import mavutil
import time
# import json
import os
import sys
import glob
import threading

# ============================
BAUD = 115200
CH_TRIGGER = 7
THRESHOLD_TRIGGER = 1700
# SAVE_DIR = os.path.expanduser('~/Documents/QGroundControl/Missions')
SAVE_DIR = os.path.dirname(os.path.abspath(__file__))
# ============================

def auto_detect_port():
    if sys.platform == 'win32':
        try:
            import serial.tools.list_ports
            ports = list(serial.tools.list_ports.comports())
            for p in ports:
                desc = p.description.upper()
                if any(k in desc for k in ['PIXHAWK', 'ARDUPILOT', 'CUBE', 'MAVLINK']):
                    print(f"🎯 Terdeteksi: {p.device} ({p.description})")
                    return p.device
            for p in ports:
                desc = p.description.upper()
                if any(k in desc for k in ['USB', 'SERIAL', 'CP210', 'CH340', 'FTDI']):
                    print(f"🔍 Terdeteksi: {p.device} ({p.description})")
                    return p.device
            if ports:
                print(f"⚠️  Pakai port pertama: {ports[0].device}")
                return ports[0].device
        except ImportError:
            print("⚠️  pyserial tidak ada, pakai COM3")
            return 'COM3'
    else:
        acm = sorted(glob.glob('/dev/ttyACM*'))
        usb = sorted(glob.glob('/dev/ttyUSB*'))
        candidates = acm + usb
        if candidates:
            print(f"🔍 Terdeteksi: {candidates[0]}")
            return candidates[0]
        print("⚠️  Port tidak ditemukan, pakai /dev/ttyACM0")
        return '/dev/ttyACM0'
    return 'COM3'

# def simpan_plan(waypoints, filepath):
#     if len(waypoints) == 0:
#         print("❌ Tidak ada waypoint tersimpan")
#         return False

#     items = []
#     for i, (lat, lon, alt) in enumerate(waypoints):
#         items.append({
#             "autoContinue": True,
#             "command": 16,
#             "doJumpId": i + 1,
#             "frame": 0,
#             "params": [0.0, 0.0, 0.0, 0.0, lat, lon, float(alt)],
#             "type": "SimpleItem"
#         })

#     plan = {
#         "fileType": "Plan",
#         "geoFence": {"circles": [], "polygons": [], "version": 2},
#         "groundStation": "QGroundControl",
#         "mission": {
#             "cruiseSpeed": 15,
#             "firmwareType": 3,
#             "hoverSpeed": 5,
#             "items": items,
#             "plannedHomePosition": [
#                 waypoints[0][0],
#                 waypoints[0][1],
#                 0.0
#             ],
#             "vehicleType": 2,
#             "version": 2
#         },
#         "rallyPoints": {"points": [], "version": 2},
#         "version": 1
#     }

#     with open(filepath, 'w') as f:
#         json.dump(plan, f, indent=2)

#     return True

def simpan_plan(waypoints, filepath):
    if len(waypoints) == 0:
        print("❌ Tidak ada waypoint tersimpan")
        return False

    with open(filepath, 'w') as f:
        f.write("QGC WPL 110\n")
        for i, (lat, lon, alt) in enumerate(waypoints):
            home = 1 if i == 0 else 0
            f.write(f"{i}\t{home}\t0\t16\t0\t0\t0\t0\t{lat}\t{lon}\t{alt}\t1\n")

    return True    

# ── STATE ──────────────────────────────────────────
state = {
    'is_armed': False,
    'is_manual': False,
    'rc_channels': {},
    'gps': None,
    'running': True,
    'stop_reason': None,
}
state_lock = threading.Lock()

def listener_thread(master):
    """Thread khusus baca semua pesan MAVLink non-stop"""
    while state['running']:
        msg = master.recv_match(blocking=True, timeout=0.5)
        if msg is None:
            continue

        msg_type = msg.get_type()

        if msg_type == 'HEARTBEAT':
            src = msg.get_srcComponent()
            if src not in [190, 255]:
                armed = bool(msg.base_mode & 128)
                manual = msg.custom_mode == 0
                with state_lock:
                    state['is_armed'] = armed
                    state['is_manual'] = manual

        elif msg_type == 'RC_CHANNELS':
            rc = {f'ch{i}': getattr(msg, f'chan{i}_raw', 0) for i in range(1, 17)}
            with state_lock:
                state['rc_channels'] = rc

        elif msg_type == 'GLOBAL_POSITION_INT':
            with state_lock:
                state['gps'] = msg

# ── MAIN ──────────────────────────────────────────

# os.makedirs(SAVE_DIR, exist_ok=True)

print("=" * 45)
print("  🗺️  MAVLink Waypoint Recorder")
print("=" * 45)

print("\n🔎 Mencari port Pixhawk...")
PORT = auto_detect_port()
print(f"✅ Port: {PORT} | Baud: {BAUD}")

ganti = input(f"\nGunakan port ini? (Enter = ya, atau ketik port lain): ").strip()
if ganti:
    PORT = ganti
    print(f"✅ Pakai port: {PORT}")

nama_misi = input("\n📝 Nama misi: ").strip()
if not nama_misi:
    nama_misi = "misi_rover"
nama_misi = nama_misi.replace(' ', '_')
NAMA_FILE = os.path.join(SAVE_DIR, f"{nama_misi}.waypoints")

print(f"\n🔌 Menghubungkan ke Pixhawk di {PORT}...")
try:
    master = mavutil.mavlink_connection(PORT, baud=BAUD)
    master.wait_heartbeat(timeout=10)
except Exception as e:
    print(f"❌ Gagal konek: {e}")
    print("💡 Cek port dan pastikan Pixhawk terhubung")
    sys.exit(1)

# request data stream 10Hz
master.mav.request_data_stream_send(
    master.target_system,
    master.target_component,
    mavutil.mavlink.MAV_DATA_STREAM_ALL,
    10, 1
)

print("✅ Terhubung!")
print(f"💾 Simpan ke: {NAMA_FILE}")
print(f"🕹️  Kondisi aktif: ARM + Mode Manual + Toggle CH{CH_TRIGGER}")
print("⏹️  Rekaman berhenti otomatis saat DISARM atau mode berubah\n")

# jalankan listener di thread terpisah
t = threading.Thread(target=listener_thread, args=(master,), daemon=True)
t.start()

waypoints = []
switch_sebelumnya = False
is_armed_prev = False
is_manual_prev = False
rekaman_aktif = False
sudah_mulai = False

try:
    while True:
        with state_lock:
            is_armed = state['is_armed']
            is_manual = state['is_manual']
            rc_channels = state['rc_channels'].copy()
            gps_msg = state['gps']

        # deteksi perubahan ARM
        if is_armed != is_armed_prev:
            is_armed_prev = is_armed
            print("🔴 ARMED" if is_armed else "⚪ DISARMED")
            if not is_armed and sudah_mulai:
                print("🛑 Rekaman selesai — rover DISARMED")
                break

        # deteksi perubahan mode
        if is_manual != is_manual_prev:
            is_manual_prev = is_manual
            print("✅ Mode: MANUAL" if is_manual else "❌ Mode: Bukan Manual")
            if not is_manual and sudah_mulai:
                print("🛑 Rekaman selesai — mode berubah dari Manual")
                break

        rekaman_aktif = is_armed and is_manual

        if rekaman_aktif and not sudah_mulai:
            sudah_mulai = True
            print(f"\n🟢 Rekaman dimulai! Toggle CH{CH_TRIGGER} untuk tandai waypoint\n")

        # cek trigger CH
        pwm_trigger = rc_channels.get(f'ch{CH_TRIGGER}', 0)
        switch_sekarang = pwm_trigger > THRESHOLD_TRIGGER

        if switch_sekarang and not switch_sebelumnya:
            if not rekaman_aktif:
                print("⚠️  Belum aktif — ARM + mode Manual dulu")
            else:
                if gps_msg:
                    lat = gps_msg.lat / 1e7
                    lon = gps_msg.lon / 1e7
                    alt = gps_msg.relative_alt / 1000
                    if abs(lat) < 0.01 and abs(lon) < 0.01:
                        print("⚠️  GPS belum lock, bawa rover ke luar ruangan")
                    else:
                        waypoints.append((lat, lon, alt))
                        print(f"📍 WP {len(waypoints):03d} → {lat:.6f}, {lon:.6f} | alt: {alt:.1f}m")
                else:
                    print("⚠️  Tidak ada data GPS")

        switch_sebelumnya = switch_sekarang
        time.sleep(0.01)  # 100Hz main loop

except KeyboardInterrupt:
    print(f"\n🛑 Dihentikan manual.")

state['running'] = False

# simpan
print(f"\n💾 Menyimpan {len(waypoints)} waypoint...")
if simpan_plan(waypoints, NAMA_FILE):
    print(f"✅ Tersimpan: {NAMA_FILE}")
    print(f"📂 Load di QGC → Plan View → Load from File")
else:
    print("❌ Tidak ada waypoint, file tidak dibuat")