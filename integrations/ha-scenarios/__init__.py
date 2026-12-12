"""HA hosts the same scenario definitions and executes commands in the caller's context."""
import asyncio
import logging
import sqlite3

import voluptuous as vol
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.climate import ClimateEntityFeature
from .scenario_engine import ScenarioStore, execute

DOMAIN = "smartlogic_scenarios"
LOG = logging.getLogger(__name__)


def catalog(hass,user):
    result = {}
    for state in hass.states.async_all():
        domain = state.domain
        if not user.permissions.check_entity(state.entity_id, POLICY_READ):
            continue
        control = user.permissions.check_entity(state.entity_id, POLICY_CONTROL)
        if domain in ("light", "switch", "binary_sensor"):
            result[state.entity_id] = dict(title=state.name, options={"on":"Вкл.", "off":"Выкл."},
                                           read=True, write=control and domain != "binary_sensor")
        elif control and domain == "climate" and state.attributes.get("supported_features", 0) & ClimateEntityFeature.TARGET_TEMPERATURE:
            a = state.attributes
            unit = hass.config.units.temperature_unit
            result[state.entity_id] = dict(title=f"{state.name} · уставка, {unit}", write=True,
                                          min=a.get("min_temp",7), max=a.get("max_temp",35),
                                          step=a.get("target_temp_step",0.5))
    return result


async def async_setup(hass, config):
    store = await hass.async_add_executor_job(ScenarioStore, hass.config.path(".storage","smartlogic_scenarios.sqlite"))
    running = asyncio.Lock()

    @websocket_api.websocket_command({
        vol.Required("type"): DOMAIN + "/manage",
        vol.Required("op"): vol.In(["list","save","run","delete"]),
        vol.Optional("key"): vol.Any(None,str),
        vol.Optional("rev"): int, vol.Optional("scene"): dict,
    })
    @websocket_api.async_response
    async def manage(hass, connection, msg):
        op, key, rev = msg["op"], msg.get("key"), msg.get("rev")
        try:
            channels = catalog(hass,connection.user)
            admin = connection.user.is_admin
            if op in ('save','delete') and not admin:
                connection.send_error(msg['id'],'unauthorized','Для изменения сценариев войдите как администратор')
                return
            if op == "list":
                items = await hass.async_add_executor_job(store.list)
                if not admin:
                    items = [item for item in items if all(channels.get(step['channel'],{}).get(access)
                             for group,access in [('conditions','read'),('actions','write')] for step in item[group])]
                result = dict(items=items,channels=channels,editable=admin)
            elif op == "run":
                if running.locked():
                    raise ValueError("Уже выполняется сценарий")
                async with running:
                    scene = await hass.async_add_executor_job(store.load,key,rev)
                    def read(entity):
                        state = hass.states.get(entity)
                        return state.state if state and state.state in ("on","off") else None
                    async def write(entity,value):
                        state = hass.states.get(entity)
                        if not state or state.state in ("unknown","unavailable"):
                            raise ValueError("Нет связи с устройством")
                        domain = state.domain
                        service = "set_temperature" if domain == "climate" else "turn_"+value
                        data = {"entity_id":entity}
                        if domain == "climate":
                            data["temperature"] = value
                        await hass.services.async_call(domain,service,data,blocking=True,context=connection.context(msg))
                    result = await execute(scene,channels,read,write)
            else:
                await hass.async_add_executor_job(store.change,op,key,rev,msg.get("scene"),channels)
                result = {}
            connection.send_result(msg["id"], result)
        except (ValueError,TypeError) as err:
            connection.send_error(msg["id"],"invalid_scenario",str(err))
        except (sqlite3.Error,OSError):
            LOG.exception("Scenario storage unavailable")
            connection.send_error(msg["id"],"storage_error","Хранилище сценариев недоступно")
    websocket_api.async_register_command(hass,manage)
    return True
