"""Read-only checks for Steam libraries, Proton prefixes and Vulkan."""

import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOTS = (
    ".local/share/Steam",
    ".steam/steam",
    ".var/app/com.valvesoftware.Steam/.local/share/Steam",
    ".var/app/com.valvesoftware.Steam/data/Steam",
    "snap/steam/common/.local/share/Steam",
)


def fields(path):
    pairs = re.findall(r'"([^"]+)"\s*"([^"]*)"', path.read_text(errors="replace"))
    return [(k.lower(), v.replace("\\\\", "\\")) for k, v in pairs]


def libraries(roots):
    seen = set()
    for root in roots:
        config = root / "steamapps/libraryfolders.vdf"
        paths = [root]
        if config.is_file():
            paths.extend(
                Path(v)
                for k, v in fields(config)
                if k == "path" and Path(v).is_absolute()
            )
        for path in paths:
            path = path.resolve()
            if path not in seen:
                seen.add(path)
                yield path


def inspect(roots, appid=None):
    rows = []

    def add(level, subject, note):
        rows.append({"level": level, "subject": str(subject), "note": note})

    found = False
    for lib in libraries(roots):
        apps = lib / "steamapps"
        if not apps.is_dir():
            add(
                "WARN",
                lib,
                "Missing steamapps. Check the drive mount and Steam Storage settings.",
            )
            continue
        free = shutil.disk_usage(apps).free / 2**30
        add(
            "WARN" if free < 5 else "OK",
            lib,
            f"{free:.1f} GiB free" + (". Low space for updates." if free < 5 else ""),
        )
        if not os.access(apps, os.W_OK):
            add("WARN", apps, "Not writable by this user. Verify mount and ownership.")
        tools = [
            p.name
            for p in (apps / "common").glob("Proton*")
            if (p / "proton").is_file()
        ]
        tools.extend(
            p.name
            for p in (lib / "compatibilitytools.d").glob("*")
            if (p / "compatibilitytool.vdf").is_file()
        )
        add(
            "INFO",
            "Compatibility tools",
            ", ".join(sorted(tools)) or "None detected in this library",
        )
        if not appid:
            continue
        manifest = apps / f"appmanifest_{appid}.acf"
        if not manifest.is_file():
            continue
        found = True
        data = dict(fields(manifest))
        name = data.get("name", appid)
        folder = data.get("installdir", "")
        if (
            not folder
            or Path(folder).name != folder
            or folder in (".", "..")
            or not (apps / "common" / folder).is_dir()
        ):
            add(
                "WARN",
                name,
                "Install directory missing or invalid. Check Steam's installed files.",
            )
        else:
            add("OK", name, "Game directory exists")
        prefix = apps / "compatdata" / appid / "pfx"
        if not prefix.exists():
            add(
                "INFO",
                name,
                "No local prefix. Normal before first launch or for native games.",
            )
        elif not (prefix / "system.reg").is_file() or not (prefix / "drive_c").is_dir():
            add(
                "WARN",
                prefix,
                "Incomplete prefix. Back up local saves before attempting repairs.",
            )
        else:
            add("OK", name, "Prefix contains drive_c and system.reg")
    if not roots:
        add("WARN", "Steam", "No default install found. Pass --steam PATH.")
    if appid and not found:
        add("WARN", appid, "Manifest not found in detected libraries.")
    return rows


def vulkan():
    try:
        result = subprocess.run(
            ["vulkaninfo", "--summary"],
            capture_output=True,
            check=False,
            text=True,
            timeout=12,
            errors="replace",
        )
    except FileNotFoundError:
        return ("INFO", "vulkaninfo unavailable. Install Vulkan Tools for this check.")
    except subprocess.TimeoutExpired:
        return ("WARN", "Probe timed out. Review graphics driver logs.")
    devices = re.findall(r"deviceName\s*=\s*(.+)", result.stdout)
    if result.returncode or not devices:
        return (
            "WARN",
            "No usable summary. Run vulkaninfo --summary to see driver errors.",
        )
    software = all(
        re.search("llvmpipe|lavapipe|swiftshader", d, re.IGNORECASE) for d in devices
    )
    return (
        "WARN" if software else "OK",
        ", ".join(devices)
        + (". Only software rendering detected." if software else ""),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("appid", nargs="?")
    parser.add_argument("--steam", type=Path, action="append")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--skip-vulkan", action="store_true")
    a = parser.parse_args()
    if a.appid and not re.fullmatch("[0-9]+", a.appid):
        parser.error("expected numeric Steam AppID")
    try:
        rows = inspect(
            a.steam or [Path.home() / r for r in ROOTS if (Path.home() / r).is_dir()],
            a.appid,
        )
        if not a.skip_vulkan:
            level, note = vulkan()
            rows.append({"level": level, "subject": "Vulkan", "note": note})
    except OSError as exc:
        parser.exit(1, f"{exc}\n")
    if a.json:
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            print("{level:5} {subject}  ·  {note}".format(**r))
    return 1 if any(r["level"] == "WARN" for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
