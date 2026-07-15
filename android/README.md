# Mana Koratlagudem Android

Native Kotlin/Jetpack Compose client for the live Mana Koratlagudem community network.

## Supported flows

- Create an account, sign in, retain the session, and sign out.
- Edit persistent name, bio, village location, and profile photo.
- Publish real posts and 24-hour stories with optional photo/video media.
- Browse the live feed, explore/search, village categories, and video reels.
- Like, save, comment, follow, share, report, and delete owned posts.
- Receive notifications and exchange persistent direct messages.
- View live member profiles, post grids, follower counts, saved posts, and dark mode.

No sample accounts, seeded feed, or fabricated interaction counts are bundled.

## API endpoint

The default endpoint is:

```text
https://mana-koratlagudem.onrender.com
```

Override it during a build with the `MANA_API_BASE_URL` Gradle property or environment variable.

```powershell
$env:MANA_API_BASE_URL='https://your-render-service.onrender.com'
./gradlew assembleDebug
```

## Build

Open this folder in Android Studio with JDK 17 and Android SDK 35, or run:

```powershell
./gradlew assembleDebug
```

The app requires Android 8.0/API 26 or newer.
