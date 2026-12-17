# iot-mc2-kuzmenko — Модульний контроль 2 (Варіант 1)

Кузьменко Максим Артемович, ОІК-43  
Варіант 1: Енергоощадна квартира — моніторинг споживання, аномальні сплески потужності; смартфон мешканця: пішов — режим «Економ», наближається — 21 °C.

Відео-демонстрація: [вставити посилання перед здачею]

## Архітектура

```mermaid
flowchart LR
    subgraph Local["Локальна мережа / Edge"]
        SIM[simulator/devices.py]
        GPS[simulator/gps_tracker.py]
        MQTT[(Mosquitto TLS 8883)]
    end
    subgraph OH["openHAB 4.1"]
        TH[Things MQTT]
        IT[Items]
        R1[automation.rules]
        R2[geofence.rules]
        P[(RRD4j)]
        UI[Basic UI / Main UI]
    end
    SIM -->|home/+/+/telemetry| MQTT
    GPS -->|home/geolocation/phone/telemetry| MQTT
    MQTT --> TH --> IT
    IT --> R1
    IT --> R2
    R1 --> P
    R2 --> P
    P --> UI
    R1 -->|set / setpoint| MQTT
    R2 -->|setpoint / EcoMode| MQTT
    MQTT -->|home/+/+/set| SIM
```

## Топіки MQTT

| Топік | Напрям | Формат | QoS | Retain |
|---|---|---|---|---|
| home/main/power/telemetry | sim -> openHAB | {"value": 500, "unit": "W", "ts": ...} | 1 | true |
| home/main/climate/telemetry | sim -> openHAB | {"value": 21.0, "unit": "C", "ts": ...} | 1 | true |
| home/living_room/lux/telemetry | sim -> openHAB | {"value": 300, "unit": "lx", "ts": ...} | 1 | true |
| home/living_room/motion/telemetry | sim -> openHAB | {"value": "ON", "unit": "string"} | 1 | true |
| home/living_room/light/state | sim -> openHAB | {"state": "ON", "brightness": 70} | 1 | true |
| home/living_room/heater/state | sim -> openHAB | {"state": "ON", "setpoint": 21.0} | 1 | true |
| home/living_room/light/set | openHAB -> sim | {"state": "ON"} / {"brightness": 70} | 1 | false |
| home/living_room/heater/set | openHAB -> sim | {"state": "OFF"} / {"setpoint": 17.0} | 1 | false |
| home/geolocation/phone/telemetry | gps -> openHAB | {"lat": ..., "lon": ..., "speed_kmh": ..., "phase": ...} | 1 | true |
| home/geolocation/phone/status | gps -> openHAB | {"status": "online"} / {"status": "offline"} | 1 | true |
| home/main/simulator/status | sim -> openHAB | online / offline (Last Will) | 1 | true |

## Запуск

1. Перейти в папку репозиторію:
```powershell
cd C:\Users\djbkfdj\Videos\iot-mc2-kuzmenko
```

2. Скопіювати `.env.example` у `.env` і за потреби змінити паролі (локальний `.env` у git не потрапляє).

3. Якщо папка `certs` порожня — згенерувати сертифікати через alpine/openssl, перевірити `mosquitto/config/passwd` та `aclfile`.

4. Підняти контейнери:
```powershell
docker compose up -d
docker compose ps
```

5. Запустити основний симулятор:
```powershell
python simulator\devices.py
```

6. Запустити GPS-трекер:
```powershell
python simulator\gps_tracker.py
```

7. Відкрити Basic UI:
```
http://localhost:8080/basicui/app?sitemap=demo
```

## Дані та аналітика

- Persistence: RRD4j (`openhab/conf/persistence/rrd4j.persist`), зберігаються `PowerUsage`, `CurrentTemp`, агрегати та `HeaterSetpoint`.
- Агрегати за годину: правило `Агрегати за останню годину` раз на хвилину (`cron "0 * * * * ?"`) зчитує історію з rrd4j і записує `PowerMin`, `PowerMax`, `PowerAvg`, `TempMin`, `TempMax`, `TempAvg`.
- Фільтрація: сирі `PowerRaw` і `TempRaw` проходять через правила:
  - потужність: допустимо 0..6000 W, інакше `logWarn` і значення ігнорується;
  - температура: -10..60 °C;
  - пропуск даних: якщо `PowerLastUpdate` старший за 15 секунд, `PowerStale` стає `ON`.
- Два графіки у sitemap: сирі дані `PowerUsage` за годину та агрегований `PowerAvg`.

## Метод виявлення аномалій

Обрано **z-score з ковзним вікном і порогом 3σ**:
- у правилі `Виявлення аномалії потужності` підтримується вікно останніх 30 значень `PowerUsage` (симулятор надсилає раз на 2 с);
- коли накопичено >= 10 значень, обчислюються середнє `mean` і стандартне відхилення `sd`;
- аномалія фіксується при `sd > 80`, `cur > 1800 W` і `cur > mean + 3*sd`;
- при спрацюванні: `PowerAnomaly = ON` на 60 секунд, `LastAnomaly` оновлюється, пишеться `logWarn("Anomaly", ...)`;
- додатково є правило перевантаження: якщо `PowerUsage > 2500 W` утримується 15 секунд, ставиться `Alarm = ON` і надсилається команда `HeaterSet = OFF`.

Чому саме 3σ: на спокійному фоні потужність змінюється в межах 300..1500 W, поріг `cur > 1800` і `3σ` відсікають звичайний шум, але виявляють короткий імпульс 3500 W зі сценарію `--scenario spike`. Сценарій перевірки:
```powershell
python simulator\devices.py --scenario spike
```

## Мобільний об'єкт і геозона

- `simulator/gps_tracker.py` публікує JSON із `lat/lon/speed_kmh/phase` у `home/geolocation/phone/telemetry`, а статус `online/offline` — у `home/geolocation/phone/status` із Last Will (`offline`, retain).
- У `smarthome.things` канал `location_raw` отримує JSON рядком, а правило `Парсинг GPS JSON у Location` через `transform("JSONPATH", "$.lat", ...)` оновлює `Location` Item `PhoneLocation` і рядок `PhoneCoords`.
- Правило `Розрахунок відстані до дому та геозона` рахує відстань за формулою гаверсинуса до точки дому `50.4501, 30.5234`, радіус 150 м:
  - вхід у зону (`INSIDE`) — `HeaterSetpoint = 21.0`, `EcoMode = OFF`;
  - вихід (`OUTSIDE`) — `HeaterSetpoint = 17.0`, `EcoMode = ON`
- Втрата зв'язку видна в UI: `PhoneStatus = offline` (червоний) після аварійного завершення трекера

## Віддалений доступ (openHAB Cloud)

- У `addons.cfg` прописано `misc = openhabcloud`.
- Після встановлення аддона openHAB генерує UUID і Secret у `openhab/userdata/uuid` та `openhab/userdata/openhabcloud/secret`.
- Ці файли виключені з git через `.gitignore` (`openhab/userdata/`), їх не можна показувати на скриншотах і у відео.
- Під'єднання до myopenHAB і мобільного застосунку: зареєструвати акаунт на myopenhab.org, у налаштуваннях акаунта ввести UUID/Secret, встановити застосунок openHAB, увійти через myopenHAB і керувати обігрівачем із мобільної мережі

## Команди для демонстрації (відео)

| Команда | Призначення |
|---|---|
| `cd C:\Users\djbkfdj\Videos\iot-mc2-kuzmenko` | Перехід у папку проєкту |
| `docker compose up -d` | Запуск Mosquitto та openHAB у Docker |
| `docker compose ps` | Перевірка, що контейнери `iot-mosquitto` та `iot-openhab` працюють (`Up`/`healthy`) |
| `python simulator\devices.py` | Основний симулятор датчиків і актуаторів (потужність, температура, освітленість, рух, обігрівач, світло). |
| `python simulator\devices.py --scenario spike` | Провокація аномального сплеску потужності (3500 Вт) для перевірки z-score |
| `python simulator\devices.py --scenario overload` | Провокація перевантаження (2800 Вт, 20 с) для правила Alarm / HeaterSet OFF |
| `python simulator\gps_tracker.py` | Запуск GPS-трекера |
| `docker compose logs --tail=50 openhab \| Select-String -Pattern "Anomaly\|Aggregates\|Geofence\|DataGap"` | Перевірка логів правил: аномалія, агрегати, геозона, пропуск даних |
| `docker compose logs --tail=30 mosquitto` | Перевірка підключень клієнтів до MQTT-брокера |
| `Ctrl+C` у вікні `gps_tracker.py` | Перевірка Last Will: статус трекера стає `offline` |
| `http://localhost:8080/basicui/app?sitemap=demo` | Відкриття Basic UI для перегляду показників, графіків і керування |