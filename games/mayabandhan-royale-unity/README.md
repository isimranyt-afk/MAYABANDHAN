# Battle Island Mobile — Unity source import

This folder contains the Unity 2022.3 LTS+ prototype source imported from [ebito-coder/battle-island-mobile](https://github.com/ebito-coder/battle-island-mobile).

## Current status and limitations

This is source code, not a compiled Android APK or WebGL build. The upstream project is a playable prototype with procedural placeholder geometry/art, not a finished production game with polished rigged characters or production assets. The existing MAYABANDHAN live game must remain available until a replacement build has been compiled and tested on actual devices.

MIT license and upstream attribution are retained. Brand adaptation target: Battle Island Mobile.

## Prepare the project

1. Install Unity **2022.3.20f1** (or a compatible Unity 2022.3 LTS patch).
2. Include the **WebGL Build Support** module for browser embedding. Include **Android Build Support**, Android SDK & NDK Tools, and OpenJDK if building an APK.
3. Open this folder (`games/mayabandhan-royale-unity`) as the Unity project.
4. Run **Battle Island Mobile → Prepare Build Scene** from the Unity menu. This creates `Assets/Scenes/Main.unity` and registers it in Build Settings. The same setup can be run headlessly with:
   `Unity -batchmode -quit -projectPath . -executeMethod MayabandhanBuildSetup.PrepareProject -logFile -`
5. Select the WebGL or Android platform in Build Profiles / Build Settings and build.

The generated entry scene contains a camera and directional light. `GameBootstrap` initializes the prototype world at runtime.

## Integration status

The MAYABANDHAN GAME button still opens the existing browser game. Do not switch it to this Unity source until a WebGL build is produced, served from the app, and verified in the embedded app browser. The source import by itself does not provide multiplayer server integration with MAYABANDHAN accounts or friend invitations.
