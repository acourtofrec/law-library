import type { CapacitorConfig } from "@capacitor/cli";

// The apps load the live website, so every fix to the site reaches the apps without a store update.
// Native plugins (scanner, push, Face ID / fingerprint, calendar) are called from the website when it
// runs inside the app. Set CAP_SERVER_URL to test against another address.
const site = process.env.CAP_SERVER_URL || "https://acourtofrecord.org";

const config: CapacitorConfig = {
  appId: "org.acourtofrecord.app",
  appName: "OCR Pro Se Legal Resource",
  webDir: "www", // shown only if the site cannot be reached at first launch
  server: {
    url: site,
    cleartext: site.startsWith("http://"),
    allowNavigation: [new URL(site).hostname, `*.${new URL(site).hostname}`],
    errorPath: "offline.html",
  },
  ios: { contentInset: "always", scheme: "OCR Pro Se" },
  android: { allowMixedContent: false },
  plugins: {
    SplashScreen: { launchShowDuration: 1200, backgroundColor: "#f6f1e6", showSpinner: false },
    PushNotifications: { presentationOptions: ["badge", "sound", "alert"] },
    StatusBar: { style: "DARK", backgroundColor: "#1f2f4f" },
  },
};

export default config;
