# Google Play — listing and review package

The text fields (title, short description, full description) are in `DESCRIPTION.md`.

## Store settings
| Field | Value |
|---|---|
| Package name | `org.acourtofrecord.app` |
| App category | Books & Reference |
| Tags | Legal, Reference, Education |
| Contains ads | No |
| Content rating | IARC questionnaire — expected Mature 17+ / PEGI 16 (user posts; court cases discuss crimes) |
| Target audience | 18 and over only (not designed for children) |
| Privacy policy URL | `https://acourtofrecord.org/privacy` (text pending) |
| Account deletion URL | `https://acourtofrecord.org/account/delete` — **required by Google Play**; see the decision note in `mobile/README.md` |
| Developer account | Organization account for A Court of Record (D-U-N-S number required for organizations) |

## Data safety form — suggested answers
- Data collected: email address; phone number; user IDs; photos and files (documents scanned or uploaded); messages and posts; app interactions needed to run the service; device push token.
- Shared with third parties: No (push alerts pass through Firebase Cloud Messaging as a service provider).
- Encrypted in transit: Yes. Users can request deletion: per the deletion decision.
- Used for: App functionality, account management. Not used for advertising or analytics.

## App access (for Google's reviewers)
Provide a demo account with sample matters, as for Apple.

## Payments
Google Play requires its own billing for digital subscriptions bought in the app, with exceptions that have changed after *Epic v. Google* (**VERIFY the current U.S. rules before submitting**). The app makes no purchases inside the app; plan buttons open the website in the browser.

## Permissions declared (AndroidManifest.xml)
Internet; notifications (alerts); biometric (app lock); read/write calendar (add deadlines); camera (document scanning).
