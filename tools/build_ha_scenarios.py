"""Build the HA card and integration from the same editor and engine as the WB package."""
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "integrations/ha-scenarios"
SHARED = ROOT / "modules/scenarios"

def build():
    version = json.loads((ADAPTER/"manifest.json").read_text())["version"]
    dest = ROOT / "dist" / f"SmartLogic-HA-Scenarios-{version}.zip"
    dest.parent.mkdir(exist_ok=True)
    with ZipFile(dest,"w",compression=ZIP_DEFLATED) as out:
        for name in ("manifest.json","__init__.py"):
            out.write(ADAPTER/name, "custom_components/smartlogic_scenarios/"+name)
        out.write(SHARED/"scenario_engine.py","custom_components/smartlogic_scenarios/scenario_engine.py")
        out.writestr("www/smartlogic/scenarios.js",(SHARED/"editor.js").read_text()+"\n"+(ADAPTER/"card.js").read_text())
        out.write(ADAPTER/"README.md","README.md")
    print(dest)

if __name__ == "__main__":
    build()
