"use client";
// English / Spanish toggle (GRAM, 2026-11-28). Spanish wording should be reviewed by a fluent
// speaker before launch; legal agreements are shown in English until a Spanish version is approved.
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

type Lang = "en" | "es";

const en = {
  "nav.home": "Home", "nav.search": "Search", "nav.matters": "My matters", "nav.board": "Community",
  "nav.account": "Account", "nav.pricing": "Pricing", "nav.education": "Learn", "nav.deadlines": "Deadlines",
  "nav.special": "Special master", "nav.messages": "Messages", "nav.signin": "Sign in", "nav.signup": "Create account",
  "nav.signout": "Sign out", "nav.admin": "Admin", "nav.more": "More", "nav.resources": "Resources", "nav.research": "Research", "nav.sharing": "Sharing", "footer.getapp": "Get the app:", "footer.suggest": "This site was created to help you. Tell us how we can, or how we have.", "nav.services": "Services", "nav.staffqueue": "Services queue", "res.cat.process_servers": "Process servers", "nav.podcasts": "Podcasts",
  "res.title": "Resources", "res.sub": "Statutes and regulations, court rules, e-filing, courthouses and clerks, fee waivers, jury instructions, citation help, founding documents and records requests. Free for everyone.",
  "res.pick": "Federal and nationwide only", "res.empty": "Being gathered for this state.",
  "res.cat.statutes": "Statutes and regulations", "res.cat.rules": "Court rules", "res.cat.local_rules": "Local rules and standing orders",
  "res.cat.efiling": "E-filing", "res.cat.courts": "Courthouses and clerks", "res.cat.fee_waiver": "Fee waivers (in forma pauperis) and court fees",
  "res.cat.forms": "Court-approved forms", "res.cat.jury_instructions": "Pattern jury instructions", "res.cat.citation": "Citation guide",
  "res.cat.founding": "Founding and historical documents", "res.cat.foia": "Public-records requests (FOIA)", "res.cat.oral_argument": "Oral-argument audio", "res.cat.news": "Court news (official sources)",
  "edu.podcasts": "Podcasts", "edu.podcastsnote": "Two from the left, two from the right and two from the middle, so you can hear every side.",
  "edu.courses": "Free courses", "case.listen": "Listen to oral argument",
  "chat.open": "Chat Now", "chat.title": "Chat Now with GRAM", "chat.note": "An AI assistant. It answers reference questions and points to the library page it relies on; it does not give advice about your case.",
  "chat.send": "Send", "chat.signin": "Sign in to chat.", "chat.wait": "GRAM is replying…",
  "site.notcourt": "This site supplies tools. It is not a government court, a law firm or a lawyer, and nothing here is a substitute for a licensed attorney.",
  "home.title": "The law, organized for the people who carry their own case.",
  "home.sub": "Cases, statutes and court rules from every court we have loaded, with citation status, case summaries and reference materials.",
  "home.search": "Search cases, statutes, rules or a citation (e.g. 393 U.S. 483)",
  "home.count": "opinions in the library", "home.new": "added this month", "home.landmarks": "Landmark cases",
  "home.membership": "To learn how the Bible and the law are woven together, visit the Church of the Living God.",
  "banner.title": "MORE LAW. UP TO 70% LESS THAN WESTLAW.*",
  "banner.body": "Cases, statutes and court rules, with citation status, case summaries and reference materials.",
  "banner.free": "Free for everyone: case search · 3 full cases a day · deadline tracker · community board · landmark cases · educational videos and podcasts.",
  "banner.note": "*Compared with Westlaw's published single-state price, one-year term, as of [date]. Westlaw is a trademark of Thomson Reuters.",
  "search.results": "results", "search.none": "No results. Try fewer words or a citation.", "search.filters": "Filters",
  "status.good_law": "Good law", "status.overruled": "Overruled", "status.partly_overruled": "Partly overruled", "status.unknown": "Status not yet checked",
  "case.summary": "Summary", "case.summarynote": "Written by this site from the opinion's own text.",
  "case.text": "Full text", "case.cites": "This case cites", "case.citedby": "Cited by", "case.save": "Save for offline",
  "case.freecount": "Free full cases used today",
  "pay.title": "Choose a plan to continue", "pay.see": "See plans", "pay.close": "Not now",
  "auth.email": "Email", "auth.password": "Password", "auth.username": "Username (shown on the community board)",
  "auth.age": "I am 18 or older.", "auth.agree": "I have read AG1 above and agree to it.",
  "auth.create": "Create account", "auth.signin": "Sign in", "auth.code": "Code", "auth.verify": "Verify",
  "auth.forgot": "Forgot password?", "auth.sms": "Enter the code we texted you.", "auth.totp": "Enter the code from your authenticator app.",
  "auth.addphone": "Paid plans sign in with a text code. Add your mobile number.", "auth.setuptotp": "Staff accounts use an authenticator app. Set it up now.",
  "auth.checkemail": "We emailed you a 6-digit code.",
  "common.save": "Save", "common.send": "Send", "common.cancel": "Cancel", "common.loading": "Loading…", "common.error": "Something went wrong.",
  "common.continue": "Continue", "common.back": "Back",
  "pricing.title": "Plans", "pricing.members": "Church members",
  "matters.new": "Start a new matter", "matters.none": "No matters yet.", "matters.deleteafter": "Files are deleted after 90 days without activity on",
  "matters.checklist": "Checklist", "matters.upload": "Upload a document", "matters.evaluate": "My uploads are complete — evaluate",
  "matters.options": "Your options", "matters.recommended": "Recommended", "matters.documents": "Documents",
  "matters.toolnotice": "Tool-created document. Verify every citation yourself and confirm it applies to your facts before filing.",
  "matters.referral": "Request a civil rights or constitutional attorney",
  "deadlines.title": "Deadlines", "deadlines.add": "Add a deadline", "deadlines.warning": "Time requirement",
  "board.title": "Community board", "board.rules": "Community Board Rules", "board.agree": "I have read and agree to the Community Board Rules (version 1, dated November 28, 2026).",
  "board.newthread": "Start a thread", "board.reply": "Reply", "board.like": "Like", "board.report": "Report",
  "board.notice": "Posts are the opinions of the users who write them. They are not legal advice. Everything posted here is public.",
  "sm.title": "Special master", "sm.slots": "Open times", "sm.request": "Request this time", "sm.sessions": "My sessions",
  "sm.records": "My ecclesiastical records", "sm.emergency": "Request an emergency meeting",
  "msg.title": "Messages", "msg.new": "New message to GRAM",
  "edu.title": "Learn", "admin.title": "Administration", "admin.queue": "Waiting for your approval",
  "offline.title": "You are offline", "offline.body": "Saved cases are still available. Reconnect to search and sync.",
};

const es: Partial<typeof en> = {
  "nav.home": "Inicio", "nav.search": "Buscar", "nav.matters": "Mis asuntos", "nav.board": "Comunidad",
  "nav.account": "Cuenta", "nav.pricing": "Precios", "nav.education": "Aprender", "nav.deadlines": "Plazos",
  "nav.special": "Maestro especial", "nav.messages": "Mensajes", "nav.signin": "Iniciar sesión", "nav.signup": "Crear cuenta",
  "nav.signout": "Cerrar sesión", "nav.admin": "Administración", "nav.more": "Más", "nav.resources": "Recursos", "nav.research": "Investigación", "nav.sharing": "Compartir", "footer.getapp": "Descargue la aplicación:", "footer.suggest": "Este sitio se creó para ayudarle. Díganos cómo podemos hacerlo, o cómo lo hemos hecho.", "nav.services": "Servicios", "nav.staffqueue": "Cola de servicios", "res.cat.process_servers": "Notificadores (process servers)", "nav.podcasts": "Pódcasts",
  "res.title": "Recursos", "res.sub": "Leyes y reglamentos, reglas judiciales, presentación electrónica, tribunales y secretarías, exención de tasas, instrucciones al jurado, guía de citas, documentos fundacionales y solicitudes de registros. Gratis para todos.",
  "res.pick": "Solo federal y nacional", "res.empty": "Se están reuniendo para este estado.",
  "res.cat.statutes": "Leyes y reglamentos", "res.cat.rules": "Reglas judiciales", "res.cat.local_rules": "Reglas locales y órdenes permanentes",
  "res.cat.efiling": "Presentación electrónica", "res.cat.courts": "Tribunales y secretarías", "res.cat.fee_waiver": "Exención de tasas (in forma pauperis) y tasas judiciales",
  "res.cat.forms": "Formularios aprobados", "res.cat.jury_instructions": "Instrucciones modelo al jurado", "res.cat.citation": "Guía de citas",
  "res.cat.founding": "Documentos fundacionales e históricos", "res.cat.foia": "Solicitudes de registros públicos (FOIA)", "res.cat.oral_argument": "Audio de alegatos orales", "res.cat.news": "Noticias judiciales (fuentes oficiales)",
  "edu.podcasts": "Pódcasts", "edu.podcastsnote": "Dos de la izquierda, dos de la derecha y dos del centro, para escuchar todas las posturas.",
  "edu.courses": "Cursos gratuitos", "case.listen": "Escuchar el alegato oral",
  "chat.open": "Chatear", "chat.title": "Chatear con GRAM", "chat.note": "Un asistente de IA. Responde preguntas de consulta e indica la página de la biblioteca en que se basa; no da consejos sobre su caso.",
  "chat.send": "Enviar", "chat.signin": "Inicie sesión para chatear.", "chat.wait": "GRAM está respondiendo…",
  "site.notcourt": "Este sitio ofrece herramientas. No es un tribunal del gobierno, un bufete ni un abogado, y nada aquí sustituye a un abogado con licencia.",
  "home.title": "La ley, organizada para quienes llevan su propio caso.",
  "home.sub": "Casos, leyes y reglas de los tribunales que hemos cargado, con estado de citas, resúmenes y materiales de referencia.",
  "home.search": "Busque casos, leyes, reglas o una cita (p. ej. 393 U.S. 483)",
  "home.count": "opiniones en la biblioteca", "home.new": "añadidas este mes", "home.landmarks": "Casos históricos",
  "home.membership": "Para aprender cómo la Biblia y la ley se entrelazan, visite la Iglesia del Dios Viviente.",
  "banner.title": "MÁS LEY. HASTA 70% MENOS QUE WESTLAW.*",
  "banner.body": "Casos, leyes y reglas de tribunales, con estado de citas, resúmenes y materiales de referencia.",
  "banner.free": "Gratis para todos: búsqueda de casos · 3 casos completos al día · control de plazos · foro comunitario · casos históricos · videos y podcasts educativos.",
  "banner.note": "*Comparado con el precio publicado de Westlaw para un estado, plazo de un año, a [fecha]. Westlaw es una marca de Thomson Reuters.",
  "search.results": "resultados", "search.none": "Sin resultados. Pruebe con menos palabras o una cita.", "search.filters": "Filtros",
  "status.good_law": "Vigente", "status.overruled": "Revocado", "status.partly_overruled": "Revocado en parte", "status.unknown": "Estado aún no verificado",
  "case.summary": "Resumen", "case.summarynote": "Escrito por este sitio a partir del texto de la opinión.",
  "case.text": "Texto completo", "case.cites": "Este caso cita", "case.citedby": "Citado por", "case.save": "Guardar sin conexión",
  "case.freecount": "Casos completos gratis usados hoy",
  "pay.title": "Elija un plan para continuar", "pay.see": "Ver planes", "pay.close": "Ahora no",
  "auth.email": "Correo electrónico", "auth.password": "Contraseña", "auth.username": "Nombre de usuario (visible en el foro)",
  "auth.age": "Tengo 18 años o más.", "auth.agree": "He leído el AG1 y lo acepto.",
  "auth.create": "Crear cuenta", "auth.signin": "Iniciar sesión", "auth.code": "Código", "auth.verify": "Verificar",
  "auth.forgot": "¿Olvidó su contraseña?", "auth.sms": "Ingrese el código que le enviamos por texto.", "auth.totp": "Ingrese el código de su aplicación de autenticación.",
  "auth.addphone": "Los planes pagados inician sesión con un código por texto. Agregue su número móvil.",
  "auth.setuptotp": "Las cuentas del personal usan una aplicación de autenticación. Configúrela ahora.",
  "auth.checkemail": "Le enviamos un código de 6 dígitos por correo.",
  "common.save": "Guardar", "common.send": "Enviar", "common.cancel": "Cancelar", "common.loading": "Cargando…", "common.error": "Algo salió mal.",
  "common.continue": "Continuar", "common.back": "Atrás",
  "pricing.title": "Planes", "pricing.members": "Miembros de la iglesia",
  "matters.new": "Iniciar un asunto nuevo", "matters.none": "Aún no hay asuntos.", "matters.deleteafter": "Los archivos se eliminan tras 90 días sin actividad el",
  "matters.checklist": "Lista de documentos", "matters.upload": "Subir un documento", "matters.evaluate": "Terminé de subir — evaluar",
  "matters.options": "Sus opciones", "matters.recommended": "Recomendado", "matters.documents": "Documentos",
  "matters.toolnotice": "Documento creado con herramientas. Verifique cada cita y confirme que aplica a sus hechos antes de presentarlo.",
  "matters.referral": "Solicitar un abogado de derechos civiles o constitucional",
  "deadlines.title": "Plazos", "deadlines.add": "Agregar un plazo", "deadlines.warning": "Requisito de tiempo",
  "board.title": "Foro comunitario", "board.rules": "Reglas del foro", "board.agree": "He leído y acepto las Reglas del foro (versión 1, del 28 de noviembre de 2026).",
  "board.newthread": "Iniciar un tema", "board.reply": "Responder", "board.like": "Me gusta", "board.report": "Reportar",
  "board.notice": "Las publicaciones son opiniones de sus autores. No son asesoría legal. Todo lo publicado es público.",
  "sm.title": "Maestro especial", "sm.slots": "Horarios disponibles", "sm.request": "Solicitar este horario", "sm.sessions": "Mis sesiones",
  "sm.records": "Mis registros eclesiásticos", "sm.emergency": "Solicitar una reunión de emergencia",
  "msg.title": "Mensajes", "msg.new": "Nuevo mensaje a GRAM",
  "edu.title": "Aprender", "admin.title": "Administración", "admin.queue": "Esperando su aprobación",
  "offline.title": "Está sin conexión", "offline.body": "Los casos guardados siguen disponibles. Conéctese para buscar y sincronizar.",
};

type Key = keyof typeof en;
const Ctx = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: (k: Key) => string }>({
  lang: "en", setLang: () => {}, t: (k) => en[k],
});

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");
  useEffect(() => {
    try {
      const saved = localStorage.getItem("lang") as Lang | null;
      if (saved === "en" || saved === "es") setLangState(saved);
      else if (navigator.language?.startsWith("es")) setLangState("es");
    } catch {}
  }, []);
  const setLang = (l: Lang) => {
    setLangState(l);
    try { localStorage.setItem("lang", l); } catch {}
    document.documentElement.lang = l;
  };
  const t = (k: Key) => (lang === "es" ? es[k] ?? en[k] : en[k]);
  return <Ctx.Provider value={{ lang, setLang, t }}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);
