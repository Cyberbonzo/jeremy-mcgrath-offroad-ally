# Jeremy McGrath's Offroad for ROG Ally

An unofficial source kit for building the Xbox 360 arcade game from a personal copy. ReXGlue translates PowerPC code to C++ locally. The build produces a Windows x86-64 executable that runs through Proton on Bazzite and uses Vulkan for rendering.

**Bring your own game.** This repository contains the build configuration, host code, tools and tests. It excludes the game, generated translations, assets, runtime libraries, saves and SDK. Keep your input package and build output private.

## Changes

- 16:9 presentation at 1920 × 1080. A 960 × 540 logical scene uses 2× raster scaling on each axis. Target 60 FPS without frame generation. The launcher selects 16× anisotropic filtering and FXAA. Source art and videos retain their original detail.
- A racing line made of 13,068 separate 3D chevrons across seven courses. Depth testing places vehicles and scenery in front of the markers. Blue indicates room to accelerate, yellow and orange suggest easing off, and red suggests braking.
- Each course uses its fast AI route and reference times. The guide estimates speed from camera movement and smooths color changes. Jumps and changes of camera can affect the estimate. It is a driving aid, not a guaranteed fastest path.
- Local Arcade access to Chino Valley, camera adjustments for 15 vehicles and increased draw distance.
- Optional local driver name, persistent racing-line setting and backup rotation for the default offline profile.

## Supported input

Use the original **World XBLA LIVE package**, title ID `584111DA`. Extract the outer archive yourself. Pass the single, unmodified LIVE file to the tool. The tool checks the whole package before writing any game data.

| File | SHA-256 |
| --- | --- |
| Original LIVE package | `bf55698b97b84478440656cff03b33902fa4cc919a59c554c38051ac612e039a` |
| Extracted default.xex | `48c9dc01dabd8d48c341aaa988ed2dedb8a18089c1eb67fb12d9ebe04175a0d0` |

Other revisions are unsupported. The launcher uses the local content mask read from the verified input. It does not provide an account or online services.

## Build on Windows

Use a short path, a fresh checkout and an x64 Visual Studio developer shell. Install Python 3.11 with NumPy, CMake 3.25 or newer, Ninja, LLVM Clang with LLD, the Windows SDK and the MSVC C++ toolchain. Get [ReXGlue SDK v0.15.0](https://github.com/rexglue/rexglue-sdk/releases/tag/v0.15.0) for Windows AMD64. Set `REXSDK` to the extracted directory containing `bin/rexglue.exe`, `include` and `lib`.

Run these commands in PowerShell from the repository root. Stop at the first error. Keep Python assertions enabled. The steps use a clean generated tree and the pinned SDK. Start from a fresh checkout for another build.

```powershell
$env:REXSDK = 'C:\SDK\rexglue\win-amd64'
python -m pip install numpy
python unpack.py 'C:\Private\OriginalLIVEPackage'
& "$env:REXSDK\bin\rexglue.exe" codegen port/JMO_manifest.toml --ignore-stamp
python patch.py
.\build.cmd
python routes.py
python tuning.py
python mesh.py
python test-solid.py
python verify-mesh.py
python test-road.py
python stage.py
```

The patcher locates translated functions by address and checks the expected instructions. If it stops, check the package and SDK version. `stage.py` creates a new private `play` directory with the game, enhanced terrain, DLLs, executable and launcher. It refuses to overwrite an existing directory.

## Run on Bazzite

1. Copy the entire private `play` directory to a writable folder on the Ally. Keep the files together.
2. Install GE-Proton11-19 under Steam's compatibility tools or set `JMO_PROTON` to the full path of your Proton executable. The script uses Python 3 and flock.
3. Run `chmod +x jogar.sh` in that folder. Add `jogar.sh` to Steam as a non-Steam shortcut and set the working directory to that folder. Leave Steam's forced compatibility tool disabled for the script. The script starts Proton itself and keeps a separate `compatdata` directory.
4. Optionally create `driver.txt` beside the executable. Put 1–15 printable ASCII characters on the first line without a byte-order mark. For example, run `printf 'Racer\n' > driver.txt` before starting. This changes the local display name while retaining the profile ID. Remove the file to use the runtime default.

### Controls

| Input | Action |
| --- | --- |
| Left stick | Steer |
| RT / LT | Accelerate / brake or reverse |
| B / LB | Handbrake / boost |
| Y / X | Change camera / look back |
| View | Reset vehicle |
| Start | Pause |
| L3 while paused | Toggle Racing Line and store the setting in `line.cfg` |

### Controller vibration (v0.2.2)

The local player gets two-motor feedback during a race. The heavy motor responds to suspension travel, wheel impacts and abrupt speed loss. The light motor adds texture on bumps and responds to pronounced tire slip. No extra controller mapping is required.

The original vehicle files define force feedback limits even though the original game configuration disables the component. This port reads the active car's limits directly, including the impulse range (1–60), compression range (0.10–0.50), maximum pulse duration (0.75 seconds), motor percentages and tire slip range (0.80–1.00). The 15 vehicle definitions in the supported package share these settings. The mixer is new host code. It estimates slip from wheel rotation, tire radius and contact velocity, and combines suspension impulses with sudden speed loss to approximate collisions.

Version 0.2.2 recognizes all five vehicle class IDs in the supported game revision. The previous validation accepted only one class, which silenced both motors after switching to other classes. The four wheel checks and the bounds on vehicle parameters remain in place.

Version 0.2.1 boosts weak signals and holds short bumps and impacts a little longer. The output curve preserves silence at rest and caps both motors at your chosen intensity. The thresholds still come from the active vehicle.

Feedback defaults to **80%**. To change it, put one number from 0 to 100 in `rumble.cfg` next to `JMO.exe` and restart. Zero disables feedback. On the ROG Ally, try 100 for the strongest response. For example, `printf '55\n' > rumble.cfg` selects a softer setting. The setting applies to this game only.

The host sends XInput commands to slot 0. It stops them on pause, in menus, on focus loss and when vehicle data becomes invalid. A watchdog clears stale output if the frame callback stops running. If you use Steam Input, confirm that the per-game layout exposes an XInput controller with rumble enabled.

To test the mixer from a Visual Studio developer shell, run `cl /nologo /EHsc /std:c++20 feedback-test.cpp` followed by `.\feedback-test.exe`. The test uses synthetic wheel states, requires no game and checks valid and invalid vehicle IDs, steady travel, compression, slip, flight, touchdown, sudden speed loss and invalid input. It also checks that the output increases monotonically and respects the intensity setting. For in-game diagnostics, set `JMO_PERF=1` and look for `rumble` in `logs/guide.log`. A return status of zero indicates that XInput accepted the command. It cannot confirm the physical strength of the motors.

### Save data

The game writes progress at its own save points. `saveguard.py` backs up the profile, game statistics and header together. It keeps up to 20 snapshots and checks file sizes and a SHA-256 digest before restoring a missing save directory. It leaves an existing partial save untouched. It does not resume an interrupted race.

Before updating, close the game and back up the entire installation. Preserve `user`, `backups`, `compatdata`, `driver.txt` `line.cfg` and `rumble.cfg`. Achievements are stored separately under `user`.

## Verification and limits

The Xbox 360 game code is generated locally. The host still depends on the ReXGlue runtime. The tested target is the ROG Ally running Bazzite through GE-Proton, with an XInput controller. There is no native Linux build in this repository.

All seven Arcade courses were exercised on the handheld in ten-second driving samples. Camera updates averaged 59.995–60.008 Hz. The display samples showed 600–601 distinct images in ten seconds in a sampled region. These are short observations, not a full-race benchmark. The geometry test covers 836,352 face and edge samples along the seven routes. Two courses were retested after the final terrain clearance adjustment. The other five used the preceding height pass. Career completion and Xbox Live functionality have not been verified.

Set `JMO_PERF=1` to record swap timing in `logs/frames.csv` and racing-line diagnostics in `logs/guide.log`. The swap log reports the logical scene size. Check Vulkan raster scaling and the display resolution separately.

## Repository hygiene

Run `python audit.py` after staging changes. Only explicitly listed source files are accepted. Do not upload the generated C++, original data, geometry output, screenshots, SDK, executables, or local profiles. This independent project is unaffiliated with the game publisher or the ReXGlue team.
