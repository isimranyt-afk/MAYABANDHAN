# MAYABANDHAN Android app

This is the installable Android application for **Love Is Everything / MAYABANDHAN**.

- Package: `com.mayabandhan.app.installfix`
- Minimum Android: Android 6.0 (API 23)
- The native Android shell opens the live HTTPS service at `https://mayabandhan.onrender.com`.
- The web app's existing account, chat, saved data, language, and server-backed features remain on the same Render service.
- Native Android speech recognition is bridged into the app; microphone permission is requested when voice input is used.
- HTML file upload controls use the Android document picker.
- Launcher artwork is included at `app/src/main/res/drawable-nodpi/love_logo.webp`.

Every successful build publishes a directly downloadable APK at the repository's **latest GitHub Release**:
`https://github.com/isimranyt-afk/MAYABANDHAN/releases/latest/download/MAYABANDHAN-Android.apk`

The APK is currently built as a debug-signed installable APK for direct testing/distribution. Android may ask you to allow installation from the browser or file manager.