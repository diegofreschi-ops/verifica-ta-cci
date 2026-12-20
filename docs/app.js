/* Verifica TA · CCI — interfaccia della web app (il calcolo è in logic.js) */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const NATIVO = window.AndroidApp || null;   // presente solo dentro l'app Android
  const NUM = ["P", "Q", "V12", "V23", "V31", "I1", "I2", "I3", "cosmin", "tol"];
  const ANAG = ["impianto", "pod", "tecnico", "note"];
  const K_BOZZA = "vta.bozza", K_STORICO = "vta.storico", K_TEMA = "vta.tema";
  const st = { ins: "3TA", flusso: "immissione" };
  let ultimo = null;          // { input, r, ts, salvato }
  let elencoCause = [];

  const fmt = (x, d = 2) => Number(x).toLocaleString("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d });
  const sg = (x, d = 1) => (x >= 0 ? "+" : "") + fmt(x, d);
  const virg = (t) => String(t).replace(/(\d)\.(\d)/g, "$1,$2");           // decimali all'italiana
  const tcos = (phi) => virg(Verifica.tipoCos(phi).testo);
  const esc = (t) => String(t == null ? "" : t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const dataOra = (ts) => new Date(ts).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
  const lsGet = (k, def) => { try { const v = localStorage.getItem(k); return v == null ? def : JSON.parse(v); } catch (e) { return def; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } };

  function toast(msg) {
    const t = $("toast"); t.textContent = msg; t.classList.add("on");
    clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove("on"), 2200);
  }

  // ------------------------------------------------------------------ tema
  function applicaTema(t) {
    document.documentElement.setAttribute("data-theme", t);
    $("metaTheme").setAttribute("content", t === "light" ? "#eef2f8" : "#0a0e16");
    if (NATIVO) try { NATIVO.tema(t); } catch (e) {}
  }
  $("btnTema").addEventListener("click", () => {
    const t = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
    applicaTema(t); try { localStorage.setItem(K_TEMA, t); } catch (e) {}
  });
  applicaTema(document.documentElement.getAttribute("data-theme"));

  // ------------------------------------------------------------------ modulo
  function setSeg(id, v) { $(id).querySelectorAll("button").forEach((x) => x.classList.toggle("on", x.dataset.v === v)); }
  function seg(id, key) {
    $(id).querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      st[key] = b.dataset.v; setSeg(id, b.dataset.v); aggIns(); modificato();
    }));
  }
  function aggIns() {
    const a = st.ins === "ARON";
    $("lblI2").textContent = a ? "I2 calcolata" : "I2";
    $("I2").placeholder = a ? "facolt." : "0";
    $("hintAron").hidden = !a;
  }
  seg("segIns", "ins"); seg("segFlusso", "flusso");

  document.querySelectorAll(".pm").forEach((b) => b.addEventListener("click", () => {
    const e = $(b.dataset.for), v = e.value.trim();
    e.value = v.startsWith("-") ? v.slice(1) : (v ? "-" + v : "-"); e.focus(); modificato();
  }));

  function leggiModulo() {
    const o = { st: { ...st } };
    NUM.concat(ANAG).forEach((k) => (o[k] = $(k).value));
    return o;
  }
  function scriviModulo(o) {
    NUM.concat(ANAG).forEach((k) => { if (o[k] != null) $(k).value = o[k]; });
    if (o.st) { Object.assign(st, o.st); setSeg("segIns", st.ins); setSeg("segFlusso", st.flusso); }
    aggIns();
  }
  function modificato() {
    lsSet(K_BOZZA, leggiModulo());
    if (ultimo) aggSalva(false);
  }
  NUM.concat(ANAG).forEach((k) => $(k).addEventListener("input", modificato));

  function num(k, nome, facolt) {
    const s = $(k).value.trim().replace(/\s/g, "").replace(",", ".");
    if (facolt && s === "") return null;
    const v = Number(s);
    if (s === "" || s === "-" || !isFinite(v)) { $(k).focus(); throw new Error("Valore non valido per " + nome); }
    return v;
  }

  // ------------------------------------------------------------------ calcolo
  function calcola() {
    $("errMsg").textContent = "";
    let inp;
    try {
      inp = {
        P: num("P", "P"), Q: num("Q", "Q"),
        V: [num("V12", "V12"), num("V23", "V23"), num("V31", "V31")],
        I: [num("I1", "I1"), num("I2", "I2", st.ins === "ARON"), num("I3", "I3")],
        cosmin: num("cosmin", "cosφ minimo"), tol: num("tol", "tolleranza") / 100,
        flusso: st.flusso, inserzione: st.ins,
      };
      if ([...inp.V, ...inp.I].some((x) => x != null && x < 0)) throw new Error("Tensioni e correnti devono essere positive (moduli).");
      if (inp.V.reduce((a, b) => a + b, 0) <= 0 || inp.I.reduce((a, b) => a + (b || 0), 0) <= 0) throw new Error("Inserire tensioni e correnti diverse da zero.");
      if (!(inp.cosmin > 0 && inp.cosmin <= 1)) throw new Error("Il cosφ minimo deve essere compreso fra 0 e 1.");
      if (!(inp.tol > 0)) throw new Error("La tolleranza deve essere maggiore di zero.");
    } catch (e) { $("errMsg").textContent = "⚠ " + e.message; return false; }
    const r = Verifica.analizza(inp.P, inp.Q, inp.V, inp.I,
      { cosphiMin: inp.cosmin, tolleranza: inp.tol, flusso: inp.flusso, inserzione: inp.inserzione });
    ultimo = { input: inp, r, ts: Date.now(), salvato: false };
    mostra(r);
    aggSalva(false);
    if (window.matchMedia("(max-width:1000px)").matches) setTimeout(() => $("verdict").scrollIntoView({ behavior: "smooth", block: "start" }), 50);
    return true;
  }

  function mostra(r) {
    elencoCause = [];
    $("empty").hidden = true; $("res").hidden = false;
    const ok = !!r.corretto;
    $("verdict").className = "verdict " + (ok ? "ok" : "ko");
    $("vIc").textContent = ok ? "✓" : "!";
    $("vTit").textContent = ok ? "Collegamento corretto" : "Collegamento non congruente";
    $("vSub").textContent = ok ? "Funzionamento: " + tcos(r.corretto.phi)
      : r.compatibili.length ? "Causa più probabile: " + r.compatibili[0].testo + " — tocca la causa per i dettagli."
      : "Nessuna ipotesi di cablaggio standard spiega i valori.";

    $("kIdeal").innerHTML = fmt(r.S_calc) + " <small>kW</small>";
    $("kIdealD").textContent = `Vmed ${fmt(r.vMed, 1)} V · Imed ${fmt(r.iMed, 2)} A · ${r.inserzione === "ARON" ? "Aron (I1, I3)" : "3 TA"}`;
    $("kS").innerHTML = fmt(r.S_mis) + " <small>kVA</small>";
    $("kSD").textContent = `P ${sg(r.P_cci)} kW · Q ${sg(r.Q_cci)} kvar`;
    if (r.S_mis > 0) {
      const tc = Verifica.tipoCos(r.phi_mis);
      $("kPf").textContent = fmt(r.pf_mis, 3);
      $("kPfD").textContent = (r.P_cci >= 0 ? "immissione" : "prelievo") + " · " + (tc.natura.split(" / ")[1] || "");
    } else { $("kPf").textContent = "—"; $("kPfD").textContent = ""; }
    $("kR").textContent = isNaN(r.rapporto) ? "—" : fmt(r.rapporto, 3);
    $("kRbar").style.width = (isNaN(r.rapporto) ? 0 : Math.max(0, Math.min(100, r.rapporto / 1.2 * 100))) + "%";

    $("ctrl").innerHTML = r.controlli.map(([l, t]) => `<div class="chk"><span class="dot ${l}"></span><span>${esc(virg(t))}</span></div>`).join("");

    let h = "";
    const lista = causeDa(r);
    if (ok) {
      $("causeTit").textContent = lista.length ? "Ipotesi alternative compatibili" : "Ipotesi alternative";
      h = lista.length
        ? `<div class="note" style="margin:0 0 10px">I valori sono compatibili anche con queste ipotesi: escluderle in campo (sequenza fasi, senso del flusso noto).</div>` + lista.map((x, i) => causa(x, i, false)).join("")
        : `<div class="note" style="margin:0">Nessuna ipotesi alternativa compatibile: diagnosi univoca.</div>`;
    } else if (r.compatibili.length) {
      $("causeTit").textContent = "Possibili cause (dalla più probabile)";
      h = lista.map((x, i) => causa(x, i, i === 0)).join("");
    } else {
      $("causeTit").textContent = "Analisi";
      if (!isNaN(r.rapporto) && Math.abs(r.rapporto - 1) > r.tolleranza)
        h += `<div class="note" style="margin:0 0 10px">√(P²+Q²) vale ${fmt(r.rapporto, 2)} volte √3·V·I: verificare rapporti TA/TV impostati, unità di misura (W/kW), letture non contemporanee o carico molto squilibrato/distorto.</div>`;
      h += `<div class="note" style="margin:0 0 8px">Ipotesi più vicine:</div>` + lista.map((x, i) => causa(x, i, false)).join("");
    }
    $("cause").innerHTML = h;
  }

  /** Cause da mostrare (stessa regola per schermo e verbale). */
  function causeDa(r) {
    if (r.corretto) return r.compatibili.filter((x) => x !== r.corretto).slice(0, 4);
    if (r.compatibili.length) return r.compatibili.slice(0, 6);
    return r.ipotesi.slice(0, 3);
  }

  function causa(x, i, top) {
    elencoCause.push(x);
    return `<div class="cause ${top ? "top" : ""}" data-i="${elencoCause.length - 1}" data-n="${i + 1}" tabindex="0" role="button">
      <div class="n">${i + 1}</div><div class="t">${esc(x.testo)}</div>
      <div class="m">Funzionamento reale: ${esc(tcos(x.phi))} · scarto ${fmt(x.err * 100, 1)}%</div>
      <div class="more">Dettagli e come correggere ›</div></div>`;
  }

  // ------------------------------------------------------------------ finestre
  let aperta = null;
  function apri(id) {
    if (aperta && aperta !== id) $(aperta).classList.remove("on");
    aperta = id; $("ov").classList.add("on"); $(id).classList.add("on");
    if (!NATIVO) try { history.pushState({ dlg: id }, ""); } catch (e) {}
  }
  function chiudi(daBack) {
    if (!aperta) return;
    $(aperta).classList.remove("on"); $("ov").classList.remove("on"); aperta = null;
    if (!daBack && !NATIVO) { try { history.back(); } catch (e) {} }
  }
  window.addEventListener("popstate", () => chiudi(true));
  // tasto Indietro di Android: true se ha chiuso una finestra
  window.vtaIndietro = () => { if (!aperta) return false; chiudi(true); return true; };
  $("ov").addEventListener("click", () => chiudi(false));
  $("mX").addEventListener("click", () => chiudi(false));
  $("stX").addEventListener("click", () => chiudi(false));

  function htmlDettaglio(d) {
    let b = "";
    if (d.cosa.length) b += `<div class="sec"><h4>Cosa significa</h4>${d.cosa.map((t) => `<p>${esc(t)}</p>`).join("")}</div>`;
    if (d.effetto.length) b += `<div class="sec"><h4>Effetto sulle misure</h4>${d.effetto.map((t) => `<p>${esc(t)}</p>`).join("")}</div>`;
    if (d.passi.length) {
      b += `<div class="sec"><h4>Come correggere i collegamenti</h4>
        <div class="warn"><span>⚠</span><span>Mai aprire il secondario di un TA sotto carico: prima di toccare i fili S1/S2 chiudere i ponticelli di cortocircuito della morsettiera di prova. Operare secondo le procedure di sicurezza (CEI 11-27) e con i DPI previsti.</span></div>
        <ol class="steps">${d.passi.map((t) => `<li class="${/^\s+•/.test(t) ? "sub" : ""}">${esc(t.replace(/^\s+•\s*/, ""))}</li>`).join("")}</ol></div>`;
    }
    if (d.alternativa.length) b += `<div class="sec"><h4>Da verificare prima di intervenire</h4><div class="alt">${d.alternativa.map((t) => `<p>${esc(t)}</p>`).join("")}</div></div>`;
    if (d.attesi) {
      const a = d.attesi;
      b += `<div class="sec"><h4>Valori attesi dopo la correzione</h4>
        <div class="att"><div><div class="k">P</div><div class="v">${sg(a.P)}</div><div class="k">kW · ${a.P >= 0 ? "immissione" : "prelievo"}</div></div>
        <div><div class="k">Q</div><div class="v">${sg(a.Q)}</div><div class="k">kvar</div></div>
        <div><div class="k">cosφ</div><div class="v">${fmt(a.cos, 3)}</div><div class="k">&nbsp;</div></div></div>
        <p style="margin-top:9px;font-size:12.5px;color:var(--mut)">Stima con la convenzione CCI (P &gt; 0 immissione). Dopo l'intervento ripetere la verifica con i nuovi valori letti.</p></div>`;
    }
    return b;
  }
  function apriCausa(x, n) {
    const d = Verifica.spiega(x, ultimo.r);
    $("mN").textContent = n; $("mTit").textContent = d.titolo;
    $("mBd").innerHTML = htmlDettaglio(d); $("mBd").scrollTop = 0;
    apri("dlg"); $("mX").focus();
  }
  $("cause").addEventListener("click", (e) => { const c = e.target.closest(".cause"); if (c) apriCausa(elencoCause[+c.dataset.i], c.dataset.n); });
  $("cause").addEventListener("keydown", (e) => {
    if (e.key !== "Enter" && e.key !== " ") return;
    const c = e.target.closest(".cause"); if (!c) return;
    e.preventDefault(); e.stopPropagation(); apriCausa(elencoCause[+c.dataset.i], c.dataset.n);
  });

  // ------------------------------------------------------------------ storico
  const storico = () => lsGet(K_STORICO, []);
  function aggContatore() {
    const n = storico().length, c = $("cntStorico");
    c.textContent = n; c.classList.toggle("on", n > 0);
  }
  function aggSalva(salvato) {
    if (ultimo) ultimo.salvato = salvato;
    const b = $("btnSalva");
    b.disabled = !!salvato;
    b.lastChild.textContent = salvato ? "Salvata nello storico ✓" : "Salva nello storico";
  }
  function salva() {
    if (!ultimo) return;
    const f = leggiModulo(), r = ultimo.r;
    const voce = {
      id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
      ts: ultimo.ts, impianto: f.impianto.trim(), pod: f.pod.trim(), tecnico: f.tecnico.trim(), note: f.note.trim(),
      modulo: f,
      esito: { ok: !!r.corretto, causa: r.corretto ? "" : (r.compatibili[0] ? r.compatibili[0].testo : "Nessuna ipotesi standard"),
               rapporto: isNaN(r.rapporto) ? null : r.rapporto, P: r.P_cci, Q: r.Q_cci, S_calc: r.S_calc, inserzione: r.inserzione },
    };
    const s = storico(); s.unshift(voce);
    if (!lsSet(K_STORICO, s)) { toast("Spazio del browser esaurito: esporta e svuota lo storico"); return; }
    aggSalva(true); aggContatore();
    toast(voce.impianto ? `Verifica salvata: ${voce.impianto}` : "Verifica salvata (senza nome impianto)");
  }
  $("btnSalva").addEventListener("click", salva);

  function disegnaStorico() {
    const q = $("stCerca").value.trim().toLowerCase();
    const tutte = storico();
    const s = tutte.filter((v) => !q || [v.impianto, v.pod, v.tecnico, v.note].join(" ").toLowerCase().includes(q));
    if (!tutte.length) { $("stLista").innerHTML = `<div class="stvuoto">Nessuna verifica salvata.<br>Dopo un calcolo usa <b>Salva nello storico</b>.</div>`; return; }
    if (!s.length) { $("stLista").innerHTML = `<div class="stvuoto">Nessuna verifica corrisponde alla ricerca.</div>`; return; }
    // raggruppa per impianto (prima/dopo la correzione vicine)
    const gruppi = new Map();
    s.forEach((v) => { const k = v.impianto || "Senza nome impianto"; if (!gruppi.has(k)) gruppi.set(k, []); gruppi.get(k).push(v); });
    let h = "";
    gruppi.forEach((voci, nome) => {
      h += `<div class="stgrp">${esc(nome)}${voci[0].pod ? " · " + esc(voci[0].pod) : ""} — ${voci.length} ${voci.length === 1 ? "verifica" : "verifiche"}</div>`;
      voci.forEach((v) => {
        const e = v.esito;
        h += `<div class="stitem"><span class="es ${e.ok ? "ok" : "ko"}" title="${e.ok ? "Corretto" : "Non congruente"}"></span>
          <div><div class="t">${dataOra(v.ts)} · ${e.ok ? "Collegamento corretto" : "Non congruente"}</div>
          <div class="m">${e.ok ? "" : esc(e.causa) + "<br>"}P ${sg(e.P)} kW · Q ${sg(e.Q)} kvar · rapporto ${e.rapporto == null ? "—" : fmt(e.rapporto, 3)} · ${e.inserzione === "ARON" ? "Aron" : "3 TA"}${v.tecnico ? " · " + esc(v.tecnico) : ""}${v.note ? "<br>" + esc(v.note) : ""}</div></div>
          <div class="bt"><button type="button" data-a="apri" data-id="${v.id}">Apri</button><button type="button" data-a="stampa" data-id="${v.id}">Verbale</button><button type="button" class="del" data-a="del" data-id="${v.id}" title="Elimina">✕</button></div></div>`;
      });
    });
    $("stLista").innerHTML = h;
  }
  function caricaVoce(v) {
    scriviModulo(v.modulo);
    const ok = calcola();
    if (ok) { ultimo.ts = v.ts; aggSalva(true); }
    lsSet(K_BOZZA, leggiModulo());
    return ok;
  }
  $("stLista").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-a]"); if (!b) return;
    const s = storico(), v = s.find((x) => x.id === b.dataset.id); if (!v) return;
    if (b.dataset.a === "apri") { chiudi(false); setTimeout(() => caricaVoce(v), 50); }
    else if (b.dataset.a === "stampa") { chiudi(false); setTimeout(() => { if (caricaVoce(v)) stampa(); }, 120); }
    else if (b.dataset.a === "del") {
      if (!confirm(`Eliminare la verifica del ${dataOra(v.ts)}${v.impianto ? " (" + v.impianto + ")" : ""}?`)) return;
      lsSet(K_STORICO, s.filter((x) => x.id !== v.id)); aggContatore(); disegnaStorico();
    }
  });
  $("btnStorico").addEventListener("click", () => { $("stCerca").value = ""; disegnaStorico(); apri("dlgSt"); });
  $("stCerca").addEventListener("input", disegnaStorico);
  $("stEsporta").addEventListener("click", () => {
    const s = storico();
    if (!s.length) { toast("Lo storico è vuoto"); return; }
    const testo = JSON.stringify({ app: "verifica-ta-cci", versione: 1, esportato: new Date().toISOString(), verifiche: s }, null, 1);
    const nome = `storico-verifiche-ta-${new Date().toISOString().slice(0, 10)}.json`;
    if (NATIVO) { NATIVO.salvaFile(nome, testo); return; }   // l'app chiede dove salvare
    const blob = new Blob([testo], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = nome;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  });
  $("stImporta").addEventListener("change", async (e) => {
    const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    try {
      const dati = JSON.parse(await f.text());
      const nuove = Array.isArray(dati) ? dati : dati.verifiche;
      if (!Array.isArray(nuove)) throw new Error("formato non riconosciuto");
      const s = storico(), ids = new Set(s.map((x) => x.id));
      let n = 0;
      nuove.forEach((v) => { if (v && v.id && v.modulo && v.esito && !ids.has(v.id)) { s.push(v); ids.add(v.id); n++; } });
      s.sort((a, b) => b.ts - a.ts);
      lsSet(K_STORICO, s); aggContatore(); disegnaStorico();
      toast(n ? `Importate ${n} verifiche` : "Nessuna verifica nuova da importare");
    } catch (err) { toast("File non valido: " + err.message); }
  });

  // ------------------------------------------------------------------ verbale
  function stampa() {
    if (!ultimo) return;
    const r = ultimo.r, inp = ultimo.input, f = leggiModulo();
    const ok = !!r.corretto, lista = causeDa(r);
    const riga = (k, v) => `<tr><th>${k}</th><td>${v}</td></tr>`;
    const val = (v, d, um) => `<td class="num">${v == null ? "—" : fmt(v, d)} ${um}</td>`;
    let h = `<div class="vh"><div><h1>Verbale di verifica collegamento analizzatore</h1>
      <div class="s">Punto di consegna · convenzione CCI (P &gt; 0 immissione, P &lt; 0 prelievo)</div></div>
      <div class="s">${dataOra(ultimo.ts)}</div></div>`;
    h += `<h2>Dati della verifica</h2><table>${riga("Impianto", esc(f.impianto) || "—")}${riga("POD / codice", esc(f.pod) || "—")}
      ${riga("Tecnico", esc(f.tecnico) || "—")}${riga("Data e ora della verifica", dataOra(ultimo.ts))}${f.note ? riga("Note", esc(f.note)) : ""}</table>`;
    h += `<h2>Valori letti sull'analizzatore</h2><table>
      <tr><th>Potenza attiva P</th><td class="num">${sg(inp.P, 2)} kW</td><th>Potenza reattiva Q</th><td class="num">${sg(inp.Q, 2)} kvar</td></tr>
      <tr><th>V12</th>${val(inp.V[0], 1, "V")}<th>I1</th>${val(inp.I[0], 2, "A")}</tr>
      <tr><th>V23</th>${val(inp.V[1], 1, "V")}<th>${inp.inserzione === "ARON" ? "I2 calcolata" : "I2"}</th>${val(inp.I[1], 2, "A")}</tr>
      <tr><th>V31</th>${val(inp.V[2], 1, "V")}<th>I3</th>${val(inp.I[2], 2, "A")}</tr>
      <tr><th>Inserzione</th><td>${inp.inserzione === "ARON" ? "Aron · 2 TA (L1, L3)" : "3 TA (3 elementi)"}</td><th>Flusso atteso</th><td>${{ immissione: "Immissione", prelievo: "Prelievo", entrambi: "Non noto" }[inp.flusso]}</td></tr>
      <tr><th>cosφ minimo plausibile</th><td class="num">${fmt(inp.cosmin, 2)}</td><th>Tolleranza</th><td class="num">${fmt(inp.tol * 100, 0)} %</td></tr></table>`;
    h += `<h2>Grandezze calcolate</h2><table>
      ${riga("Potenza ideale a cosφ = 1 (√3 · V · I)", `<b>${fmt(r.S_calc)} kW</b> &nbsp;(Vmed ${fmt(r.vMed, 1)} V · Imed ${fmt(r.iMed, 2)} A)`)}
      ${riga("Potenza apparente misurata √(P²+Q²)", `${fmt(r.S_mis)} kVA`)}
      ${riga("Fattore di potenza misurato", r.S_mis > 0 ? `${fmt(r.pf_mis, 3)} (${esc(tcos(r.phi_mis))})` : "—")}
      ${riga("Rapporto S misurata / S calcolata (atteso ≈ 1)", isNaN(r.rapporto) ? "—" : fmt(r.rapporto, 3))}</table>`;
    h += `<div class="esito ${ok ? "ok" : "ko"}"><b>${ok ? "✔ COLLEGAMENTO CORRETTO" : "✘ COLLEGAMENTO NON CONGRUENTE"}</b><br>
      ${ok ? "Funzionamento: " + esc(tcos(r.corretto.phi))
        : r.compatibili.length ? "Causa più probabile: " + esc(r.compatibili[0].testo) : "Nessuna ipotesi di cablaggio standard spiega i valori entro la tolleranza."}</div>`;
    h += `<h2>Controlli preliminari</h2><ul style="margin:4px 0 0 18px;padding:0">${r.controlli.map(([l, t]) => `<li><b>[${l}]</b> ${esc(virg(t))}</li>`).join("")}</ul>`;
    if (lista.length) {
      h += `<h2>${ok ? "Ipotesi alternative compatibili (da escludere in campo)" : r.compatibili.length ? "Possibili cause, dalla più probabile" : "Ipotesi più vicine"}</h2>`;
      lista.forEach((x, i) => {
        h += `<div class="causa${!ok && i === 0 ? "" : " breve"}"><div class="ct">${i + 1}. ${esc(x.testo)}</div>
          <div class="cm">Funzionamento reale: ${esc(tcos(x.phi))} · scarto ${fmt(x.err * 100, 1)}%</div>`;
        if (!ok && i === 0) {
          const d = Verifica.spiega(x, r);
          if (d.cosa.length) h += `<p><b>Cosa significa.</b> ${d.cosa.map(esc).join(" ")}</p>`;
          if (d.effetto.length) h += `<p><b>Effetto sulle misure.</b> ${d.effetto.map(esc).join(" ")}</p>`;
          if (d.passi.length) {
            h += `<p><b>Come correggere i collegamenti:</b></p><div class="vwarn">⚠ Mai aprire il secondario di un TA sotto carico: prima di toccare i fili S1/S2 chiudere i ponticelli di cortocircuito della morsettiera di prova. Operare secondo le procedure di sicurezza (CEI 11-27) e con i DPI previsti.</div><ol>`;
            let aperto = false;
            d.passi.forEach((t) => {
              if (/^\s+•/.test(t)) { if (!aperto) { h += "<ul>"; aperto = true; } h += `<li>${esc(t.replace(/^\s+•\s*/, ""))}</li>`; }
              else { if (aperto) { h += "</ul>"; aperto = false; } h += `<li>${esc(t)}`; }
            });
            if (aperto) h += "</ul>";
            h += "</ol>";
          }
          if (d.alternativa.length) h += `<p><b>Da verificare prima di intervenire.</b> ${d.alternativa.map(esc).join(" ")}</p>`;
          if (d.attesi) h += `<p><b>Valori attesi dopo la correzione:</b> P ${sg(d.attesi.P)} kW · Q ${sg(d.attesi.Q)} kvar · cosφ ${fmt(d.attesi.cos, 3)}</p>`;
        }
        h += `</div>`;
      });
    }
    h += `<div class="firme"><div>Il tecnico${f.tecnico ? ": " + esc(f.tecnico) : ""}</div><div>Data e firma</div></div>
      <div class="vf">Diagnosi basata sui totali di P e Q con carico circa equilibrato: con carichi molto squilibrati o distorti il risultato è indicativo e alcune combinazioni di errori danno gli stessi valori. Verificare in campo prima di modificare i collegamenti. — Generato con Verifica TA · CCI</div>`;
    $("verbale").innerHTML = h;
    const titoloPrima = document.title;
    document.title = `Verbale verifica TA${f.impianto ? " - " + f.impianto : ""} - ${new Date(ultimo.ts).toISOString().slice(0, 10)}`;
    const ripristina = () => { document.title = titoloPrima; window.removeEventListener("afterprint", ripristina); };
    window.addEventListener("afterprint", ripristina);
    if (NATIVO) { setTimeout(() => { NATIVO.stampa(document.title); ripristina(); }, 30); return; }
    setTimeout(() => window.print(), 30);
  }
  $("btnStampa").addEventListener("click", stampa);

  // ------------------------------------------------------------------ pulsanti
  $("btnCalc").addEventListener("click", calcola);
  $("btnEx").addEventListener("click", () => {
    scriviModulo({ P: "23,4", Q: "-3,1", V12: "400", V23: "398", V31: "401", I1: "108", I2: "105", I3: "110",
                   st: { ins: "3TA", flusso: "immissione" } });
    lsSet(K_BOZZA, leggiModulo()); calcola();
  });
  $("btnClr").addEventListener("click", () => {
    ["P", "Q", "V12", "V23", "V31", "I1", "I2", "I3", "note"].forEach((k) => ($(k).value = ""));
    ultimo = null; $("res").hidden = true; $("empty").hidden = false; $("errMsg").textContent = "";
    lsSet(K_BOZZA, leggiModulo()); $("P").focus();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { chiudi(false); return; }
    if (e.key === "Enter" && !aperta && !e.target.closest(".cause") && !e.target.closest("button")) { e.preventDefault(); calcola(); }
  });

  // ------------------------------------------------------------------ installazione / offline
  let promptInstalla = null;
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); promptInstalla = e; $("btnInstalla").hidden = false; });
  $("btnInstalla").addEventListener("click", async () => {
    if (!promptInstalla) return;
    promptInstalla.prompt();
    try { await promptInstalla.userChoice; } catch (e) {}
    promptInstalla = null; $("btnInstalla").hidden = true;
  });
  window.addEventListener("appinstalled", () => { $("btnInstalla").hidden = true; toast("App installata"); });
  if ("serviceWorker" in navigator && location.protocol !== "file:") {
    navigator.serviceWorker.register("sw.js").then(() => navigator.serviceWorker.ready)
      .then(() => { $("statoOffline").textContent = "· Disponibile anche offline."; }).catch(() => {});
  }

  // ------------------------------------------------------------------ avvio
  window.vtaToast = toast;                    // usato dall'app Android (esito salvataggi)
  if (NATIVO) {                               // testi adatti all'app
    document.querySelectorAll(".piede, #dlgSt .note, #dlgSt .hint, #dlgSt p").forEach((el) => {
      el.innerHTML = el.innerHTML.replace("solo in questo browser su questo dispositivo", "solo in questa app su questo telefono")
                                 .replace("solo in questo browser", "solo in questa app");
    });
  }
  const bozza = lsGet(K_BOZZA, null);
  if (bozza) scriviModulo(bozza); else aggIns();
  aggContatore();
})();
