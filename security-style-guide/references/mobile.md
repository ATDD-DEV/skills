# Mobile apps

Read `SKILL.md` first. The phone belongs to someone else, may be lost, and runs other apps next to yours. And an installed
version stays in use for months: you can't take back what you shipped.

## What is in the app is public

Anyone can unpack an app and read its text, files and addresses. Obfuscation renames things; it hides no secret.

- No API secret, admin address or test login in the app, its assets or its build settings (`--dart-define` included).
- A service that needs a secret key is called by your server, not by the app.
- The signing key stays out of Git, with a copy in a safe place, and few people hold it.

## What the app keeps on the phone

| What | Where |
|---|---|
| Tokens, keys, anything that signs someone in | The system's protected storage: Keychain on iOS, a Keystore-backed store on Android. In Flutter, `flutter_secure_storage` |
| Settings such as the language or theme | `SharedPreferences`, `UserDefaults` |
| Personal or business data for offline use | The app's private folder, only what offline use needs. Encrypt it if a lost phone would hurt someone |
| Passwords | Nowhere. Keep a token that can be cancelled |

- **Android backs up app data by default.** Keep the file with the tokens out of it with `dataExtractionRules` (Android 12
  and later) and `fullBackupContent` (before), or set `allowBackup="false"`. Restored tokens can't be decrypted on another
  phone anyway, which can crash the app at the start.
- iOS can keep Keychain items after the app is deleted. Clear them at the first start after an install.
- Android's `EncryptedSharedPreferences` is deprecated: don't start new code on it.
- **Signing out** cancels the token on the server and deletes the token and that person's data on the phone.

## Ways into the app

- **Links that open the app** can come from anyone. Check every value in them, and never pay, delete or sign in from a
  link without asking. Use verified links (Android App Links, iOS Universal Links): another app can claim a custom scheme
  such as `myapp://`, so never send a token through one.
- **Android components:** write `android:exported` on every one, and `false` unless other apps must open it.
- **Notifications** show on a locked screen. "You have a new message", not the message, when it is private.
- **Web views** load only your own addresses over HTTPS. A page inside one must not reach the app's functions unless it is yours.

## Talking to the server

- HTTPS only. Android 9 and later and iOS already refuse plain HTTP by default: an exception for a test server goes in the
  debug build only.
- Never accept every certificate to get past an error (`badCertificateCallback` that returns `true`). Fix the certificate.
- Pinning a certificate can lock every user out when it is renewed. Do it only if the risk is worth it, with a spare pin.
- The server doesn't trust the app: a price, a role or "is premium" that the app sends is a wish, not a fact.
- Plan for old versions: the server can ask a version that is no longer safe to update.

## On the screen

- Fingerprint and face unlock protect the phone's copy. The server still needs its own proof, a token.
- Hide screens with sensitive data from screenshots and the app switcher, where it matters (`FLAG_SECURE` on Android).
- Ask for a permission when the feature needs it, say why, and keep working without it when possible.
- `print` and `debugPrint` also write in release builds. Keep them to debug, with no tokens or personal data in either.

## Before a release

- Test the release build itself, not the debug one.
- Unpack it, or search it for `http://`, `key`, `secret` and test addresses.
- Sign out and look at what is left on the phone. Sign in as someone else: is anything of the first person still there?

More depth: [OWASP MASVS](https://mas.owasp.org/MASVS/), the reference for mobile apps.
