"""Create a per-checkout hotspot key once. Never log the key."""
from pathlib import Path
import secrets


def create_key(project):
    target = Path(project) / "src" / "secrets.h"
    if not target.exists():
        with target.open("x", encoding="ascii") as output:
            output.write('#define ANALYZER_PASSWORD "' + secrets.token_hex(10) + '"\n')


if __name__ == "__main__":
    create_key(Path(__file__).parent)
