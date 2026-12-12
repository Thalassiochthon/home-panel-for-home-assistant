"""Package the HA integration and the WB scenario module from one source revision."""
from zipfile import ZipFile, ZIP_DEFLATED
import json
from build_ha_scenarios import ADAPTER, ROOT, SHARED, build as build_home

def build():
    build_home()
    version = json.loads((ADAPTER/"manifest.json").read_text())["version"]
    out = ROOT/"dist"
    wb = ROOT/"integrations/wiren-board"
    target = out/f"SmartLogic-WB-Scenarios-{version}.zip"
    with ZipFile(target, "w", compression=ZIP_DEFLATED) as bundle:
        bundle.write(SHARED/"scenario_engine.py", "scenario_engine.py")
        bundle.write(wb/"wb_scenarios.py", "wb_scenarios.py")
        bundle.writestr("scenarios.js",(SHARED/"editor.js").read_bytes()+b"\n"+(wb/"editor.js").read_bytes())
    for archive, engine, ui in [
        (target,"scenario_engine.py","scenarios.js"),
        (out/f"SmartLogic-HA-Scenarios-{version}.zip","custom_components/smartlogic_scenarios/scenario_engine.py","www/smartlogic/scenarios.js"),
    ]:
        with ZipFile(archive) as bundle:
            if (bundle.read(engine)!=(SHARED/"scenario_engine.py").read_bytes()
                    or not bundle.read(ui).startswith((SHARED/"editor.js").read_bytes()+b"\n")):
                raise RuntimeError(f"Shared sources differ in {archive.name}")
    print(target)

if __name__ == "__main__":
    build()
