# Proton Doctor

Run a read-only Linux preflight before troubleshooting a Steam game. Python 3.10+ is enough. Vulkan Tools enables the optional GPU probe.

```sh
python3 doctor.py
python3 doctor.py 620
python3 doctor.py --steam /mnt/Games/SteamLibrary --skip-vulkan --json
python3 -m unittest
```

Pass a numeric Steam AppID to inspect the game directory and local Wine prefix. The tool reads common native, Snap and Flatpak Steam locations and follows modern libraryfolders.vdf paths. Repeat --steam to override discovery with multiple roots.

Warnings return exit status 1. A missing prefix alone is informational. The 5 GiB low-space threshold is a heuristic. Host Vulkan detection does not guarantee 32-bit or sandbox support. The manifest parser handles ordinary quoted fields, not arbitrary Valve KeyValues syntax. Reports can include personal paths. No files are repaired or removed.
