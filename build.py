"""Prepare the OrcaSlicer catalog upload files for Windows x64."""

from pathlib import Path
from shutil import copyfile


def main():
    root = Path(__file__).resolve().parent
    output = root / "dist"
    output.mkdir(exist_ok=True)

    files = {
        "resin_supports_port.py": "resin_supports_port_win_x86_64.py",
        "resin-pin-supports.png": "resin-pin-supports.png",
        "LICENSE": "LICENSE",
    }
    for source_name, output_name in files.items():
        artifact = output / output_name
        copyfile(root / source_name, artifact)
        print(artifact)


if __name__ == "__main__":
    main()