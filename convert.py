import json
import os
import sys

def plan_ke_waypoints(input_file, output_file=None):
    # cek file ada
    if not os.path.exists(input_file):
        print(f"❌ File tidak ditemukan: {input_file}")
        return False

    # output filename
    if output_file is None:
        output_file = os.path.splitext(input_file)[0] + '.waypoints'

    # baca file .plan
    with open(input_file, 'r') as f:
        plan = json.load(f)

    # validasi format
    if plan.get('fileType') != 'Plan':
        print("❌ Bukan file .plan QGroundControl")
        return False

    mission = plan.get('mission', {})
    items = mission.get('items', [])
    home = mission.get('plannedHomePosition', [0, 0, 0])

    if not items:
        print("❌ Tidak ada waypoint di file ini")
        return False

    print(f"✅ {len(items)} waypoint ditemukan")

    # tulis ke .waypoints
    with open(output_file, 'w') as f:
        f.write("QGC WPL 110\n")

        # baris 0 = home position
        f.write(f"0\t1\t0\t16\t0\t0\t0\t0\t{home[0]}\t{home[1]}\t{home[2]}\t1\n")

        # waypoint mulai dari index 1
        for i, item in enumerate(items, start=1):
            params = item.get('params', [0, 0, 0, 0, 0, 0, 0])
            command = item.get('command', 16)
            frame = item.get('frame', 0)
            auto = 1 if item.get('autoContinue', True) else 0

            # params[4]=lat, params[5]=lon, params[6]=alt
            lat = params[4] if len(params) > 4 else 0
            lon = params[5] if len(params) > 5 else 0
            alt = params[6] if len(params) > 6 else 0
            p1  = params[0] if len(params) > 0 else 0
            p2  = params[1] if len(params) > 1 else 0
            p3  = params[2] if len(params) > 2 else 0
            p4  = params[3] if len(params) > 3 else 0

            f.write(f"{i}\t0\t{frame}\t{command}\t{p1}\t{p2}\t{p3}\t{p4}\t{lat}\t{lon}\t{alt}\t{auto}\n")

    print(f"✅ Tersimpan: {output_file}")
    return True

# ── MAIN ──────────────────────────────────────────

print("=" * 45)
print("  🗺️  Plan → Waypoints Converter")
print("=" * 45)

# bisa drag & drop file ke script atau input manual
if len(sys.argv) > 1:
    input_file = sys.argv[1]
    print(f"\n📂 File: {input_file}")
else:
    input_file = input("\n📂 Path file .plan: ").strip().strip('"')

output_file = os.path.splitext(input_file)[0] + '.waypoints'

print(f"🔄 Mengkonversi...")
if plan_ke_waypoints(input_file, output_file):
    print(f"📂 Load di QGC/Mission Planner → Load WP → pilih file .waypoints")
else:
    print("❌ Konversi gagal")