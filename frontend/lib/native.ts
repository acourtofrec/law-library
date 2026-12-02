"use client";
// Phone features, used only when the website runs inside the iPhone / Android app.
// On the ordinary website every function here either does nothing or falls back
// (calendar -> downloadable .ics file).
import { Capacitor } from "@capacitor/core";
import { api } from "./api";

export const isNativeApp = () => typeof window !== "undefined" && Capacitor.isNativePlatform();
export const platform = () => (typeof window !== "undefined" ? Capacitor.getPlatform() : "web");

// ---------------- Document scanner ----------------
/** Opens the phone's document camera; returns one PDF made from the scanned pages. */
export async function scanToPdf(): Promise<File | null> {
  const { DocumentScanner } = await import("@capgo/capacitor-document-scanner");
  const r: any = await DocumentScanner.scanDocument({ responseType: "base64", letUserAdjustCrop: true } as any);
  if (r?.status === "cancel" || !r?.scannedImages?.length) return null;
  const pages = r.scannedImages.map((b64: string) => Uint8Array.from(atob(b64.replace(/^data:.*?,/, "")), (c) => c.charCodeAt(0)));
  const stamp = new Date().toISOString().slice(0, 16).replace(/[:T]/g, "-");
  return new File([jpegsToPdf(pages)], `Scan ${stamp}.pdf`, { type: "application/pdf" });
}

function jpegSize(b: Uint8Array): [number, number] {
  let i = 2;
  while (i < b.length) {
    if (b[i] !== 0xff) { i++; continue; }
    const m = b[i + 1];
    const len = (b[i + 2] << 8) + b[i + 3];
    if (m >= 0xc0 && m <= 0xcf && m !== 0xc4 && m !== 0xc8 && m !== 0xcc) {
      return [(b[i + 7] << 8) + b[i + 8], (b[i + 5] << 8) + b[i + 6]];
    }
    i += 2 + len;
  }
  return [1700, 2200];
}

/** Minimal PDF writer: each JPEG becomes one letter-width page. */
function jpegsToPdf(pages: Uint8Array[]): Blob {
  const enc = new TextEncoder();
  const parts: (Uint8Array | string)[] = [];
  const offsets: number[] = [];
  let pos = 0;
  const push = (x: Uint8Array | string) => { parts.push(x); pos += typeof x === "string" ? enc.encode(x).length : x.length; };
  const obj = (n: number) => { offsets[n] = pos; };
  push("%PDF-1.4\n");
  const n = pages.length;
  const kids = pages.map((_, k) => `${3 + k * 3} 0 R`).join(" ");
  obj(1); push("1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n");
  obj(2); push(`2 0 obj<</Type/Pages/Count ${n}/Kids[${kids}]>>endobj\n`);
  pages.forEach((jpg, k) => {
    const [w, h] = jpegSize(jpg);
    const pw = 612, ph = Math.round((612 * h) / w);
    const p = 3 + k * 3, img = p + 1, content = p + 2;
    const draw = `q ${pw} 0 0 ${ph} 0 0 cm /Im0 Do Q`;
    obj(p); push(`${p} 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 ${pw} ${ph}]/Resources<</XObject<</Im0 ${img} 0 R>>>>/Contents ${content} 0 R>>endobj\n`);
    obj(img); push(`${img} 0 obj<</Type/XObject/Subtype/Image/Width ${w}/Height ${h}/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode/Length ${jpg.length}>>stream\n`);
    push(jpg); push("\nendstream endobj\n");
    obj(content); push(`${content} 0 obj<</Length ${draw.length}>>stream\n${draw}\nendstream endobj\n`);
  });
  const total = 3 + n * 3;
  const xref = pos;
  let x = `xref\n0 ${total}\n0000000000 65535 f \n`;
  for (let k = 1; k < total; k++) x += `${String(offsets[k]).padStart(10, "0")} 00000 n \n`;
  push(x + `trailer<</Size ${total}/Root 1 0 R>>\nstartxref\n${xref}\n%%EOF`);
  return new Blob(parts as BlobPart[], { type: "application/pdf" });
}

// ---------------- Push notifications ----------------
/** Ask permission once signed in, then register this phone for alerts. Tapping an alert opens its page. */
export async function setupPush(navigate: (path: string) => void) {
  if (!isNativeApp()) return;
  const { PushNotifications } = await import("@capacitor/push-notifications");
  const perm = await PushNotifications.requestPermissions();
  if (perm.receive !== "granted") return;
  await PushNotifications.removeAllListeners();
  await PushNotifications.addListener("registration", (t) => {
    api("/account/devices", { method: "POST", json: { token: t.value, platform: platform() } }).catch(() => {});
  });
  await PushNotifications.addListener("pushNotificationActionPerformed", (a) => {
    const link = (a.notification.data as any)?.link;
    if (link && link.startsWith("/")) navigate(link);
  });
  await PushNotifications.register();
}

// ---------------- App lock (Face ID / fingerprint) ----------------
const LOCK_KEY = "app_lock";
export async function appLockEnabled(): Promise<boolean> {
  if (!isNativeApp()) return false;
  const { Preferences } = await import("@capacitor/preferences");
  return (await Preferences.get({ key: LOCK_KEY })).value === "on";
}
export async function setAppLock(on: boolean): Promise<boolean> {
  const { NativeBiometric } = await import("@capgo/capacitor-native-biometric");
  if (on) {
    const avail = await NativeBiometric.isAvailable({ useFallback: true } as any).catch(() => ({ isAvailable: false }));
    if (!(avail as any).isAvailable) return false;
    await NativeBiometric.verifyIdentity({ reason: "Turn on app lock", title: "OCR Pro Se Legal Resource" } as any);
  }
  const { Preferences } = await import("@capacitor/preferences");
  await Preferences.set({ key: LOCK_KEY, value: on ? "on" : "off" });
  return on;
}
/** Convenience lock only: the server still requires a signed-in session for everything. */
export async function unlockApp(): Promise<boolean> {
  try {
    const { NativeBiometric } = await import("@capgo/capacitor-native-biometric");
    await NativeBiometric.verifyIdentity({ reason: "Unlock your matters", title: "OCR Pro Se Legal Resource", useFallback: true } as any);
    return true;
  } catch { return false; }
}
export async function onAppResume(cb: () => void) {
  if (!isNativeApp()) return;
  const { App } = await import("@capacitor/app");
  await App.addListener("appStateChange", ({ isActive }) => { if (isActive) cb(); });
}

// ---------------- Calendar ----------------
/** In the app: the phone's own "add event" screen. On the website: downloads an .ics file. */
export async function addToCalendar(title: string, start: Date, end?: Date, notes?: string) {
  const { CapacitorCalendar } = await import("@ebarooni/capacitor-calendar");
  const s = start.getTime();
  await CapacitorCalendar.createEventWithPrompt({
    title, startDate: s, endDate: (end?.getTime() ?? s + 60 * 60 * 1000), isAllDay: !end, description: notes,
  } as any);
}

// ---------------- Purchases ----------------
/** Inside the apps, plans are bought on the website in the phone's browser. */
export async function openOnWebsite(path: string) {
  const { Browser } = await import("@capacitor/browser");
  await Browser.open({ url: `${window.location.origin}${path}` });
}
