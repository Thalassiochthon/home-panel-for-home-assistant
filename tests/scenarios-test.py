"""Portable definition lifecycle, guarded and partial runs, stale edits, and packaged WB adapter."""
import asyncio
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"modules/scenarios"), str(ROOT/"integrations/wiren-board")]
# Exercise the real adapter with an offline WB host.
host = ModuleType("wb_mqtt")
host.STAND_SITE = True
host.state = lambda: {}
host.command = lambda key, value: None
sys.modules["wb_mqtt"] = host
import wb_scenarios as wb
from scenario_engine import ScenarioStore, Stale, execute, validate

scene = dict(name="Начало рабочего дня", conditions=[dict(channel="Presence",value="on")],
             actions=[dict(channel="light",value="on"),dict(channel="Setpoint",value=23.5)])

class Scenarios(unittest.TestCase):
    def test_persist_update_stale_delete(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"db"
            db = ScenarioStore(path)
            key = db.change("save", None,0,scene,wb.catalog())
            other = ScenarioStore(path)
            self.assertEqual(other.load(key,1),scene)
            updated = dict(scene, name="День")
            other.change("save",key,1,updated,wb.catalog())
            with self.assertRaises(Stale):
                db.change("delete",key,1,None,wb.catalog())
            with self.assertRaises(Stale):
                db.load(key,1)
            self.assertEqual(db.list()[0],dict(updated,id=key,rev=2))
            db.change("delete",key,2,None,wb.catalog())
            self.assertEqual(other.list(),[])

    def test_unavailable_guard_and_actions(self):
        for changes in [dict(actions=[]),dict(actions=[dict(channel="Setpoint",value=23.1)]),
                        dict(actions=[dict(channel="Presence",value="off")]),
                        dict(actions=[dict(channel="missing",value="on")])]:
            with self.assertRaises(ValueError):
                validate(dict(scene,**changes),wb.catalog())
        writes=[]
        async def send(key,value):
            writes.append((key,value))
            if key=="Setpoint": raise RuntimeError()
        for value in [None,"off"]:
            if value is None:
                with self.assertRaisesRegex(ValueError,"Нет данных"):
                    asyncio.run(execute(scene,wb.catalog(),lambda k:value,send))
            else:
                self.assertIn("не выполнено",asyncio.run(execute(scene,wb.catalog(),lambda k:value,send))["message"])
        self.assertEqual(writes,[])
        with self.assertRaisesRegex(ValueError,"шаге 2"):
            asyncio.run(execute(dict(scene,actions=scene["actions"]*2),wb.catalog(),lambda k:"on",send))
        self.assertEqual(writes,[("light","on"),("Setpoint",23.5)])

    def test_wb_routing(self):
        with patch.object(wb.wb_mqtt,"state",return_value=dict(online=True,rule=True,values={"Presence":"1"})), patch.object(wb.wb_mqtt,"command") as command:
            self.assertIn("2",wb.run(scene)["message"])
            self.assertEqual([c.args for c in command.call_args_list],[("light",1),("Setpoint",23.5)])

if __name__=="__main__":
    unittest.main()
