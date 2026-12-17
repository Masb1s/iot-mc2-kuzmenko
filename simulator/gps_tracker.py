import time
import json
import math
import os
import uuid
import paho.mqtt.client as mqtt

CA_CERT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "certs", "ca.crt")
BROKER = "localhost"
PORT = 8883

HOME_LAT = 50.4501
HOME_LON = 30.5234

def distance_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

class GpsTracker:
    def __init__(self):
        uid = f"gps_{uuid.uuid4().hex[:6]}"
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=uid)
        self.client.tls_set(ca_certs=CA_CERT)
        self.client.username_pw_set("admin", "SuperSecretAdminPass")
        self.client.will_set("home/geolocation/phone/status", payload=json.dumps({"status": "offline"}), qos=1, retain=True)
        self.client.on_connect = self.on_connect
        self.client.connect(BROKER, PORT, 60)
        self.client.loop_start()

    def on_connect(self, client, userdata, flags, rc):
        print(f"GPS-трекер підключено до MQTT (код {rc})")
        self.client.publish("home/geolocation/phone/status", json.dumps({"status": "online"}), qos=1, retain=True)

    def publish_pos(self, lat, lon, speed_kmh, phase):
        payload = {
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "speed_kmh": round(speed_kmh, 1),
            "phase": phase,
            "ts": int(time.time())
        }
        self.client.publish("home/geolocation/phone/telemetry", json.dumps(payload), qos=1, retain=True)
        d = distance_m(HOME_LAT, HOME_LON, lat, lon)
        print(f"[{phase}] lat={payload['lat']}, lon={payload['lon']}, dist={d:.0f} m")

    def run(self):
        try:
            while True:
                # 1. Наближення до дому (від ~600 м до 0 м)
                for i in range(10):
                    t = i / 9.0
                    lat = HOME_LAT + (1 - t) * 0.006
                    lon = HOME_LON + (1 - t) * 0.006
                    self.publish_pos(lat, lon, 30.0, "approaching")
                    time.sleep(2)
                # 2. У зоні дому
                for i in range(4):
                    self.publish_pos(HOME_LAT, HOME_LON, 0.0, "at_home")
                    time.sleep(2)
                # 3. Віддалення від дому
                for i in range(10):
                    t = i / 9.0
                    lat = HOME_LAT + t * 0.006
                    lon = HOME_LON + t * 0.006
                    self.publish_pos(lat, lon, 30.0, "leaving")
                    time.sleep(2)
                # 4. Далеко (пауза)
                for i in range(4):
                    self.publish_pos(HOME_LAT + 0.006, HOME_LON + 0.006, 0.0, "away")
                    time.sleep(2)
        except KeyboardInterrupt:
            print("Зупинка GPS-трекера...")
            self.client.publish("home/geolocation/phone/status", json.dumps({"status": "offline"}), qos=1, retain=True)
            self.client.loop_stop()
            self.client.disconnect()

if __name__ == "__main__":
    GpsTracker().run()