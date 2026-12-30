/* MyCinema sul telefono: serve perché il telefono la possa installare come app. Niente cache: i dati sono
   sempre quelli del PC. Solo per l'apertura delle pagine: se il PC non risponde (a riposo, spento, CineFresh chiuso)
   invece della pagina d'errore del browser compare un avviso che riprova da solo e, nell'app Android, può
   svegliare il PC. */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

const LINGUA_OFFLINE = new URL(self.location.href).searchParams.get("lang") === "en" ? "en" : "it";
const TESTI_OFFLINE = LINGUA_OFFLINE === "en" ? {
  titolo: "PC is not responding",
  descrizione: "The PC may be asleep or CineFresh may be closed. I will retry every 5 seconds and reopen CineFresh as soon as the PC responds.",
  sveglia: "Wake up PC", riprova: "Try again", indirizzo: "Change address",
  nota: "Wake-up signal sent: the PC usually takes 10–30 seconds to respond."
} : {
  titolo: "Il PC non risponde",
  descrizione: "Forse è a riposo o CineFresh è chiuso. Riprovo da solo ogni 5 secondi: appena il PC risponde, CineFresh si riapre.",
  sveglia: "Sveglia il PC", riprova: "Riprova ora", indirizzo: "Cambia indirizzo",
  nota: "Ho mandato il segnale di risveglio: il PC impiega di solito 10–30 secondi."
};

const PAGINA_PC_NON_RISPONDE = `<!doctype html><html lang="${LINGUA_OFFLINE}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#07070b">
<title>CineFresh</title><style>
html,body{margin:0;height:100%;background:#07070b;color:#f3f0f7;font-family:system-ui,-apple-system,Roboto,sans-serif}
main{min-height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;padding:24px;box-sizing:border-box;text-align:center}
h1{font-size:22px;margin:6px 0 0}p{color:#a9a3b3;margin:0;max-width:340px;line-height:1.45;font-size:15px}
.giro{width:34px;height:34px;border-radius:50%;border:3px solid rgba(255,255,255,.15);border-top-color:#2fe0a6;animation:g 1s linear infinite}
@keyframes g{to{transform:rotate(360deg)}}
button{min-height:46px;padding:0 22px;border-radius:999px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.08);color:#fff;font:inherit;font-weight:700;font-size:15px}
button.primo{background:#2fe0a6;border-color:#2fe0a6;color:#120a05}.azioni{display:flex;flex-wrap:wrap;gap:10px;justify-content:center;margin-top:6px}
</style></head><body><main>
<div class="giro" aria-hidden="true"></div><h1>${TESTI_OFFLINE.titolo}</h1>
<p>${TESTI_OFFLINE.descrizione}</p>
<div class="azioni"><button type="button" id="sveglia" class="primo" hidden>${TESTI_OFFLINE.sveglia}</button>
<button type="button" id="riprova">${TESTI_OFFLINE.riprova}</button><button type="button" id="indirizzo" hidden>${TESTI_OFFLINE.indirizzo}</button></div>
<p id="nota"></p></main><script>
const app = window.MyCinemaAndroid;
let ricarico = false;
const prova = async () => {
  if (ricarico) return;
  const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 2500);
  try { const r = await fetch("/manifest.json", { cache: "no-store", signal: ctl.signal }); if (r.ok && !ricarico) { ricarico = true; location.reload(); } } catch (e) {}
  clearTimeout(t);
};
let giro = setInterval(prova, 5000);
const veloce = () => { clearInterval(giro); giro = setInterval(prova, 1500); prova(); };
document.getElementById("riprova").onclick = prova;
if (app) {
  const s = document.getElementById("sveglia"), i = document.getElementById("indirizzo");
  const mostraRisveglio = () => {
    s.hidden = !(app.puoSvegliare && app.puoSvegliare());
  };
  s.onclick = () => { app.sveglia(); veloce(); document.getElementById("nota").textContent = ${JSON.stringify(TESTI_OFFLINE.nota)}; };
  mostraRisveglio();
  app.quandoPronto?.then(mostraRisveglio);
  i.hidden = false; i.onclick = () => app.cambiaIndirizzo();
}
</script></body></html>`;

self.addEventListener("fetch", (e) => {
  if (e.request.mode !== "navigate") return;   // dati, immagini e video vanno sempre dritti al PC
  e.respondWith((async () => {
    const tempoScaduto = new Promise((_, no) => setTimeout(() => no(new Error("timeout")), 10000));
    try {
      return await Promise.race([fetch(e.request), tempoScaduto]);
    } catch (err) {
      return new Response(PAGINA_PC_NON_RISPONDE, { status: 503, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } });
    }
  })());
});
