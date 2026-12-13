"""Apply B40 after the pinned B39 adapters, before packaging the Vita app."""
from pathlib import Path
import shutil
import sys

from cortex_a9 import edit


def main(root):
    vita = root / "vita"
    shutil.copyfile(Path(__file__).with_name("mesh_stream.h"), vita / "mesh_stream.h")
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        path = vita / name
        text = path.read_text()
        if "B39" not in text:
            raise RuntimeError(f"Missing B39 anchor in {path}")
        path.write_text(text.replace("B39-FrameBudget", "B40-VitaRuntime").replace("B39", "B40"))
    edit(vita / "CMakeLists.txt", '"00.39"', '"00.40"')
    with (vita / "render.cfg").open("a") as cfg:
        cfg.write("\nmesh_stream=1\nlight_overlap=1\nlight_reuse=1\nlight_fixed_cache=1\natlas_compare=1\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
