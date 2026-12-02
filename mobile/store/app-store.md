# Apple App Store — listing and review package

The text fields (name, subtitle, description, keywords, promotional text) are in `DESCRIPTION.md`.

## App information
| Field | Value |
|---|---|
| Bundle ID | `org.acourtofrecord.app` |
| Primary category | Reference |
| Secondary category | Education |
| Age rating | 17+ (accounts require 18 or older; the questionnaire answers are below) |
| Support URL | `https://acourtofrecord.org/support` (page to be created) |
| Privacy policy URL | `https://acourtofrecord.org/privacy` (text pending — open item "Legal texts") |
| Copyright | © 2026 A Court of Record |
| Seller (developer account) | A Court of Record — an organization account needs the legal entity name, the EIN and a D-U-N-S number |

## Age-rating questionnaire (suggested answers)
- Medical/treatment information: None
- Profanity or crude humor: Infrequent/Mild (user posts on the community board)
- Mature/suggestive themes: Infrequent/Mild (court cases discuss crimes)
- Graphic violence: None · Gambling: None · Contests: None
- Unrestricted web access: No (the app opens only its own site)
- User-generated content: Yes — posts can be reported, users can be blocked, and posts are moderated
Result expected: 17+, which matches the site's 18+ rule.

## App Privacy ("nutrition label") — suggested answers
Data **linked to the user**, used for **App Functionality**, **not used for tracking**:
- Contact info: email address, phone number (paid tiers, for sign-in codes)
- User content: documents and photos uploaded or scanned, messages, community posts
- Identifiers: user ID, device push token
- Purchases: purchase history (plans are bought on the website)
Not collected: location, health, financial account numbers, contacts, browsing history, Social Security numbers.
Tracking: **No.** No advertising and no third-party analytics.

## Notes for the App Review team (paste into "App Review Information")
> OCR Pro Se Legal Resource is the law-library and case-organization app of A Court of Record Administrative Services, for people who represent themselves in court.
>
> Native features: (1) document scanning with VisionKit — court papers are photographed, straightened and added to the user's matter as a PDF (Matters → a matter → "Scan papers"); (2) push notifications for deadlines, session confirmations and matter updates; (3) Face ID / Touch ID app lock (Account → "Lock the app"); (4) adding deadlines and sessions to the device calendar (Deadlines → "Add to calendar").
>
> Community board: users accept written rules before posting; posts can be reported; users can block other users (Block button on each post); a moderator and a moderation bot remove posts that break the rules.
>
> Demo account: [email] / [password] — a paid-tier account with sample matters. [Create before submitting.]
>
> The app is a tool and states throughout that it is not a court, a law firm or a lawyer.

## Payments — decision needed before submission
Plans are subscriptions to digital content, which Apple normally requires to be sold through In-App Purchase. The apps are built so that **no purchase happens inside the app**: the plan buttons open the website in the phone's browser. Under the U.S. court ruling in *Epic v. Apple*, U.S. apps may link out to buy on the web; whether Apple may charge a commission on those purchases is back before the trial court (status as of April 2026; **VERIFY before submitting**). Options:
1. Keep the link-out to the website (built this way now).
2. Show plans in the app with no buy button ("multiplatform" approach: users sign in to what they bought elsewhere).
3. Add Apple In-App Purchase (Apple takes its commission; not built).

## Account deletion — decision needed before submission
Apple requires that any app that lets people create an account also lets them **start deleting that account inside the app** (Guideline 5.1.1(v)). The site's rule (GRAM, 2026-11-06) keeps the profile, contact information and signed agreements permanently. Apple allows keeping data that the law requires, but the account itself must be deletable. See the decision note in `mobile/README.md`.
