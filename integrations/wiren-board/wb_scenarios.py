"""Scenario channels reuse the WB panel's validated MQTT commands."""
import asyncio
import threading
import wb_mqtt
from scenario_engine import execute

running = threading.Lock()
ON_OFF = {"on": "Включено", "off": "Выключено"}

def catalog():
    switches = {"light": "Офис · основной свет"}
    if wb_mqtt.STAND_SITE:
        switches.update(dict(K1="Кухня · свет", K2="Спальня · свет", K3="Гостиная · свет",
                             K4="Ванная · свет", K5="Детская · свет", K6="Прихожая · свет",
                             bedLED="Спальня · LED", livingRGB="Гостиная · RGB"))
    fields = {k: dict(title=v, options=ON_OFF, read=True, write=True) for k,v in switches.items()}
    fields["Presence"] = dict(title="Офис · присутствие", options={"on":"Есть люди","off":"Никого"}, read=True)
    fields["Setpoint"] = dict(title="Офис · уставка кондиционера, °C", min=18,max=28,step=0.5,write=True)
    return fields

def run(scene):
    if not running.acquire(blocking=False):
        raise ValueError("Уже выполняется сценарий")
    try:
        snapshot = wb_mqtt.state()
        if not snapshot["online"]:
            raise ValueError("Нет связи с MQTT")
        def read(key):
            if key == "Presence" and not snapshot["rule"]:
                return None
            return {"0":"off","1":"on"}.get(snapshot["values"].get(key))
        async def write(key,value):
            wb_mqtt.command(key, {"on":1,"off":0}.get(value,value))
        return asyncio.run(execute(scene, catalog(), read, write))
    finally:
        running.release()
