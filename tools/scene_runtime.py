"""Apply B41 after the pinned B40 adapters, before packaging the Vita app."""
from pathlib import Path
import shutil
import sys

from cortex_a9 import edit


def main(root):
    vita = root / "vita"
    for name in ("cpu_faces.h", "scene_budget.h"):
        shutil.copyfile(Path(__file__).with_name(name), vita / name)
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        path = vita / name
        text = path.read_text()
        if "B40" not in text:
            raise RuntimeError(f"Missing B40 anchor in {path}")
        path.write_text(text.replace("B40-VitaRuntime", "B41-Scene").replace("B40", "B41"))
    edit(vita / "CMakeLists.txt", '"00.40"', '"00.41"')
    with (vita / "render.cfg").open("a") as cfg:
        cfg.write("\ncpu_face_batch=1\nlight_span=1\nview_record_stable=1\nhud_names=1\nlight_revisit=1\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
