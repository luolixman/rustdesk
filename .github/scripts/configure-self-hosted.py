"""Apply the fork's public server defaults after checking out hbb_common."""

import base64
import json
import re
from pathlib import Path


def configure(source: str, profile: dict) -> str:
    if len(base64.b64decode(profile["public_key"], validate=True)) != 32:
        raise ValueError("The RustDesk public key must decode to 32 bytes")
    for name in ("id_server", "relay_server"):
        if not re.fullmatch(r"[A-Za-z0-9.-]+", profile[name]):
            raise ValueError(f"{name} must be a hostname without a scheme or path")
    for name in ("id_port", "relay_port"):
        if not isinstance(profile[name], int) or not 1 <= profile[name] <= 65535:
            raise ValueError(f"Invalid {name}")

    defaults = {
        "custom-rendezvous-server": f'{profile["id_server"]}:{profile["id_port"]}',
        "relay-server": f'{profile["relay_server"]}:{profile["relay_port"]}',
        "key": profile["public_key"],
    }
    entries = ",\n".join(
        f"        ({json.dumps(key)}.to_owned(), {json.dumps(value)}.to_owned())"
        for key, value in defaults.items()
    )
    replacements = [
        (
            r"pub const RENDEZVOUS_SERVERS: &\[&str\] = &\[[^;]*;",
            f'pub const RENDEZVOUS_SERVERS: &[&str] = &[{json.dumps(defaults["custom-rendezvous-server"])}];',
        ),
        (
            r'pub const RS_PUB_KEY: &str = "[^"]*";',
            f'pub const RS_PUB_KEY: &str = {json.dumps(profile["public_key"])};',
        ),
        (
            r"pub static ref DEFAULT_SETTINGS: RwLock<HashMap<String, String>> = Default::default\(\);",
            "pub static ref DEFAULT_SETTINGS: RwLock<HashMap<String, String>> = "
            f"RwLock::new(HashMap::from([\n{entries}\n    ]));",
        ),
    ]
    for pattern, replacement in replacements:
        source, count = re.subn(pattern, lambda _: replacement, source)
        if count != 1:
            raise RuntimeError(f"Expected one upstream configuration anchor, got {count}: {pattern}")
    return source


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    profile = json.loads((root / ".github/self-hosted.json").read_text())
    path = root / "libs/hbb_common/src/config.rs"
    path.write_text(configure(path.read_text(), profile))
    print("Embedded public server defaults:")
    print(json.dumps(profile, indent=2))
