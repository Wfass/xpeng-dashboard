# Native Map Sender prototype

This prototype inspects the live ICM image request and can submit one JPEG to the factory `xp_shared_memory` navigation-image channel.

## Verified scope

- Reads `Need`, requested width/height, FPS and format from `xp_vehicle`.
- Requires a decodable JPEG no larger than 5 MiB.
- `--send` checks vehicle speed and P gear immediately before submitting.
- `--allow-size-mismatch` permits a one-frame receiver-path experiment when the JPEG dimensions differ from ICM's current request.

## Current vehicle findings

The connected E28 currently requests 660×660 at 5 fps (Format 2). A 1280×720 OEM-map crop was submitted once through channel `0x2170161d` while stationary in P. The shared-memory call returned successfully. The physical instrument's display of that frame has not been independently verified; this does not change the ICM request or create a sustained 1280×720 stream.

`MiniMapService`'s `ACTION_DISPLAY_SIZE_CHANGE` is not a stream-size control. It changes map zoom scale (using the width value and ignoring height), so this prototype does not expose it as a size command.

## Build and use

Run `bash build.sh` to create `build/native-map-sender.jar` for Android 9/API 28+.

```sh
adb push build/native-map-sender.jar /data/local/tmp/native-map-sender.jar
adb shell 'CLASSPATH=/data/local/tmp/native-map-sender.jar:/system/framework/android.car.jar app_process /system/bin NativeMapSender --inspect /data/local/tmp/frame.jpg'
adb shell 'CLASSPATH=/data/local/tmp/native-map-sender.jar:/system/framework/android.car.jar app_process /system/bin NativeMapSender --send /data/local/tmp/frame.jpg'
```

The mismatch override is deliberately explicit. It only submits a single frame; the factory 660×660 sender continues running and will overwrite it. This is not a map renderer and does not run at boot. A persistent higher-resolution feed requires an authorized way for ICM to request a larger surface and the factory renderer to rebuild against that request, then confirmation on the physical cluster.
