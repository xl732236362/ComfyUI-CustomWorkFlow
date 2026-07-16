"""Install the verified model set used by the pixel game asset workflow."""

from pathlib import Path
import sys


_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from game_asset_api.model_manifest import MODEL_SPECS, install


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    for spec in MODEL_SPECS:
        install(spec, root)


if __name__ == "__main__":
    main()
