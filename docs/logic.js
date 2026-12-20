/*
 * Logica di verifica collegamento analizzatore - porting dello script Python
 * verifica_collegamento_analizzatore.py
 *
 * Convenzione CCI (generatore): P > 0 immissione, P < 0 prelievo;
 * Q > 0 reattiva erogata, Q < 0 reattiva assorbita.
 * Internamente si lavora in convenzione utilizzatore (P_u = -P, Q_u = -Q).
 */
(function (root) {
  "use strict";
  const SQRT3 = Math.sqrt(3);
  const THETA = [0, -120, 120];
  const NOMI = ["L1", "L2", "L3"];
  const rad = (d) => (d * Math.PI) / 180;
  const deg = (r) => (r * 180) / Math.PI;

  // --- numeri complessi minimi
  const C = (re, im) => ({ re, im: im || 0 });
  const cexp = (d) => C(Math.cos(rad(d)), Math.sin(rad(d)));
  const add = (a, b) => C(a.re + b.re, a.im + b.im);
  const sub = (a, b) => C(a.re - b.re, a.im - b.im);
  const mul = (a, b) => C(a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re);
  const scl = (a, k) => C(a.re * k, a.im * k);
  const conj = (a) => C(a.re, -a.im);
  const cabs = (a) => Math.hypot(a.re, a.im);
  const cdiv = (a, b) => {
    const d = b.re * b.re + b.im * b.im;
    return C((a.re * b.re + a.im * b.im) / d, (a.im * b.re - a.re * b.im) / d);
  };
  const phase = (a) => deg(Math.atan2(a.im, a.re));

  function permutations(arr) {
    if (arr.length <= 1) return [arr.slice()];
    const out = [];
    arr.forEach((x, i) => {
      const rest = arr.slice(0, i).concat(arr.slice(i + 1));
      permutations(rest).forEach((p) => out.push([x].concat(p)));
    });
    return out;
  }
  function product(vals, n) {
    if (n === 0) return [[]];
    const out = [];
    product(vals, n - 1).forEach((p) => vals.forEach((v) => out.push(p.concat([v]))));
    return out;
  }
  const eq = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);
  const isRot = (p) => eq(p, [1, 2, 0]) || eq(p, [2, 0, 1]);
  const costoPerm = (p) => (eq(p, [0, 1, 2]) ? 0 : isRot(p) ? 1 : 1.2);
  function costoSegni(s) {
    const n = s.filter((x) => x < 0).length;
    return n === s.length && n > 1 ? 1 : n;
  }
  // ------------------------------------------------------------------ //
  //  Generazione ipotesi (dati strutturati: il testo è creato da titolo())
  // ------------------------------------------------------------------ //
  function ipotesi3Elementi(I, vf) {
    const out = [];
    permutations([0, 1, 2]).forEach((perm) => {
      product([1, -1], 3).forEach((segni) => {
        let K = C(0, 0);
        for (let k = 0; k < 3; k++)
          K = add(K, scl(cexp(THETA[k] - THETA[perm[k]]), segni[k] * vf * I[k]));
        out.push({
          tipo: "3TA", perm, segni, mancante: null,
          K: scl(K, 1 / 1000), I2_att: null,
          compl: costoPerm(perm) + costoSegni(segni),
          corretto: eq(perm, [0, 1, 2]) && eq(segni, [1, 1, 1]),
        });
      });
    });
    for (let k = 0; k < 3; k++) {
      let s = 0;
      for (let j = 0; j < 3; j++) if (j !== k) s += vf * I[j];
      out.push({ tipo: "3TA", perm: [0, 1, 2], segni: [1, 1, 1], mancante: k,
                 K: C(s / 1000, 0), I2_att: null, compl: 1, corretto: false });
    }
    out.forEach((h) => (h.testo = titolo(h)));
    return out;
  }

  function ipotesiAron(I, vf) {
    const Iin = [I[0], I[2]];
    const out = [];
    permutations([0, 1, 2]).forEach((vperm) => {
      const uA = scl(sub(cexp(THETA[vperm[0]]), cexp(THETA[vperm[1]])), vf);
      const uB = scl(sub(cexp(THETA[vperm[2]]), cexp(THETA[vperm[1]])), vf);
      [false, true].forEach((scambio) => {
        const fasi = scambio ? [2, 0] : [0, 2];
        product([1, -1], 2).forEach((segni) => {
          const iA = scl(cexp(THETA[fasi[0]]), segni[0] * Iin[0]);
          const iB = scl(cexp(THETA[fasi[1]]), segni[1] * Iin[1]);
          out.push({
            tipo: "ARON", vperm, scambio, segni, mancante: null,
            K: scl(add(mul(uA, conj(iA)), mul(uB, conj(iB))), 1 / 1000),
            I2_att: cabs(add(iA, iB)),
            compl: costoPerm(vperm) + (scambio ? 1 : 0) + costoSegni(segni),
            corretto: eq(vperm, [0, 1, 2]) && !scambio && eq(segni, [1, 1]),
          });
        });
      });
    });
    const uA = scl(sub(C(1, 0), cexp(THETA[1])), vf);
    const uB = scl(sub(cexp(THETA[2]), cexp(THETA[1])), vf);
    const iA = scl(cexp(THETA[0]), Iin[0]);
    const iB = scl(cexp(THETA[2]), Iin[1]);
    out.push({ tipo: "ARON", vperm: [0, 1, 2], scambio: false, segni: [1, 1], mancante: 0,
               K: scl(mul(uB, conj(iB)), 1 / 1000), I2_att: null, compl: 1, corretto: false });
    out.push({ tipo: "ARON", vperm: [0, 1, 2], scambio: false, segni: [1, 1], mancante: 1,
               K: scl(mul(uA, conj(iA)), 1 / 1000), I2_att: null, compl: 1, corretto: false });
    out.forEach((h) => (h.testo = titolo(h)));
    return out;
  }

  const fx = (x, d) => x.toFixed(d).replace(".", ",");
  const elenco = (arr) => arr.length <= 1 ? arr.join("") : arr.slice(0, -1).join(", ") + " e " + arr[arr.length - 1];
  const inversa = (p) => { const q = []; p.forEach((v, i) => (q[v] = i)); return q; };

  /** Fasi (0..2) dei TA con polarità invertita, riferite al TA fisico. */
  function taInvertiti(h) {
    if (h.tipo === "3TA") return [0, 1, 2].filter((k) => h.segni[k] < 0).map((k) => ({ fase: h.perm[k], ingr: k }));
    const fasi = h.scambio ? [2, 0] : [0, 2];
    return [0, 1].filter((k) => h.segni[k] < 0).map((k) => ({ fase: fasi[k], ingr: k === 0 ? 0 : 2 }));
  }

  /** Titolo breve e non ambiguo dell'ipotesi. */
  function titolo(h) {
    if (h.corretto) return "COLLEGAMENTO CORRETTO";
    const parti = [];
    if (h.tipo === "3TA") {
      if (h.mancante != null)
        return `Elemento di misura ${NOMI[h.mancante]} assente: manca la tensione ${NOMI[h.mancante]} o la corrente del TA ${NOMI[h.mancante]} non arriva all'analizzatore`;
      if (isRot(h.perm))
        parti.push("TA collegati agli ingressi di corrente sbagliati, spostati di una fase (" +
          [0, 1, 2].map((k) => `ingresso I${k + 1} ← TA ${NOMI[h.perm[k]]}`).join(", ") + ") — oppure voltmetriche ruotate");
      else if (!eq(h.perm, [0, 1, 2])) {
        const ab = [0, 1, 2].filter((k) => h.perm[k] !== k);
        parti.push(`TA ${NOMI[ab[0]]} e TA ${NOMI[ab[1]]} scambiati di posto (ciascuno è sull'ingresso dell'altro) — oppure voltmetriche ${NOMI[ab[0]]}/${NOMI[ab[1]]} scambiate`);
      }
    } else {
      if (h.mancante != null)
        return h.mancante === 0
          ? "Elemento 1 dell'Aron (V12 · I1) non misura: manca la tensione sul morsetto V1 o la corrente del TA L1"
          : "Elemento 2 dell'Aron (V32 · I3) non misura: manca la tensione sul morsetto V3 o la corrente del TA L3";
      if (!eq(h.vperm, [0, 1, 2]))
        parti.push("Voltmetriche collegate alle fasi sbagliate (" +
          [0, 1, 2].map((k) => `morsetto V${k + 1} ← fase ${NOMI[h.vperm[k]]}`).join(", ") + ")");
      if (h.scambio) parti.push("TA L1 e TA L3 scambiati di posto (TA L1 sull'ingresso I3, TA L3 sull'ingresso I1)");
    }
    const inv = taInvertiti(h);
    const nTot = h.tipo === "3TA" ? 3 : 2;
    if (inv.length) {
      const nomi = inv.map((x) => "TA " + NOMI[x.fase]);   // usato per il singolare
      if (inv.length === nTot)
        parti.push(`Polarità invertita di ${nTot === 3 ? "tutti e tre i TA" : "entrambi i TA"} (S1↔S2 o TA montati al contrario; le fasi sono giuste, è sbagliato solo il verso)`);
      else
        parti.push(`Polarità invertita ${inv.length > 1 ? "dei TA " + elenco(inv.map((x) => NOMI[x.fase])) : "del " + nomi[0]} (S1↔S2 o ${inv.length > 1 ? "TA montati" : "TA montato"} al contrario; ${inv.length > 1 ? "le fasi sono giuste" : "la fase è giusta"}, è sbagliato solo il verso)`);
    }
    return parti.join(" + ");
  }

  /**
   * Scheda di dettaglio per un'ipotesi: { titolo, cosa[], effetto[], passi[], alternativa[], attesi }
   */
  function spiega(h, r) {
    const cosa = [], passi = [], alternativa = [], effetto = [];
    const S_calc = r.S_calc;
    const kRel = S_calc > 0 ? cabs(h.K) / S_calc : 0;
    const ang = phase(h.K);

    // --- effetto sulle misure
    if (h.corretto) effetto.push("Con questo collegamento l'analizzatore misura correttamente: √(P²+Q²) coincide con √3·V·I.");
    else if (kRel < 0.05)
      effetto.push("Con questo errore i contributi delle fasi si annullano quasi del tutto: P e Q risultano quasi nulle anche con correnti normali.");
    else {
      let t = `Con questo errore l'analizzatore misura una potenza apparente pari a circa il ${fx(kRel * 100, 0)}% di quella reale`;
      const a = ((ang + 540) % 360) - 180;
      if (Math.abs(a) < 3) t += ", con lo stesso angolo";
      else if (Math.abs(Math.abs(a) - 180) < 3) t += " ma con P e Q di segno opposto (immissione letta come prelievo e viceversa)";
      else t += `, con il vettore ruotato di ${a > 0 ? "+" : ""}${fx(a, 0)}° (cosφ e segni di P/Q falsati)`;
      effetto.push(t + ".");
    }
    if (h.tipo === "ARON" && h.I2_att != null && r.iMed > 0)
      effetto.push(`L'I2 calcolata dall'analizzatore in questo caso vale circa ${fx(h.I2_att / r.iMed, 2)} × I1 (con collegamento corretto ≈ 1,00).`);

    const txtV = (perm, labelTerm) => perm.map((f, k) => `${labelTerm}${k + 1} → ${NOMI[f]}`).join(", ");

    if (h.tipo === "3TA") {
      const P = h.perm, inv = taInvertiti(h);
      if (h.mancante != null) {
        const n = NOMI[h.mancante], k = h.mancante + 1;
        cosa.push(`L'elemento di misura della fase ${n} (tensione ${n} × corrente I${k}) non contribuisce alla potenza: l'analizzatore somma solo le altre due fasi, per questo legge circa 2/3 della potenza reale.`);
        cosa.push(`Cause tipiche: tensione ${n} assente sul morsetto voltmetrico (fusibile/sezionatore TV aperto, morsetto allentato), oppure corrente del TA ${n} che non arriva all'ingresso I${k} (ponticello di cortocircuito della morsettiera di prova rimasto chiuso, filo interrotto).`);
        passi.push(`Misurare con il multimetro la tensione sul morsetto voltmetrico ${n} dell'analizzatore (verso N o verso le altre fasi) e controllare fusibili e sezionatore delle voltmetriche.`);
        passi.push(`Verificare che sulla morsettiera di prova amperometrica il ponticello di cortocircuito del TA ${n} sia APERTO (in servizio) e che i fili S1/S2 siano serrati sull'ingresso I${k}.`);
        passi.push(`Controllare sul display che la corrente I${k} e la tensione ${n} siano coerenti con le altre due fasi.`);
      } else {
        if (!eq(P, [0, 1, 2])) {
          const rot = isRot(P);
          cosa.push(rot
            ? "Ogni TA è collegato all'ingresso di corrente di un'altra fase: l'analizzatore moltiplica ciascuna tensione per la corrente di una fase diversa, sfasata di 120°. Non si tratta di un'inversione di verso, ma di posizione."
            : "Due TA sono collegati ognuno all'ingresso di corrente dell'altro: per quelle due fasi l'analizzatore abbina tensione e corrente sbagliate (sfasate di 120°).");
          cosa.push("Situazione attuale ipotizzata: " + [0, 1, 2].map((k) => `ingresso I${k + 1} ← TA ${NOMI[P[k]]}`).join(", ") + ".");
          cosa.push("Dai soli valori di P e Q non si distingue questo caso da quello, del tutto equivalente, in cui i TA sono giusti e sono invece le voltmetriche ad essere spostate: prima di intervenire verificare quale dei due collegamenti è errato (seguire i cavi, usare un sequenziometro o una pinza amperometrica sui singoli cavi di fase).");
          const daSpostare = [0, 1, 2].filter((k) => P[k] !== k);
          passi.push("Se l'errore è sui TA: con i secondari CORTOCIRCUITATI, spostare la coppia di fili di ciascun TA (S1 e S2 insieme, mantenendone l'ordine) sul suo ingresso:");
          daSpostare.forEach((k) => passi.push(`   • TA ${NOMI[P[k]]}: dall'ingresso I${k + 1} all'ingresso I${P[k] + 1}`));
          const Q = inversa(P);
          alternativa.push("Se invece i TA sono corretti e l'errore è sulle voltmetriche, la situazione attuale è: " +
            [0, 1, 2].map((k) => `morsetto V${k + 1} ← fase ${NOMI[Q[k]]}`).join(", ") + ".");
          alternativa.push("Correzione: riportare " + [0, 1, 2].filter((k) => Q[k] !== k).map((k) => `il filo del morsetto V${k + 1} sulla fase ${NOMI[k]}`).join(", ") +
            " (togliere tensione o aprire i fusibili delle voltmetriche prima di intervenire). Se anche le polarità risultano invertite, valutarle dopo questa correzione.");
        }
        if (inv.length) {
          const nTA = inv.length === 3 ? "tutti e tre i TA" : inv.length === 1 ? "TA " + NOMI[inv[0].fase] : "i TA " + elenco(inv.map((x) => NOMI[x.fase]));
          cosa.push(`${inv.length === 1 ? "Il " + nTA + " è collegato" : nTA.charAt(0).toUpperCase() + nTA.slice(1) + " sono collegati"} alla fase giusta, ma con il VERSO invertito: la corrente entra nell'analizzatore al contrario (sfasata di 180°). NON bisogna scambiare una fase con un'altra: bisogna girare il verso ${inv.length === 1 ? "di quel TA" : "di quei TA"}.`);
          cosa.push("Cause tipiche: TA montato al contrario sul cavo o sulla barra (lato P1/P2 girato rispetto al senso di riferimento) oppure fili del secondario S1 e S2 invertiti sui morsetti dell'analizzatore.");
          if (inv.length === 3)
            cosa.push("Con tutti i TA invertiti il collegamento è coerente ma P e Q hanno segno opposto: l'immissione appare come prelievo e viceversa.");
          passi.push("Con i secondari dei TA CORTOCIRCUITATI (ponticelli della morsettiera di prova chiusi):");
          inv.forEach((x) => {
            const ingr = eq(P, [0, 1, 2]) ? x.ingr + 1 : x.fase + 1;
            passi.push(`   • TA ${NOMI[x.fase]}: scambiare tra loro i due fili S1 e S2 sull'ingresso I${ingr} dell'analizzatore`);
          });
          passi.push("In alternativa girare fisicamente il TA (scambiare il lato P1/P2) oppure, se l'analizzatore lo consente, invertire il segno della corrente di quella fase da menù.");
          if (inv.length === 3)
            passi.push("Prima di intervenire verificare che il senso di flusso atteso impostato (immissione/prelievo) corrisponda davvero a quello reale in quel momento: con flusso sbagliato questa ipotesi è solo apparente.");
        }
        if (!eq(P, [0, 1, 2]) && inv.length)
          passi.push("Ordine consigliato: prima riportare ogni TA sul proprio ingresso, poi correggere le polarità, quindi ripetere la verifica.");
      }
    } else {
      const inv = taInvertiti(h);
      if (h.mancante != null) {
        const e1 = h.mancante === 0;
        cosa.push(`Nell'inserzione Aron la potenza è la somma di due elementi: V12 · I1 e V32 · I3. Qui l'elemento ${e1 ? "1 (V12 · I1)" : "2 (V32 · I3)"} non contribuisce.`);
        cosa.push(`Cause tipiche: tensione assente sul morsetto ${e1 ? "V1" : "V3"} (fusibile/sezionatore TV aperto, morsetto allentato) oppure corrente del TA ${e1 ? "L1" : "L3"} che non arriva all'ingresso ${e1 ? "I1" : "I3"} (ponticello di cortocircuito chiuso, filo interrotto).`);
        passi.push(`Misurare la tensione ${e1 ? "V12" : "V32"} direttamente sui morsetti dell'analizzatore e controllare fusibili e sezionatore delle voltmetriche.`);
        passi.push(`Verificare che il ponticello di cortocircuito del TA ${e1 ? "L1" : "L3"} sulla morsettiera di prova sia aperto e che S1/S2 siano serrati sull'ingresso ${e1 ? "I1" : "I3"}.`);
      } else {
        if (!eq(h.vperm, [0, 1, 2])) {
          cosa.push("Le voltmetriche non arrivano ai morsetti giusti: in Aron il morsetto V2 è il riferimento comune dei due elementi (V12 e V32), quindi qualsiasi scambio falsa entrambe le misure.");
          cosa.push("Situazione attuale ipotizzata: " + h.vperm.map((f, k) => `morsetto V${k + 1} ← fase ${NOMI[f]}`).join(", ") + ".");
          passi.push("Togliere tensione alle voltmetriche (aprire fusibili/sezionatore TV) e riportarle così: " + txtV([0, 1, 2], "V") + ":");
          [0, 1, 2].filter((k) => h.vperm[k] !== k).forEach((k) =>
            passi.push(`   • il filo ora sul morsetto V${k + 1} (fase ${NOMI[h.vperm[k]]}) va spostato sul morsetto V${h.vperm[k] + 1}`));
        }
        if (h.scambio) {
          cosa.push("Il TA della fase L1 è collegato all'ingresso I3 e quello della fase L3 all'ingresso I1: ogni corrente viene abbinata alla tensione sbagliata.");
          passi.push("Con i secondari CORTOCIRCUITATI, scambiare di posto le due coppie di fili: la coppia S1/S2 del TA L1 sull'ingresso I1 e quella del TA L3 sull'ingresso I3, mantenendo l'ordine S1/S2 di ciascuna.");
        }
        if (inv.length) {
          const nTA = inv.length === 2 ? "entrambi i TA" : "TA " + NOMI[inv[0].fase];
          cosa.push(`${inv.length === 2 ? "Entrambi i TA sono collegati" : "Il " + nTA + " è collegato"} alla fase giusta, ma con il VERSO invertito (corrente sfasata di 180°). NON va scambiata una fase con l'altra: va girato il verso ${inv.length === 2 ? "dei due TA" : "di quel TA"}.`);
          if (inv.length === 1)
            cosa.push("Indizio tipico: l'I2 che l'analizzatore calcola da I1 e I3 risulta circa 1,73 volte (√3) le altre correnti invece che uguale.");
          else
            cosa.push("Con entrambi i TA invertiti P e Q hanno segno opposto: l'immissione appare come prelievo e viceversa.");
          passi.push("Con i secondari dei TA CORTOCIRCUITATI:");
          inv.forEach((x) => {
            const ingr = h.scambio ? (x.fase === 0 ? 1 : 3) : x.ingr + 1;
            passi.push(`   • TA ${NOMI[x.fase]}: scambiare tra loro i fili S1 e S2 sull'ingresso I${ingr}`);
          });
          passi.push("In alternativa girare fisicamente il TA (lato P1/P2) o invertire il segno della corrente da menù, se previsto.");
        }
      }
      if (!h.corretto && h.mancante == null)
        alternativa.push("In inserzione Aron combinazioni diverse di errori possono dare esattamente gli stessi valori di P e Q: controllare sempre le altre ipotesi compatibili e verificare in campo prima di modificare i collegamenti.");
    }

    let attesi = null;
    if (h.phi != null && S_calc > 0 && cabs(h.K) > 0) {
      const Sreal = S_calc * (r.S_mis / cabs(h.K));
      const phiR = rad(h.phi);
      attesi = { P: -Sreal * Math.cos(phiR), Q: -Sreal * Math.sin(phiR), cos: Math.abs(Math.cos(phiR)) };
    }
    return { titolo: h.testo, cosa, effetto, passi, alternativa, attesi };
  }

  /**
   * P, Q convenzione CCI; V = [V12, V23, V31]; I = [I1, I2, I3] (in Aron I2 = calcolata o null)
   * opz: { cosphiMin, tolleranza, flusso: "immissione"|"prelievo"|"entrambi", inserzione: "3TA"|"ARON" }
   */
  function analizza(P, Q, V, I, opz) {
    opz = opz || {};
    const cosphiMin = opz.cosphiMin ?? 0.7;
    const tol = opz.tolleranza ?? 0.1;
    const flusso = opz.flusso || "immissione";
    const aron = (opz.inserzione || "3TA").toUpperCase() === "ARON";

    const P_cci = P, Q_cci = Q;
    const Pu = -P, Qu = -Q;
    const vMed = (V[0] + V[1] + V[2]) / 3;
    const Ita = aron ? [I[0], I[2]] : I.slice();
    const iMed = Ita.reduce((a, b) => a + b, 0) / Ita.length;
    const vf = vMed / SQRT3;

    const S_calc = (SQRT3 * vMed * iMed) / 1000;
    const S_mis = Math.hypot(Pu, Qu);
    const pf_mis = S_mis > 0 ? Math.abs(Pu) / S_mis : NaN;
    const phi_mis = S_mis > 0 ? deg(Math.atan2(Qu, Pu)) : NaN;
    const rapporto = S_calc > 0 ? S_mis / S_calc : NaN;

    const controlli = [];
    const sbilV = vMed > 0 ? (Math.max(...V.map((v) => Math.abs(v - vMed))) / vMed) * 100 : 0;
    ["V12", "V23", "V31"].forEach((n, k) => {
      if (vMed > 0 && V[k] < 0.5 * vMed)
        controlli.push(["ERR", `${n} molto bassa (${V[k].toFixed(0)} V): manca una fase di tensione (fusibile TV/voltmetrico, morsetto).`]);
    });
    if (sbilV > 5) controlli.push(["ATT", `Squilibrio tensioni ${sbilV.toFixed(1)}% (>5%): verificare voltmetriche e fusibili TV.`]);
    else controlli.push(["OK", `Tensioni concatenate equilibrate (squilibrio ${sbilV.toFixed(1)}%).`]);

    const nomiTa = aron ? ["I1", "I3"] : ["I1", "I2", "I3"];
    const maxI = Math.max(...Ita);
    const sbilI = iMed > 0 ? (Math.max(...Ita.map((i) => Math.abs(i - iMed))) / iMed) * 100 : 0;
    Ita.forEach((i, k) => {
      if (iMed > 0 && i < 0.1 * maxI)
        controlli.push(["ERR", `${nomiTa[k]} quasi nulla (${i.toFixed(1)} A) con le altre presenti: TA aperto, cortocircuitato (ponticello di cortocircuito chiuso) o non collegato.`]);
    });
    if (sbilI > 30) controlli.push(["ATT", `Squilibrio correnti ${sbilI.toFixed(0)}%: possibile carico squilibrato o TA con rapporto diverso.`]);
    else controlli.push(["OK", `Correnti ragionevolmente equilibrate (squilibrio ${sbilI.toFixed(0)}%).`]);

    const I2calc = aron ? I[1] : null;
    if (aron && I2calc != null && iMed > 0) {
      const r2 = I2calc / iMed;
      if (Math.abs(r2 - SQRT3) < 0.15 * SQRT3)
        controlli.push(["ERR", `I2 calcolata = ${r2.toFixed(2)} × media(I1,I3) ≈ √3: tipico di UN solo TA invertito (I1 o I3).`]);
      else if (Math.abs(r2 - 1) <= 0.15)
        controlli.push(["OK", "I2 calcolata coerente con I1 e I3 (polarità relativa dei due TA corretta)."]);
      else
        controlli.push(["ATT", `I2 calcolata = ${r2.toFixed(2)} × media(I1,I3): atteso ≈ 1 (oppure √3 con un TA invertito); carico squilibrato o TA con rapporti diversi.`]);
    }

    let risultati = [];
    if (S_calc > 0) {
      const Sm = C(Pu, Qu);
      const ipotesi = aron ? ipotesiAron(I, vf) : ipotesi3Elementi(I, vf);
      risultati = ipotesi.map((h) => {
        const absK = cabs(h.K);
        const errMod = Math.abs(S_mis - absK) / S_calc;
        let err = errMod;
        if (aron && I2calc != null && h.I2_att != null && iMed > 0)
          err = Math.max(errMod, Math.abs(I2calc - h.I2_att) / iMed);
        let phiVero, plaus;
        if (absK < 0.05 * S_calc || S_mis < 0.05 * S_calc) {
          phiVero = null;
          plaus = absK < 0.05 * S_calc && S_mis < 0.05 * S_calc;
        } else {
          phiVero = phase(cdiv(Sm, h.K));
          const cp = Math.cos(rad(phiVero));
          const okPrel = cp >= cosphiMin, okImm = -cp >= cosphiMin;
          plaus = flusso === "immissione" ? okImm : flusso === "prelievo" ? okPrel : okImm || okPrel;
        }
        const capac = flusso === "prelievo" && phiVero != null && Math.sin(rad(phiVero)) < 0;
        const score = err + (plaus ? 0 : 1) + h.compl * 0.01 + (capac ? 0.03 : 0);
        return Object.assign({}, h, { err, phi: phiVero, plaus, score });
      });
      risultati.sort((a, b) => a.score - b.score);
    }
    const compatibili = risultati.filter((r) => r.plaus && r.err <= tol);
    const corretto = compatibili.find((r) => r.corretto) || null;

    return {
      vMed, iMed, S_calc, S_mis, pf_mis, phi_mis, rapporto, P_cci, Q_cci,
      flusso, inserzione: aron ? "ARON" : "3TA", tolleranza: tol,
      controlli, ipotesi: risultati, compatibili, corretto,
    };
  }

  function tipoCos(phi) {
    if (phi == null || Number.isNaN(phi)) return { testo: "n.d.", cos: null, flusso: "", natura: "" };
    const cp = Math.cos(rad(phi));
    const natura = Math.sin(rad(phi)) > 0 ? "reattiva assorbita / induttivo" : "reattiva erogata / capacitivo";
    const flusso = cp >= 0 ? "PRELIEVO" : "IMMISSIONE";
    return { testo: `cosφ ${Math.abs(cp).toFixed(3)} · ${natura} · ${flusso}`, cos: Math.abs(cp), natura, flusso };
  }

  const api = { analizza, tipoCos, spiega };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Verifica = api;
})(this);
