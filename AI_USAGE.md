# AI_USAGE.md

**Інструмент:** DeepSeek

**Мета використання:**
- діагностика помилок TLS/Mosquitto та openHAB MQTT Bridge (`NoSuchAlgorithmException`);
- допомога з синтаксисом правил openHAB (фільтрація, агрегати, z-score, геозона);
- підготовка структури README.md, PRODUCT.md та цього файлу.

**Ключові промпти:**
- чому MQTT Bridge в openHAB падає з `java.security.NoSuchAlgorithmException: Algorithm is missing` і як під'єднати TLS до Mosquitto;
- як зробити Items для min/max/avg за годину з rrd4j та два графіки в sitemap;
- як реалізувати виявлення аномалій потужності методом z-score (3σ) у Rules DSL;
- як передати GPS-координати в Location Item через MQTT/JSONPath та порахувати відстань/геозону за формулою гаверсинуса;
- скласти README, PRODUCT.md, AI_USAGE.md за вимогами МК2.

**Що увійшло до роботи:**
- каркас правил `automation.rules` (фільтр, агрегати, аномалія) та `geofence.rules`;
- шаблони документів README.md, PRODUCT.md, AI_USAGE.md;
- приклад `.gitignore` для виключення `openhab/userdata/` і ключів.

**Власне доопрацювання та перевірка:**
- згенеровано TLS-сертифікати через alpine/openssl, налаштовано `mosquitto.conf`, `passwd`, `aclfile`;
- сценарій `spike` у `devices.py` та код `gps_tracker.py`;
- виправлено під'єднання openHAB: вимкнено certificate pinning, прописано `certificate="/openhab/certs/ca.crt"`;
- виправлено проблему з JS-трансформацією для Location: розбір JSON винесено в правило з `transform("JSONPATH", ...)`, а в UI додано `String PhoneCoords`;
- перевірено роботу правил у Basic UI та логах: значення потужності/температури, агрегати, `PowerAnomaly`, `PowerStale`, `GeofenceState`, `PhoneStatus`;
- перевірено, що UUID/Secret та `.env` не потрапляють у git;
- підібрано пороги аномалії (`sd > 80`, `cur > 1800`, `3σ`) під реальний діапазон симулятора.