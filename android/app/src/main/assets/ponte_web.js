(statoInizialeMyCinema) => {
  const canale = window.MyCinemaCanaleAndroid;
  if (window !== window.top || !canale) return;

  // Mantiene l'API usata anche dalle versioni PC precedenti e dalla pagina offline.
  let stato = statoInizialeMyCinema;
  let pronto;
  const quandoPronto = new Promise((ok) => { pronto = ok; });
  const invia = (nome, ...argomenti) => canale.postMessage(JSON.stringify([nome, ...argomenti]));
  const ponte = {
    quandoPronto,
    versione: () => stato.versione,
    luminositaAttuale: () => stato.luminosita,
    volumeAttuale: () => stato.volume,
    puoSvegliare: () => stato.wake,
    pipDisponibile: () => stato.pip,
  };
  for (const nome of ["linguaInterfaccia", "luminosita", "volume", "schermoAcceso", "schermoIntero",
    "videoInCorso", "rotazioneLibera", "azioniPip", "statoRiproduzione", "sveglia", "memorizzaSveglia",
    "pip", "cambiaIndirizzo"]) {
    ponte[nome] = (...argomenti) => invia(nome, ...argomenti);
  }
  canale.onmessage = ({ data }) => {
    try {
      stato = JSON.parse(data);
      pronto();
    } catch (e) { /* risposta non valida */ }
  };
  window.MyCinemaAndroid = Object.freeze(ponte);
  window.addEventListener("focus", () => invia("stato"));
  document.addEventListener("visibilitychange", () => { if (!document.hidden) invia("stato"); });
  invia("stato");
}
