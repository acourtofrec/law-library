"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { appLockEnabled, isNativeApp, onAppResume, setupPush, unlockApp } from "@/lib/native";
import { useSession } from "@/lib/session";

/** Runs only inside the iPhone / Android app: push registration and the Face ID / fingerprint lock. */
export default function NativeBridge() {
  const router = useRouter();
  const { me } = useSession();
  const [locked, setLocked] = useState(false);

  useEffect(() => {
    if (!isNativeApp()) return;
    document.documentElement.classList.add("native-app");
    const check = async () => { if (await appLockEnabled()) setLocked(true); };
    check();
    onAppResume(check);
  }, []);

  useEffect(() => { if (me && isNativeApp()) setupPush((p) => router.push(p)); }, [me, router]);

  useEffect(() => {
    if (locked) unlockApp().then((ok) => ok && setLocked(false));
  }, [locked]);

  if (!locked) return null;
  return (
    <div className="fixed inset-0 z-[100] bg-navy flex flex-col items-center justify-center gap-4 text-white">
      <p className="font-serif text-2xl">OCR Pro Se Legal Resource</p>
      <button className="btn bg-gold text-navy-dark" onClick={() => unlockApp().then((ok) => ok && setLocked(false))}>Unlock</button>
    </div>
  );
}
