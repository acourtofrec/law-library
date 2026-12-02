# OCR Pro Se Legal Resource — iPhone and Android apps

The apps are a native shell around the live website (`https://acourtofrecord.org`), built with
Capacitor 9. One set of pages serves the website, iPhone and Android, so every fix to the site reaches
the apps at once. Store updates are needed only when native code changes.

**Native features** (what makes these real apps, and what Apple's review requires):
| Feature | Where in the app | Plugin |
|---|---|---|
| Document scanner — photograph court papers, straightened, saved as one PDF into the matter | Matters → a matter → **Scan papers** | `@capgo/capacitor-document-scanner` (VisionKit / ML Kit) |
| Push alerts — deadlines, session confirmations, matter updates, approval alerts | automatic after sign-in | `@capacitor/push-notifications` + Firebase |
| App lock — Face ID / Touch ID / fingerprint | Account → **Lock the app** | `@capgo/capacitor-native-biometric` |
| Calendar — add deadlines and sessions | Deadlines / Special master → **Add to calendar** | `@ebarooni/capacitor-calendar` (website: downloads an .ics file) |
| Purchases open the website in the phone's browser | Pricing | `@capacitor/browser` |

The website code for these lives in `frontend/lib/native.ts` and `frontend/components/NativeBridge.tsx`;
it does nothing on the ordinary website.

## What you need
| For | Needed |
|---|---|
| Both | Node.js 24 or newer; the website live at its domain |
| Android | Android Studio (Windows, Mac or Linux); a Google Play developer account (organization) |
| iPhone | A Mac with a current Xcode (VERIFY the version Capacitor 9 requires) or a cloud Mac build service; an Apple Developer Program account (organization: EIN + D-U-N-S number) |
| Push alerts | A free Firebase project (console.firebase.google.com) |

## One-time setup
1. `cd mobile && npm install`
2. App icons and splash screens from `resources/icon.png` and `resources/splash.png`:
   `npx @capacitor/assets generate --iconBackgroundColor '#1f2f4f' --splashBackgroundColor '#f6f1e6'`
3. **Firebase (push alerts):**
   - Create a Firebase project; add an Android app with package `org.acourtofrecord.app`; download
     `google-services.json` into `mobile/android/app/`.
   - Add an iOS app with bundle ID `org.acourtofrecord.app`; download `GoogleService-Info.plist` into
     `mobile/ios/App/App/`; in Apple Developer → Keys, create an APNs key and upload it in Firebase →
     Project settings → Cloud Messaging.
   - Firebase → Project settings → Service accounts → **Generate new private key**. Put the JSON on the server
     (for example `/srv/secrets/fcm.json`, mounted into the backend) and set `FCM_PROJECT_ID` and
     `FCM_SERVICE_ACCOUNT_FILE` in `.env`.
   - These files hold keys: never commit them.
4. `npx cap sync` (copies settings and plugins into both native projects).

## Android: build and submit
1. `npx cap open android` (opens Android Studio).
2. Build → Generate Signed App Bundle → create an upload key (**keep it safe; losing it blocks updates**).
3. Play Console → create the app → fill the listing from `store/DESCRIPTION.md` and `store/google-play.md`
   → upload the `.aab` to an internal test track → test on a phone → promote to production.

## iPhone: build and submit (on a Mac)
1. `npx cap open ios` (opens Xcode).
2. Signing & Capabilities → choose the team; add **Push Notifications** and **Background Modes → Remote
   notifications**.
3. Product → Archive → Distribute App → App Store Connect.
4. App Store Connect → create the app → fill the listing from `store/DESCRIPTION.md` and
   `store/app-store.md` → TestFlight test → Submit for Review.

## Decisions needed from GRAM before submission
1. **App name.** "OCR Pro Se Legal Resource" (as given 2026-12-01). The phone's home screen shows about
   12 characters, so the icon label will read "OCR Pro Se" unless a shorter label is chosen.
2. **Account deletion (both stores require it).** Apple Guideline 5.1.1(v) and Google Play require that a
   user can start deleting their account from inside the app (Google also requires a web link). The site
   currently keeps the profile, contact information and signed agreements permanently (GRAM, 2026-11-06).
   The stores allow keeping records the law requires, but the account itself must be deletable. Options:
   (a) deletion closes the account and removes everything except the signed agreements and the payment
   records (kept as legal records); (b) keep the current rule and publish only the installable website,
   not store apps.
3. **Payments in the apps** — link-out to the website (built), plans shown without buy buttons, or Apple /
   Google in-app purchase. See `store/app-store.md`.
4. **Store developer accounts** — which entity enrolls (A Court of Record or the Church), and the
   D-U-N-S number.

## Testing against a non-live address
`CAP_SERVER_URL=http://10.10.0.12:3000 npx cap sync` points the apps at another server (for example the
site on the local network before the domain is live). Run `npx cap sync` again without it before release.
