#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Verifica collegamento analizzatore di rete - punto di consegna (sistema trifase)

Convenzione segni (punto di consegna CCI, convenzione del generatore):
           P > 0 = IMMISSIONE in rete,  P < 0 = PRELIEVO (acquisto)
           Q > 0 = reattiva erogata,     Q < 0 = reattiva assorbita
Ingressi : P [kW], Q [kvar], tensioni concatenate V12, V23, V31 [V],
           correnti di fase I1, I2, I3 [A]  (valori letti sull'analizzatore)
Inserzione: 3 TA (misuratore a 3 elementi) oppure ARON (2 TA su L1 e L3, 3 fili:
           elementi V12·I1 e V32·I3; I2 è quella calcolata dall'analizzatore,
           facoltativa ma utile: con un TA invertito vale circa √3 volte I1/I3)
Uscite   : - potenza "ideale" a cosφ = 1  (P = S = √3·V·I, cioè tensioni × correnti)
           - verifica di congruenza fra P/Q misurate e V/I misurate
           - diagnosi dei possibili errori di cablaggio; cliccando su una causa si
             apre una finestra con spiegazione, effetto sulle misure, istruzioni
             di correzione dei collegamenti e valori attesi dopo la correzione

Interfaccia grafica
-------------------
Il calcolo è in Python; l'interfaccia (tema scuro) è una pagina servita in
locale su 127.0.0.1 e aperta in una finestra dedicata senza barre del browser:
  - Windows: Microsoft Edge (sempre presente su Windows 10/11) o Chrome;
  - Linux:   Google Chrome, Chromium, Edge o Brave;
  - se nessuno è disponibile si apre nel browser predefinito (es. Firefox).
Non servono librerie aggiuntive: basta Python 3.8+ (nessun tkinter).
Il programma termina da solo quando si chiude la finestra.

Avvio:  Windows -> doppio clic su avvia_verifica.bat
        Linux   -> ./avvia_verifica.sh
        oppure  python verifica_collegamento_analizzatore.py [--browser]

Modello usato per la diagnosi
-----------------------------
Si assume un carico circa equilibrato come angolo (stesso φ sulle tre fasi).
Per ogni ipotesi di cablaggio (permutazioni di correnti/voltmetriche sugli
ingressi × eventuali TA con polarità invertita, oppure un elemento che non
misura) si calcola la potenza complessa che lo strumento dovrebbe misurare:
    3 TA : S_mis = e^{jφ} · Σ_k  s_k · Vf · I_k · e^{jδ_k}
    Aron : S_mis = e^{jφ} · [ U_A · conj(I_A) + U_B · conj(I_B) ]
Dal confronto con P + jQ misurate si ricavano il modulo atteso e il φ "vero"
del carico: l'ipotesi è plausibile se il modulo torna e il cosφ ricavato è
realistico (≥ cosφ minimo impostato).
"""

import cmath
import itertools
import math

SQRT3 = math.sqrt(3.0)
THETA = [0.0, -120.0, 120.0]          # angoli delle fasi L1, L2, L3 (sequenza diretta)
NOMI = ["L1", "L2", "L3"]
IDENT = (0, 1, 2)
ROTAZIONI = ((1, 2, 0), (2, 0, 1))


def _e(deg):
    return cmath.exp(1j * math.radians(deg))


def fx(x, d):
    """Numero con virgola decimale."""
    return f"{x:.{d}f}".replace(".", ",")


def elenco(voci):
    voci = list(voci)
    return voci[0] if len(voci) == 1 else ", ".join(voci[:-1]) + " e " + voci[-1]


# --------------------------------------------------------------------------- #
#  Generazione ipotesi di cablaggio (dati strutturati)
# --------------------------------------------------------------------------- #
def _costo_segni(segni):
    n_inv = sum(1 for x in segni if x < 0)
    return 1 if (n_inv == len(segni) and n_inv > 1) else n_inv   # tutti invertiti = 1 errore


def _costo_perm(perm):
    if perm == IDENT:
        return 0
    return 1 if perm in ROTAZIONI else 1.2


def ipotesi_3_elementi(I, vf):
    """Misuratore a 3 elementi (3 TA).
    perm[k] = fase del TA collegato all'ingresso di corrente k;
    segni[k] = -1 se il TA sull'ingresso k ha polarità invertita."""
    out = []
    for perm in itertools.permutations(range(3)):
        for segni in itertools.product((1, -1), repeat=3):
            K = sum(segni[k] * vf * I[k] * _e(THETA[k] - THETA[perm[k]])
                    for k in range(3)) / 1000.0
            out.append(dict(tipo="3TA", perm=perm, segni=segni, mancante=None,
                            K=K, I2_att=None,
                            compl=_costo_perm(perm) + _costo_segni(segni),
                            corretto=(perm == IDENT and segni == (1, 1, 1))))
    for k in range(3):                       # un elemento che non misura
        K = sum(vf * I[j] for j in range(3) if j != k) / 1000.0
        out.append(dict(tipo="3TA", perm=IDENT, segni=(1, 1, 1), mancante=k,
                        K=complex(K, 0), I2_att=None, compl=1.0, corretto=False))
    for h in out:
        h["testo"] = titolo(h)
    return out


def ipotesi_aron(I, vf):
    """Inserzione Aron (2 TA su L1 e L3, 3 fili).
    Elemento A: tensione V1-V2 con corrente dell'ingresso I1 (TA di L1)
    Elemento B: tensione V3-V2 con corrente dell'ingresso I3 (TA di L3)
    vperm[k] = fase collegata al morsetto voltmetrico V(k+1);
    scambio  = TA L1 e TA L3 scambiati fra gli ingressi I1 e I3;
    segni    = polarità dei TA sugli ingressi I1 e I3.
    I2_att   = modulo della I2 che l'analizzatore calcolerebbe (-(i1+i3))."""
    Iin = (I[0], I[2])
    out = []
    for vperm in itertools.permutations(range(3)):
        uA = vf * (_e(THETA[vperm[0]]) - _e(THETA[vperm[1]]))
        uB = vf * (_e(THETA[vperm[2]]) - _e(THETA[vperm[1]]))
        for scambio in (False, True):
            fasi_ta = (2, 0) if scambio else (0, 2)
            for segni in itertools.product((1, -1), repeat=2):
                iA = segni[0] * Iin[0] * _e(THETA[fasi_ta[0]])
                iB = segni[1] * Iin[1] * _e(THETA[fasi_ta[1]])
                K = (uA * iA.conjugate() + uB * iB.conjugate()) / 1000.0
                out.append(dict(tipo="ARON", vperm=vperm, scambio=scambio, segni=segni,
                                mancante=None, K=K, I2_att=abs(iA + iB),
                                compl=_costo_perm(vperm) + (1 if scambio else 0) + _costo_segni(segni),
                                corretto=(vperm == IDENT and not scambio and segni == (1, 1))))
    uA = vf * (1 - _e(THETA[1]))
    uB = vf * (_e(THETA[2]) - _e(THETA[1]))
    iA = Iin[0] * _e(THETA[0])
    iB = Iin[1] * _e(THETA[2])
    base = dict(tipo="ARON", vperm=IDENT, scambio=False, segni=(1, 1), I2_att=None,
                compl=1.0, corretto=False)
    out.append(dict(base, mancante=0, K=uB * iB.conjugate() / 1000.0))
    out.append(dict(base, mancante=1, K=uA * iA.conjugate() / 1000.0))
    for h in out:
        h["testo"] = titolo(h)
    return out


def ta_invertiti(h):
    """TA con polarità invertita: lista di dict(fase, ingr) riferiti al TA fisico."""
    if h["tipo"] == "3TA":
        return [dict(fase=h["perm"][k], ingr=k) for k in range(3) if h["segni"][k] < 0]
    fasi = (2, 0) if h["scambio"] else (0, 2)
    return [dict(fase=fasi[k], ingr=0 if k == 0 else 2) for k in range(2) if h["segni"][k] < 0]


# --------------------------------------------------------------------------- #
#  Testi: titolo non ambiguo e scheda di dettaglio con le correzioni
# --------------------------------------------------------------------------- #
def titolo(h):
    if h["corretto"]:
        return "COLLEGAMENTO CORRETTO"
    parti = []
    if h["tipo"] == "3TA":
        m = h["mancante"]
        if m is not None:
            return (f"Elemento di misura {NOMI[m]} assente: manca la tensione {NOMI[m]} o la "
                    f"corrente del TA {NOMI[m]} non arriva all'analizzatore")
        P = h["perm"]
        if P in ROTAZIONI:
            parti.append("TA collegati agli ingressi di corrente sbagliati, spostati di una fase (" +
                         ", ".join(f"ingresso I{k + 1} ← TA {NOMI[P[k]]}" for k in range(3)) +
                         ") — oppure voltmetriche ruotate")
        elif P != IDENT:
            a, b = [k for k in range(3) if P[k] != k]
            parti.append(f"TA {NOMI[a]} e TA {NOMI[b]} scambiati di posto (ciascuno è sull'ingresso "
                         f"dell'altro) — oppure voltmetriche {NOMI[a]}/{NOMI[b]} scambiate")
    else:
        m = h["mancante"]
        if m is not None:
            return ("Elemento 1 dell'Aron (V12 · I1) non misura: manca la tensione sul morsetto V1 "
                    "o la corrente del TA L1" if m == 0 else
                    "Elemento 2 dell'Aron (V32 · I3) non misura: manca la tensione sul morsetto V3 "
                    "o la corrente del TA L3")
        if h["vperm"] != IDENT:
            parti.append("Voltmetriche collegate alle fasi sbagliate (" +
                         ", ".join(f"morsetto V{k + 1} ← fase {NOMI[h['vperm'][k]]}" for k in range(3)) + ")")
        if h["scambio"]:
            parti.append("TA L1 e TA L3 scambiati di posto (TA L1 sull'ingresso I3, TA L3 sull'ingresso I1)")
    inv = ta_invertiti(h)
    n_tot = 3 if h["tipo"] == "3TA" else 2
    if inv:
        if len(inv) == n_tot:
            parti.append(f"Polarità invertita di {'tutti e tre i TA' if n_tot == 3 else 'entrambi i TA'} "
                         "(S1↔S2 o TA montati al contrario; le fasi sono giuste, è sbagliato solo il verso)")
        elif len(inv) == 1:
            parti.append(f"Polarità invertita del TA {NOMI[inv[0]['fase']]} (S1↔S2 o TA montato al "
                         "contrario; la fase è giusta, è sbagliato solo il verso)")
        else:
            parti.append(f"Polarità invertita dei TA {elenco(NOMI[x['fase']] for x in inv)} (S1↔S2 o TA "
                         "montati al contrario; le fasi sono giuste, è sbagliato solo il verso)")
    return " + ".join(parti)


def spiega(h, res):
    """Scheda di dettaglio: dict(titolo, cosa, effetto, passi, alternativa, attesi).
    Nei passi, le voci che iniziano con '   • ' sono sotto-passi."""
    cosa, effetto, passi, alternativa = [], [], [], []
    S_calc = res["S_calc"]
    k_rel = abs(h["K"]) / S_calc if S_calc > 0 else 0
    ang = math.degrees(cmath.phase(h["K"])) if abs(h["K"]) > 0 else 0.0

    # --- effetto sulle misure
    if h["corretto"]:
        effetto.append("Con questo collegamento l'analizzatore misura correttamente: √(P²+Q²) coincide con √3·V·I.")
    elif k_rel < 0.05:
        effetto.append("Con questo errore i contributi delle fasi si annullano quasi del tutto: P e Q "
                       "risultano quasi nulle anche con correnti normali.")
    else:
        t = (f"Con questo errore l'analizzatore misura una potenza apparente pari a circa il "
             f"{fx(k_rel * 100, 0)}% di quella reale")
        a = ((ang + 540) % 360) - 180
        if abs(a) < 3:
            t += ", con lo stesso angolo"
        elif abs(abs(a) - 180) < 3:
            t += " ma con P e Q di segno opposto (immissione letta come prelievo e viceversa)"
        else:
            t += f", con il vettore ruotato di {'+' if a > 0 else ''}{fx(a, 0)}° (cosφ e segni di P/Q falsati)"
        effetto.append(t + ".")
    if h["tipo"] == "ARON" and h["I2_att"] is not None and res["i_med"] > 0:
        effetto.append(f"L'I2 calcolata dall'analizzatore in questo caso vale circa "
                       f"{fx(h['I2_att'] / res['i_med'], 2)} × I1 (con collegamento corretto ≈ 1,00).")

    inv = ta_invertiti(h)
    if h["tipo"] == "3TA":
        P = h["perm"]
        m = h["mancante"]
        if m is not None:
            n, k = NOMI[m], m + 1
            cosa.append(f"L'elemento di misura della fase {n} (tensione {n} × corrente I{k}) non contribuisce "
                        "alla potenza: l'analizzatore somma solo le altre due fasi, per questo legge circa 2/3 "
                        "della potenza reale.")
            cosa.append(f"Cause tipiche: tensione {n} assente sul morsetto voltmetrico (fusibile/sezionatore TV "
                        f"aperto, morsetto allentato), oppure corrente del TA {n} che non arriva all'ingresso "
                        f"I{k} (ponticello di cortocircuito della morsettiera di prova rimasto chiuso, filo interrotto).")
            passi.append(f"Misurare con il multimetro la tensione sul morsetto voltmetrico {n} dell'analizzatore "
                         "(verso N o verso le altre fasi) e controllare fusibili e sezionatore delle voltmetriche.")
            passi.append(f"Verificare che sulla morsettiera di prova amperometrica il ponticello di cortocircuito "
                         f"del TA {n} sia APERTO (in servizio) e che i fili S1/S2 siano serrati sull'ingresso I{k}.")
            passi.append(f"Controllare sul display che la corrente I{k} e la tensione {n} siano coerenti con le "
                         "altre due fasi.")
        else:
            if P != IDENT:
                cosa.append("Ogni TA è collegato all'ingresso di corrente di un'altra fase: l'analizzatore "
                            "moltiplica ciascuna tensione per la corrente di una fase diversa, sfasata di 120°. "
                            "Non si tratta di un'inversione di verso, ma di posizione."
                            if P in ROTAZIONI else
                            "Due TA sono collegati ognuno all'ingresso di corrente dell'altro: per quelle due "
                            "fasi l'analizzatore abbina tensione e corrente sbagliate (sfasate di 120°).")
                cosa.append("Situazione attuale ipotizzata: " +
                            ", ".join(f"ingresso I{k + 1} ← TA {NOMI[P[k]]}" for k in range(3)) + ".")
                cosa.append("Dai soli valori di P e Q non si distingue questo caso da quello, del tutto "
                            "equivalente, in cui i TA sono giusti e sono invece le voltmetriche ad essere "
                            "spostate: prima di intervenire verificare quale dei due collegamenti è errato "
                            "(seguire i cavi, usare un sequenziometro o una pinza amperometrica sui singoli "
                            "cavi di fase).")
                passi.append("Se l'errore è sui TA: con i secondari CORTOCIRCUITATI, spostare la coppia di fili "
                             "di ciascun TA (S1 e S2 insieme, mantenendone l'ordine) sul suo ingresso:")
                for k in range(3):
                    if P[k] != k:
                        passi.append(f"   • TA {NOMI[P[k]]}: dall'ingresso I{k + 1} all'ingresso I{P[k] + 1}")
                Q = [0, 0, 0]
                for i, v in enumerate(P):
                    Q[v] = i
                alternativa.append("Se invece i TA sono corretti e l'errore è sulle voltmetriche, la situazione "
                                   "attuale è: " + ", ".join(f"morsetto V{k + 1} ← fase {NOMI[Q[k]]}"
                                                             for k in range(3)) + ".")
                alternativa.append("Correzione: riportare " +
                                   ", ".join(f"il filo del morsetto V{k + 1} sulla fase {NOMI[k]}"
                                             for k in range(3) if Q[k] != k) +
                                   " (togliere tensione o aprire i fusibili delle voltmetriche prima di "
                                   "intervenire). Se anche le polarità risultano invertite, valutarle dopo "
                                   "questa correzione.")
            if inv:
                if len(inv) == 3:
                    sogg = "Tutti e tre i TA sono collegati"
                elif len(inv) == 1:
                    sogg = f"Il TA {NOMI[inv[0]['fase']]} è collegato"
                else:
                    sogg = f"I TA {elenco(NOMI[x['fase']] for x in inv)} sono collegati"
                cosa.append(f"{sogg} alla fase giusta, ma con il VERSO invertito: la corrente entra "
                            "nell'analizzatore al contrario (sfasata di 180°). NON bisogna scambiare una fase "
                            f"con un'altra: bisogna girare il verso {'di quel TA' if len(inv) == 1 else 'di quei TA'}.")
                cosa.append("Cause tipiche: TA montato al contrario sul cavo o sulla barra (lato P1/P2 girato "
                            "rispetto al senso di riferimento) oppure fili del secondario S1 e S2 invertiti sui "
                            "morsetti dell'analizzatore.")
                if len(inv) == 3:
                    cosa.append("Con tutti i TA invertiti il collegamento è coerente ma P e Q hanno segno "
                                "opposto: l'immissione appare come prelievo e viceversa.")
                passi.append("Con i secondari dei TA CORTOCIRCUITATI (ponticelli della morsettiera di prova chiusi):")
                for x in inv:
                    ingr = x["ingr"] + 1 if P == IDENT else x["fase"] + 1
                    passi.append(f"   • TA {NOMI[x['fase']]}: scambiare tra loro i due fili S1 e S2 "
                                 f"sull'ingresso I{ingr} dell'analizzatore")
                passi.append("In alternativa girare fisicamente il TA (scambiare il lato P1/P2) oppure, se "
                             "l'analizzatore lo consente, invertire il segno della corrente di quella fase da menù.")
                if len(inv) == 3:
                    passi.append("Prima di intervenire verificare che il senso di flusso atteso impostato "
                                 "(immissione/prelievo) corrisponda davvero a quello reale in quel momento: con "
                                 "flusso sbagliato questa ipotesi è solo apparente.")
            if P != IDENT and inv:
                passi.append("Ordine consigliato: prima riportare ogni TA sul proprio ingresso, poi correggere "
                             "le polarità, quindi ripetere la verifica.")
    else:
        m = h["mancante"]
        if m is not None:
            e1 = m == 0
            cosa.append("Nell'inserzione Aron la potenza è la somma di due elementi: V12 · I1 e V32 · I3. "
                        f"Qui l'elemento {'1 (V12 · I1)' if e1 else '2 (V32 · I3)'} non contribuisce.")
            cosa.append(f"Cause tipiche: tensione assente sul morsetto {'V1' if e1 else 'V3'} (fusibile/"
                        f"sezionatore TV aperto, morsetto allentato) oppure corrente del TA {'L1' if e1 else 'L3'} "
                        f"che non arriva all'ingresso {'I1' if e1 else 'I3'} (ponticello di cortocircuito chiuso, "
                        "filo interrotto).")
            passi.append(f"Misurare la tensione {'V12' if e1 else 'V32'} direttamente sui morsetti "
                         "dell'analizzatore e controllare fusibili e sezionatore delle voltmetriche.")
            passi.append(f"Verificare che il ponticello di cortocircuito del TA {'L1' if e1 else 'L3'} sulla "
                         f"morsettiera di prova sia aperto e che S1/S2 siano serrati sull'ingresso "
                         f"{'I1' if e1 else 'I3'}.")
        else:
            vp = h["vperm"]
            if vp != IDENT:
                cosa.append("Le voltmetriche non arrivano ai morsetti giusti: in Aron il morsetto V2 è il "
                            "riferimento comune dei due elementi (V12 e V32), quindi qualsiasi scambio falsa "
                            "entrambe le misure.")
                cosa.append("Situazione attuale ipotizzata: " +
                            ", ".join(f"morsetto V{k + 1} ← fase {NOMI[vp[k]]}" for k in range(3)) + ".")
                passi.append("Togliere tensione alle voltmetriche (aprire fusibili/sezionatore TV) e riportarle "
                             "così: V1 → L1, V2 → L2, V3 → L3:")
                for k in range(3):
                    if vp[k] != k:
                        passi.append(f"   • il filo ora sul morsetto V{k + 1} (fase {NOMI[vp[k]]}) va spostato "
                                     f"sul morsetto V{vp[k] + 1}")
            if h["scambio"]:
                cosa.append("Il TA della fase L1 è collegato all'ingresso I3 e quello della fase L3 all'ingresso "
                            "I1: ogni corrente viene abbinata alla tensione sbagliata.")
                passi.append("Con i secondari CORTOCIRCUITATI, scambiare di posto le due coppie di fili: la coppia "
                             "S1/S2 del TA L1 sull'ingresso I1 e quella del TA L3 sull'ingresso I3, mantenendo "
                             "l'ordine S1/S2 di ciascuna.")
            if inv:
                if len(inv) == 2:
                    cosa.append("Entrambi i TA sono collegati alla fase giusta, ma con il VERSO invertito "
                                "(corrente sfasata di 180°). NON va scambiata una fase con l'altra: va girato il "
                                "verso dei due TA.")
                    cosa.append("Con entrambi i TA invertiti P e Q hanno segno opposto: l'immissione appare come "
                                "prelievo e viceversa.")
                else:
                    cosa.append(f"Il TA {NOMI[inv[0]['fase']]} è collegato alla fase giusta, ma con il VERSO "
                                "invertito (corrente sfasata di 180°). NON va scambiata una fase con l'altra: va "
                                "girato il verso di quel TA.")
                    cosa.append("Indizio tipico: l'I2 che l'analizzatore calcola da I1 e I3 risulta circa 1,73 "
                                "volte (√3) le altre correnti invece che uguale.")
                passi.append("Con i secondari dei TA CORTOCIRCUITATI:")
                for x in inv:
                    ingr = (1 if x["fase"] == 0 else 3) if h["scambio"] else x["ingr"] + 1
                    passi.append(f"   • TA {NOMI[x['fase']]}: scambiare tra loro i fili S1 e S2 sull'ingresso I{ingr}")
                passi.append("In alternativa girare fisicamente il TA (lato P1/P2) o invertire il segno della "
                             "corrente da menù, se previsto.")
        if not h["corretto"] and h["mancante"] is None:
            alternativa.append("In inserzione Aron combinazioni diverse di errori possono dare esattamente gli "
                               "stessi valori di P e Q: controllare sempre le altre ipotesi compatibili e "
                               "verificare in campo prima di modificare i collegamenti.")

    attesi = None
    if h.get("phi") is not None and S_calc > 0 and abs(h["K"]) > 0:
        s_reale = S_calc * (res["S_mis"] / abs(h["K"]))
        phi = math.radians(h["phi"])
        attesi = dict(P=-s_reale * math.cos(phi), Q=-s_reale * math.sin(phi), cos=abs(math.cos(phi)))
    return dict(titolo=h["testo"], cosa=cosa, effetto=effetto, passi=passi,
                alternativa=alternativa, attesi=attesi)


# --------------------------------------------------------------------------- #
#  Analisi
# --------------------------------------------------------------------------- #
def analizza(P, Q, V, I, cosphi_min=0.70, tolleranza=0.10, flusso="immissione",
             inserzione="3TA"):
    """Restituisce un dizionario con risultati e diagnosi.

    P, Q in convenzione CCI/generatore (P > 0 immissione, P < 0 prelievo).
    flusso atteso al momento della misura: "immissione", "prelievo" o "entrambi".
    inserzione: "3TA" (3 elementi) oppure "ARON" (2 TA su L1 e L3); in Aron I[1]
    è la I2 calcolata dall'analizzatore (può essere None se non disponibile).
    Internamente si lavora in convenzione utilizzatore (P_u = -P, Q_u = -Q).
    """
    aron = inserzione.upper() == "ARON"
    P_cci, Q_cci = P, Q
    P, Q = -P, -Q
    v_med = sum(V) / 3.0
    I_ta = [I[0], I[2]] if aron else list(I)          # correnti realmente misurate dai TA
    i_med = sum(I_ta) / len(I_ta)
    vf = v_med / SQRT3

    # Potenza "ideale" a cosφ = 1  (tensioni concatenate × correnti)
    S_calc = SQRT3 * v_med * i_med / 1000.0           # kVA  (= √3·Vmed·Imed)
    S_mis = math.hypot(P, Q)
    pf_mis = abs(P) / S_mis if S_mis > 0 else float("nan")
    phi_mis = math.degrees(math.atan2(Q, P)) if S_mis > 0 else float("nan")
    rapporto = S_mis / S_calc if S_calc > 0 else float("nan")

    controlli = []      # (livello, testo)  livello: OK / ATT / ERR

    sbil_v = max(abs(v - v_med) for v in V) / v_med * 100 if v_med > 0 else 0
    for k, v in enumerate(V):
        if v_med > 0 and v < 0.5 * v_med:
            nome = ["V12", "V23", "V31"][k]
            controlli.append(("ERR", f"{nome} molto bassa ({v:.0f} V): manca una fase "
                                     "di tensione (fusibile TV/voltmetrico, morsetto)."))
    if sbil_v > 5:
        controlli.append(("ATT", f"Squilibrio tensioni {sbil_v:.1f}% (>5%): verificare "
                                 "voltmetriche e fusibili TV."))
    else:
        controlli.append(("OK", f"Tensioni concatenate equilibrate (squilibrio {sbil_v:.1f}%)."))

    nomi_ta = ["I1", "I3"] if aron else ["I1", "I2", "I3"]
    sbil_i = max(abs(i - i_med) for i in I_ta) / i_med * 100 if i_med > 0 else 0
    for nome, i in zip(nomi_ta, I_ta):
        if i_med > 0 and i < 0.1 * max(I_ta):
            controlli.append(("ERR", f"{nome} quasi nulla ({i:.1f} A) con le altre "
                                     "presenti: TA aperto, cortocircuitato (ponticello "
                                     "di cortocircuito chiuso) o non collegato."))
    if sbil_i > 30:
        controlli.append(("ATT", f"Squilibrio correnti {sbil_i:.0f}%: possibile carico "
                                 "squilibrato o TA con rapporto diverso."))
    else:
        controlli.append(("OK", f"Correnti ragionevolmente equilibrate (squilibrio {sbil_i:.0f}%)."))

    I2_calc = I[1] if aron else None
    if aron and I2_calc is not None and i_med > 0:
        r2 = I2_calc / i_med
        if abs(r2 - SQRT3) < 0.15 * SQRT3:
            controlli.append(("ERR", f"I2 calcolata = {r2:.2f} × media(I1,I3) ≈ √3: "
                                     "tipico di UN solo TA con polarità invertita (I1 o I3)."))
        elif abs(r2 - 1) <= 0.15:
            controlli.append(("OK", "I2 calcolata coerente con I1 e I3 (polarità relativa "
                                    "dei due TA corretta)."))
        else:
            controlli.append(("ATT", f"I2 calcolata = {r2:.2f} × media(I1,I3): atteso ≈ 1 "
                                     "(oppure √3 con un TA invertito); carico squilibrato "
                                     "o TA con rapporti diversi."))

    risultati = []
    if S_calc > 0:
        S_m = complex(P, Q)
        ipotesi = ipotesi_aron(I, vf) if aron else ipotesi_3_elementi(I, vf)
        for h in ipotesi:
            K = h["K"]
            err_mod = abs(S_mis - abs(K)) / S_calc
            err = err_mod
            if aron and I2_calc is not None and h["I2_att"] is not None and i_med > 0:
                err = max(err_mod, abs(I2_calc - h["I2_att"]) / i_med)
            if abs(K) < 0.05 * S_calc or S_mis < 0.05 * S_calc:
                phi_vero = None
                plaus = abs(K) < 0.05 * S_calc and S_mis < 0.05 * S_calc
            else:
                phi_vero = math.degrees(cmath.phase(S_m / K))
                cp = math.cos(math.radians(phi_vero))
                ok_prel = cp >= cosphi_min           # convenzione utilizzatore
                ok_imm = -cp >= cosphi_min
                plaus = {"immissione": ok_imm, "prelievo": ok_prel}.get(flusso, ok_imm or ok_prel)
            # leggera preferenza per carichi induttivi (caso tipico al punto di consegna)
            capac = (flusso == "prelievo" and phi_vero is not None
                     and math.sin(math.radians(phi_vero)) < 0)
            punteggio = err + (0 if plaus else 1.0) + h["compl"] * 0.01 + (0.03 if capac else 0)
            risultati.append(dict(h, err=err, phi=phi_vero, plaus=plaus, score=punteggio))
        risultati.sort(key=lambda r: r["score"])

    compatibili = [r for r in risultati if r["plaus"] and r["err"] <= tolleranza]
    corretto = next((r for r in compatibili if r["corretto"]), None)

    return dict(v_med=v_med, i_med=i_med, S_calc=S_calc, S_mis=S_mis,
                P_cci=P_cci, Q_cci=Q_cci, flusso=flusso, inserzione=inserzione,
                tolleranza=tolleranza, pf_mis=pf_mis, phi_mis=phi_mis, rapporto=rapporto,
                controlli=controlli, ipotesi=risultati,
                compatibili=compatibili, corretto=corretto)


def tipo_cos(phi):
    if phi is None or phi != phi:
        return "n.d."
    cp = math.cos(math.radians(phi))
    # phi in convenzione utilizzatore
    natura = ("reattiva assorbita/induttivo" if math.sin(math.radians(phi)) > 0
              else "reattiva erogata/capacitivo")
    flusso = "PRELIEVO (acquisto)" if cp >= 0 else "IMMISSIONE"
    return f"cosφ {abs(cp):.3f} {natura}, {flusso}"


# --------------------------------------------------------------------------- #
#  Preparazione dei risultati per l'interfaccia (JSON)
# --------------------------------------------------------------------------- #
def _num(x):
    return None if x is None or x != x else x


def _causa_json(h, res):
    d = spiega(h, res)
    return dict(testo=h["testo"], funz=tipo_cos(h["phi"]), err=h["err"], dettaglio=d)


def risultato_json(res):
    comp = res["compatibili"]
    out = dict(
        S_calc=res["S_calc"], S_mis=res["S_mis"], v_med=res["v_med"], i_med=res["i_med"],
        pf_mis=_num(res["pf_mis"]), rapporto=_num(res["rapporto"]),
        P_cci=res["P_cci"], Q_cci=res["Q_cci"], tolleranza=res["tolleranza"],
        inserzione=res["inserzione"].upper(), flusso=res["flusso"],
        funz_mis=tipo_cos(_num(res["phi_mis"])), controlli=res["controlli"],
        corretto=None, cause=[], vicine=[])
    if res["corretto"] is not None:
        out["corretto"] = dict(funz=tipo_cos(res["corretto"]["phi"]))
        out["cause"] = [_causa_json(h, res) for h in comp if h is not res["corretto"]][:4]
    elif comp:
        out["cause"] = [_causa_json(h, res) for h in comp[:6]]
    else:
        out["vicine"] = [_causa_json(h, res) for h in res["ipotesi"][:3]]
    return out


# --------------------------------------------------------------------------- #
#  Interfaccia (pagina servita in locale)
# --------------------------------------------------------------------------- #
PAGINA = r"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Verifica TA · CCI</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cdefs%3E%3ClinearGradient id='g' x1='0' y1='0' x2='1' y2='1'%3E%3Cstop offset='0' stop-color='%2322d3ee'/%3E%3Cstop offset='1' stop-color='%238b5cf6'/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='24' height='24' rx='6' fill='%230a0e16'/%3E%3Cpath d='M13 2 4 14h7l-1 8 9-12h-7l1-8z' fill='url(%23g)'/%3E%3C/svg%3E">
<style>
  :root{
    --bg:#0a0e16; --bg2:#0f1520; --card:rgba(22,30,44,.72); --line:rgba(148,163,184,.14);
    --txt:#e6edf7; --mut:#8b98ad; --acc1:#22d3ee; --acc2:#8b5cf6;
    --ok:#22c55e; --att:#f59e0b; --err:#f43f5e; --r:18px;
  }
  *{box-sizing:border-box}
  html,body{margin:0;background:var(--bg);color:var(--txt);
    font-family:"Segoe UI Variable","Segoe UI",system-ui,-apple-system,Roboto,Ubuntu,Cantarell,sans-serif;font-size:14.5px}
  body{min-height:100vh;
    background:radial-gradient(1100px 600px at 105% -10%, rgba(139,92,246,.20), transparent 60%),
               radial-gradient(900px 520px at -15% 0%, rgba(34,211,238,.14), transparent 60%), var(--bg);
    background-attachment:fixed}
  ::-webkit-scrollbar{width:10px;height:10px}
  ::-webkit-scrollbar-thumb{background:rgba(148,163,184,.22);border-radius:10px;border:2px solid transparent;background-clip:padding-box}
  ::-webkit-scrollbar-track{background:transparent}
  .topbar{display:flex;align-items:center;gap:14px;padding:18px 28px 6px}
  .logo{width:46px;height:46px;border-radius:14px;display:grid;place-items:center;flex:none;
    background:linear-gradient(135deg,var(--acc1),var(--acc2));box-shadow:0 8px 30px rgba(139,92,246,.45)}
  .logo svg{width:26px;height:26px}
  h1{font-size:21px;margin:0;letter-spacing:.2px}
  .sub{color:var(--mut);font-size:12.5px;margin-top:2px}
  .badge{margin-left:auto;font-size:12px;color:var(--mut);border:1px solid var(--line);padding:6px 12px;border-radius:20px;background:var(--card)}
  .badge b{color:var(--acc1);font-weight:600}
  .app{display:grid;grid-template-columns:420px minmax(0,1fr);gap:22px;padding:16px 28px 28px;max-width:1500px;margin:0 auto}
  @media (max-width:980px){.app{grid-template-columns:minmax(0,1fr)}}
  .card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:16px;margin-bottom:14px;
    backdrop-filter:blur(14px);box-shadow:0 10px 30px rgba(0,0,0,.35)}
  .card h2{font-size:11.5px;text-transform:uppercase;letter-spacing:1.4px;color:var(--mut);margin:0 0 12px;font-weight:600;
    display:flex;align-items:center;gap:8px}
  .card h2::before{content:"";width:6px;height:6px;border-radius:50%;background:linear-gradient(135deg,var(--acc1),var(--acc2))}
  .grid2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px}
  .grid3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;align-items:end}
  .fld label{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .fld label{display:block;font-size:12px;color:var(--mut);margin:0 0 5px 2px}
  .inp{display:flex;align-items:center;background:var(--bg2);border:1px solid var(--line);border-radius:12px;overflow:hidden;
    transition:border-color .2s, box-shadow .2s}
  .inp:hover{border-color:rgba(148,163,184,.3)}
  .inp:focus-within{border-color:rgba(34,211,238,.6);box-shadow:0 0 0 3px rgba(34,211,238,.15)}
  .inp input{flex:1;min-width:0;width:100%;background:transparent;border:0;outline:0;color:var(--txt);
    font:600 15px "Cascadia Mono",Consolas,"DejaVu Sans Mono",ui-monospace,monospace;padding:11px 4px 11px 12px;text-align:right}
  .inp input::placeholder{color:#4b5568}
  .inp .um{color:var(--mut);font-size:12px;padding:0 10px 0 4px}
  .inp .pm{border:0;background:rgba(148,163,184,.1);color:var(--acc1);font:700 15px system-ui;width:36px;align-self:stretch;cursor:pointer}
  .inp .pm:hover{background:rgba(34,211,238,.16)}
  .hint{font-size:11.5px;color:var(--mut);margin:10px 2px 0;line-height:1.45}
  .seg{display:flex;background:var(--bg2);border:1px solid var(--line);border-radius:12px;padding:4px;gap:4px}
  .seg button{flex:1;border:0;background:transparent;color:var(--mut);font-family:inherit;font-weight:600;font-size:13px;padding:9px 6px;border-radius:9px;cursor:pointer;transition:all .2s}
  .seg button:hover{color:var(--txt)}
  .seg button.on{color:#0a0e16;background:linear-gradient(135deg,var(--acc1),var(--acc2));box-shadow:0 4px 16px rgba(34,211,238,.25)}
  .lab{font-size:12px;color:var(--mut);margin:14px 2px 6px}
  .lab.first{margin-top:0}
  .go{width:100%;border:0;border-radius:16px;padding:16px;font-family:inherit;font-weight:800;font-size:15px;letter-spacing:1.6px;color:#0a0e16;cursor:pointer;
    background:linear-gradient(135deg,var(--acc1),var(--acc2));box-shadow:0 10px 34px rgba(139,92,246,.45);transition:transform .1s, filter .2s}
  .go:hover{filter:brightness(1.08)} .go:active{transform:scale(.985)}
  .go small{display:block;font-size:10.5px;letter-spacing:.5px;font-weight:600;opacity:.65;margin-top:2px}
  .row{display:flex;gap:10px;margin-top:10px}
  .ghost{flex:1;border:1px solid var(--line);background:var(--card);color:var(--txt);border-radius:14px;padding:11px;font-family:inherit;font-weight:600;font-size:13px;cursor:pointer}
  .ghost:hover{border-color:rgba(148,163,184,.35)}
  .err-msg{color:var(--err);font-size:13px;margin:0 4px 10px}
  /* risultati */
  .empty{height:100%;min-height:420px;display:grid;place-items:center;text-align:center;color:var(--mut);border:1px dashed var(--line);border-radius:var(--r)}
  .empty .big{font-size:44px;margin-bottom:8px;opacity:.6}
  .verdict{border-radius:var(--r);padding:18px 20px;margin-bottom:14px;display:flex;gap:16px;align-items:center;border:1px solid}
  .verdict.ok{background:linear-gradient(135deg,rgba(34,197,94,.18),rgba(34,197,94,.05));border-color:rgba(34,197,94,.45);box-shadow:0 0 40px rgba(34,197,94,.15)}
  .verdict.ko{background:linear-gradient(135deg,rgba(244,63,94,.2),rgba(244,63,94,.05));border-color:rgba(244,63,94,.45);box-shadow:0 0 40px rgba(244,63,94,.15)}
  .verdict .ic{width:52px;height:52px;border-radius:50%;flex:none;display:grid;place-items:center;font-size:26px;font-weight:900}
  .verdict.ok .ic{background:var(--ok);color:#052e12} .verdict.ko .ic{background:var(--err);color:#3b0710}
  .verdict b{font-size:18px;display:block;margin-bottom:3px} .verdict span{color:#b8c3d4;font-size:13.5px;line-height:1.45}
  .kpis{display:grid;grid-template-columns:1.4fr 1fr 1fr 1fr;gap:12px}
  @media (max-width:1250px){.kpis{grid-template-columns:1fr 1fr}}
  .kpi{background:var(--bg2);border:1px solid var(--line);border-radius:14px;padding:14px}
  .kpi.big{background:linear-gradient(135deg,rgba(34,211,238,.12),rgba(139,92,246,.12));border-color:rgba(139,92,246,.35)}
  .kpi .k{font-size:11.5px;color:var(--mut)}
  .kpi .v{font:700 21px "Cascadia Mono",Consolas,"DejaVu Sans Mono",ui-monospace,monospace;margin-top:6px;white-space:nowrap}
  .kpi.big .v{font-size:30px;background:linear-gradient(135deg,var(--acc1),#c4b5fd);-webkit-background-clip:text;background-clip:text;color:transparent}
  .kpi .v small{font-size:13px;-webkit-text-fill-color:var(--mut);color:var(--mut)}
  .kpi .d{font-size:11.5px;color:var(--mut);margin-top:4px}
  .bar{height:8px;border-radius:6px;background:rgba(148,163,184,.12);margin-top:10px;position:relative;overflow:hidden}
  .bar i{position:absolute;left:0;top:0;bottom:0;border-radius:6px;background:linear-gradient(90deg,var(--acc1),var(--acc2));transition:width .6s ease}
  .bar::after{content:"";position:absolute;left:83.33%;top:-2px;bottom:-2px;width:2px;background:#fff;opacity:.6}
  .cols{display:grid;grid-template-columns:minmax(0,.8fr) minmax(0,1.2fr);gap:14px}
  @media (max-width:1250px){.cols{grid-template-columns:minmax(0,1fr)}}
  .chk{display:flex;gap:10px;align-items:flex-start;padding:9px 0;border-top:1px solid var(--line);font-size:13.5px;line-height:1.45}
  .chk:first-child{border-top:0;padding-top:0}
  .dot{width:9px;height:9px;border-radius:50%;margin-top:5px;flex:none}
  .dot.OK{background:var(--ok);box-shadow:0 0 10px var(--ok)} .dot.ATT{background:var(--att);box-shadow:0 0 10px var(--att)}
  .dot.ERR{background:var(--err);box-shadow:0 0 10px var(--err)}
  .cause{background:var(--bg2);border:1px solid var(--line);border-radius:14px;padding:12px 14px 12px 50px;position:relative;margin-top:10px;
    cursor:pointer;transition:border-color .2s, background .2s, transform .1s}
  .cause:first-child{margin-top:0}
  .cause:hover{border-color:rgba(34,211,238,.5);background:#121a27}
  .cause:active{transform:scale(.995)}
  .cause .n{position:absolute;left:13px;top:12px;width:26px;height:26px;border-radius:8px;display:grid;place-items:center;
    font:800 13px system-ui;background:rgba(139,92,246,.2);color:#c4b5fd}
  .cause.top{border-color:rgba(244,63,94,.45)} .cause.top .n{background:var(--err);color:#fff}
  .cause .t{font-weight:600;font-size:14px;line-height:1.4}
  .cause .m{color:var(--mut);font-size:12px;margin-top:5px}
  .cause .more{margin-top:7px;font-size:12px;font-weight:600;color:var(--acc1)}
  .note{color:var(--mut);font-size:12px;line-height:1.55;margin:4px 4px 0}
  .tag{display:inline-block;font-size:11px;padding:2px 8px;border-radius:20px;background:rgba(148,163,184,.12);color:var(--mut);margin-left:6px}
  /* finestra dettagli */
  .ov{position:fixed;inset:0;background:rgba(3,6,12,.72);backdrop-filter:blur(5px);z-index:50;opacity:0;pointer-events:none;transition:opacity .22s}
  .ov.on{opacity:1;pointer-events:auto}
  .dlg{position:fixed;left:50%;top:50%;z-index:51;width:min(820px,calc(100vw - 40px));max-height:calc(100vh - 60px);display:flex;flex-direction:column;
    background:linear-gradient(180deg,#141c2b,#0d131e);border:1px solid rgba(139,92,246,.4);border-radius:22px;
    box-shadow:0 30px 90px rgba(0,0,0,.7);transform:translate(-50%,-46%) scale(.97);opacity:0;pointer-events:none;
    transition:transform .25s cubic-bezier(.2,.8,.2,1), opacity .2s}
  .dlg.on{transform:translate(-50%,-50%) scale(1);opacity:1;pointer-events:auto}
  .dlg .hd{display:flex;gap:14px;align-items:flex-start;padding:18px 20px 14px;border-bottom:1px solid var(--line)}
  .dlg .hd .n{width:34px;height:34px;border-radius:10px;flex:none;display:grid;place-items:center;font:800 15px system-ui;
    background:linear-gradient(135deg,var(--acc1),var(--acc2));color:#0a0e16}
  .dlg .hd h3{margin:0;font-size:16px;line-height:1.4;flex:1}
  .dlg .x{border:0;background:rgba(148,163,184,.12);color:var(--txt);width:36px;height:36px;border-radius:10px;font-size:17px;flex:none;cursor:pointer}
  .dlg .x:hover{background:rgba(244,63,94,.25)}
  .dlg .bd{overflow-y:auto;padding:4px 22px 24px}
  .sec{margin-top:18px}
  .sec h4{margin:0 0 9px;font-size:11.5px;letter-spacing:1.3px;text-transform:uppercase;color:var(--acc1)}
  .sec p{margin:0 0 8px;font-size:14px;line-height:1.6;color:#cfd8e6}
  .steps{counter-reset:st;margin:10px 0 0;padding:0;list-style:none}
  .steps li{position:relative;padding:10px 14px 10px 46px;margin-bottom:8px;background:var(--bg2);border:1px solid var(--line);border-radius:12px;font-size:14px;line-height:1.5}
  .steps li::before{counter-increment:st;content:counter(st);position:absolute;left:13px;top:10px;width:22px;height:22px;border-radius:7px;
    display:grid;place-items:center;font:800 12px system-ui;background:rgba(34,211,238,.18);color:var(--acc1)}
  .steps li.sub{margin:-4px 0 8px 24px;padding:8px 14px 8px 32px;background:rgba(34,211,238,.06);border-color:rgba(34,211,238,.22)}
  .steps li.sub::before{content:"→";counter-increment:none;background:none;width:auto;left:12px;top:8px}
  .warn{display:flex;gap:10px;background:rgba(245,158,11,.1);border:1px solid rgba(245,158,11,.4);border-radius:12px;padding:11px 13px;font-size:13px;line-height:1.5;color:#fde68a}
  .alt{background:rgba(139,92,246,.1);border:1px solid rgba(139,92,246,.35);border-radius:12px;padding:12px 14px}
  .alt p{font-size:13.5px} .alt p:last-child{margin:0}
  .att{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
  .att > div{background:var(--bg2);border:1px solid var(--line);border-radius:12px;padding:11px 13px}
  .att .k{font-size:11px;color:var(--mut)} .att .v{font:700 18px "Cascadia Mono",Consolas,"DejaVu Sans Mono",monospace;margin-top:3px}
  .off{position:fixed;inset:0;z-index:90;display:none;place-items:center;background:rgba(3,6,12,.85);text-align:center;font-size:15px;color:var(--mut)}
  .off b{display:block;color:var(--txt);font-size:18px;margin-bottom:6px}
</style>
</head>
<body>
  <div class="topbar">
    <div class="logo"><svg viewBox="0 0 24 24"><path d="M13 2 4 14h7l-1 8 9-12h-7l1-8z" fill="#0a0e16"/></svg></div>
    <div><h1>Verifica TA · CCI</h1><div class="sub">Verifica del collegamento dell'analizzatore al punto di consegna</div></div>
    <div class="badge">Convenzione CCI: <b>P &gt; 0 immissione</b> · P &lt; 0 prelievo</div>
  </div>

  <div class="app">
    <div>
      <section class="card">
        <h2>Potenze misurate</h2>
        <div class="grid2">
          <div class="fld"><label for="P">Potenza attiva P</label>
            <div class="inp"><button class="pm" data-for="P" title="Cambia segno">±</button><input id="P" placeholder="0"><span class="um">kW</span></div></div>
          <div class="fld"><label for="Q">Potenza reattiva Q</label>
            <div class="inp"><button class="pm" data-for="Q" title="Cambia segno">±</button><input id="Q" placeholder="0"><span class="um">kvar</span></div></div>
        </div>
      </section>
      <section class="card">
        <h2>Tensioni concatenate</h2>
        <div class="grid3">
          <div class="fld"><label for="V12">V12</label><div class="inp"><input id="V12" placeholder="0"><span class="um">V</span></div></div>
          <div class="fld"><label for="V23">V23</label><div class="inp"><input id="V23" placeholder="0"><span class="um">V</span></div></div>
          <div class="fld"><label for="V31">V31</label><div class="inp"><input id="V31" placeholder="0"><span class="um">V</span></div></div>
        </div>
      </section>
      <section class="card">
        <h2>Correnti di fase</h2>
        <div class="grid3">
          <div class="fld"><label for="I1">I1</label><div class="inp"><input id="I1" placeholder="0"><span class="um">A</span></div></div>
          <div class="fld"><label for="I2" id="lblI2">I2</label><div class="inp"><input id="I2" placeholder="0"><span class="um">A</span></div></div>
          <div class="fld"><label for="I3">I3</label><div class="inp"><input id="I3" placeholder="0"><span class="um">A</span></div></div>
        </div>
        <div class="hint" id="hintAron" style="display:none">Aron: I2 è quella calcolata dall'analizzatore, facoltativa (lascia vuoto se non disponibile). Con un TA a polarità invertita vale ≈ 1,73 × I1.</div>
      </section>
      <section class="card">
        <h2>Configurazione</h2>
        <div class="lab first">Inserzione</div>
        <div class="seg" id="segIns"><button data-v="3TA" class="on">3 TA</button><button data-v="ARON">Aron · 2 TA (L1, L3)</button></div>
        <div class="lab">Flusso atteso durante la misura</div>
        <div class="seg" id="segFlusso"><button data-v="immissione" class="on">Immissione</button><button data-v="prelievo">Prelievo</button><button data-v="entrambi">Non noto</button></div>
        <div class="grid2" style="margin-top:14px">
          <div class="fld"><label for="cosmin">cosφ minimo plausibile</label><div class="inp"><input id="cosmin" value="0,70"></div></div>
          <div class="fld"><label for="tol">Tolleranza</label><div class="inp"><input id="tol" value="10"><span class="um">%</span></div></div>
        </div>
      </section>
      <div class="err-msg" id="errMsg"></div>
      <button class="go" id="btnCalc">CALCOLA<small>oppure premi Invio</small></button>
      <div class="row"><button class="ghost" id="btnEx">Esempio</button><button class="ghost" id="btnClr">Pulisci</button></div>
    </div>

    <div id="colRes">
      <div class="empty" id="empty"><div><div class="big">⚡</div>Inserisci i valori letti sull'analizzatore<br>e premi <b style="color:var(--acc1)">CALCOLA</b></div></div>
      <div id="res" style="display:none">
        <div class="verdict" id="verdict"><div class="ic" id="vIc"></div><div><b id="vTit"></b><span id="vSub"></span></div></div>
        <section class="card">
          <h2>Grandezze</h2>
          <div class="kpis">
            <div class="kpi big"><div class="k">Potenza ideale a cosφ = 1 &nbsp;(√3 · V · I)</div><div class="v" id="kIdeal"></div><div class="d" id="kIdealD"></div></div>
            <div class="kpi"><div class="k">S misurata √(P²+Q²)</div><div class="v" id="kS"></div><div class="d" id="kSD"></div></div>
            <div class="kpi"><div class="k">cosφ misurato</div><div class="v" id="kPf"></div><div class="d" id="kPfD"></div></div>
            <div class="kpi"><div class="k">S mis. / S calc. <span class="tag">atteso ≈ 1</span></div><div class="v" id="kR"></div><div class="bar"><i id="kRbar"></i></div></div>
          </div>
        </section>
        <div class="cols">
          <section class="card"><h2>Controlli preliminari</h2><div id="ctrl"></div></section>
          <section class="card"><h2 id="causeTit">Possibili cause</h2><div id="cause"></div></section>
        </div>
        <p class="note">Diagnosi basata sui totali di P e Q con carico circa equilibrato: con carichi molto squilibrati o distorti il risultato è indicativo. Per conferma usare P/Q per fase e il diagramma vettoriale dell'analizzatore.</p>
      </div>
    </div>
  </div>

  <div class="ov" id="ov"></div>
  <div class="dlg" id="dlg" role="dialog" aria-modal="true">
    <div class="hd"><div class="n" id="mN">1</div><h3 id="mTit"></h3><button class="x" id="mX" title="Chiudi (Esc)">✕</button></div>
    <div class="bd" id="mBd"></div>
  </div>
  <div class="off" id="off"><div><b>Il programma è stato chiuso</b>Riavvialo per continuare.</div></div>

<script>
(function(){
  const TOKEN = "%%TOKEN%%";
  const $ = (id) => document.getElementById(id);
  const campi = ["P","Q","V12","V23","V31","I1","I2","I3","cosmin","tol"];
  const st = { ins:"3TA", flusso:"immissione" };
  const fmt = (x, d=2) => Number(x).toLocaleString("it-IT",{minimumFractionDigits:d,maximumFractionDigits:d});
  const esc = (t) => String(t).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

  async function api(path, body){
    const r = await fetch(path + "?t=" + TOKEN, {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify(body||{})});
    if(!r.ok) throw new Error((await r.text()) || ("HTTP " + r.status));
    return r.json();
  }

  function seg(id, key){
    $(id).querySelectorAll("button").forEach(b => b.addEventListener("click", () => {
      setSeg(id, b.dataset.v); st[key] = b.dataset.v; aggIns(); salva();
    }));
  }
  function setSeg(id, v){ $(id).querySelectorAll("button").forEach(x => x.classList.toggle("on", x.dataset.v === v)); }
  function aggIns(){
    const a = st.ins === "ARON";
    $("lblI2").textContent = a ? "I2 calcolata" : "I2";
    $("I2").placeholder = a ? "facolt." : "0";
    $("hintAron").style.display = a ? "block" : "none";
  }
  seg("segIns","ins"); seg("segFlusso","flusso");

  document.querySelectorAll(".pm").forEach(b => b.addEventListener("click", () => {
    const e = $(b.dataset.for); const v = e.value.trim();
    e.value = v.startsWith("-") ? v.slice(1) : (v ? "-" + v : "-"); e.focus(); salva();
  }));

  function salva(){ try{ const o = {st}; campi.forEach(k => o[k] = $(k).value); localStorage.setItem("verificaTA", JSON.stringify(o)); }catch(e){} }
  function carica(){
    try{
      const o = JSON.parse(localStorage.getItem("verificaTA") || "null"); if(!o) return;
      campi.forEach(k => { if(o[k] != null) $(k).value = o[k]; });
      if(o.st){ Object.assign(st, o.st); setSeg("segIns", st.ins); setSeg("segFlusso", st.flusso); }
    }catch(e){}
  }
  campi.forEach(k => $(k).addEventListener("input", salva));

  function num(k, nome, facolt){
    const s = $(k).value.trim().replace(/\s/g,"").replace(",",".");
    if(facolt && s === "") return null;
    const v = Number(s);
    if(s === "" || s === "-" || !isFinite(v)) { $(k).focus(); throw new Error("Valore non valido per " + nome); }
    return v;
  }

  async function calcola(){
    $("errMsg").textContent = "";
    let dati;
    try{
      dati = { P:num("P","P"), Q:num("Q","Q"),
        V:[num("V12","V12"), num("V23","V23"), num("V31","V31")],
        I:[num("I1","I1"), num("I2","I2", st.ins === "ARON"), num("I3","I3")],
        cosmin:num("cosmin","cosφ minimo"), tol:num("tol","tolleranza")/100, flusso:st.flusso, inserzione:st.ins };
      if([...dati.V,...dati.I].some(x => x != null && x < 0)) throw new Error("Tensioni e correnti devono essere positive (moduli).");
      if(dati.V.reduce((a,b)=>a+b,0) <= 0 || dati.I.reduce((a,b)=>a+(b||0),0) <= 0) throw new Error("Inserire tensioni e correnti diverse da zero.");
    }catch(e){ $("errMsg").textContent = "⚠ " + e.message; return; }
    try{ mostra(await api("/api/analizza", dati)); }
    catch(e){ $("errMsg").textContent = "⚠ Errore di calcolo: " + e.message; }
  }

  let elenco = [];
  function mostra(r){
    elenco = [];
    $("empty").style.display = "none"; $("res").style.display = "block";
    const ok = !!r.corretto;
    $("verdict").className = "verdict " + (ok ? "ok" : "ko");
    $("vIc").textContent = ok ? "✓" : "!";
    $("vTit").textContent = ok ? "Collegamento corretto" : "Collegamento non congruente";
    $("vSub").textContent = ok ? "Funzionamento: " + r.corretto.funz
      : r.cause.length ? "Causa più probabile: " + r.cause[0].testo + " — clicca sulla causa per i dettagli."
      : "Nessuna ipotesi di cablaggio standard spiega i valori.";

    $("kIdeal").innerHTML = fmt(r.S_calc) + " <small>kW</small>";
    $("kIdealD").textContent = `Vmed ${fmt(r.v_med,1)} V · Imed ${fmt(r.i_med,2)} A · ${r.inserzione === "ARON" ? "Aron (I1, I3)" : "3 TA"}`;
    $("kS").innerHTML = fmt(r.S_mis) + " <small>kVA</small>";
    $("kSD").textContent = `P ${r.P_cci >= 0 ? "+" : ""}${fmt(r.P_cci,1)} kW · Q ${r.Q_cci >= 0 ? "+" : ""}${fmt(r.Q_cci,1)} kvar`;
    $("kPf").textContent = r.pf_mis == null ? "—" : fmt(r.pf_mis,3);
    $("kPfD").textContent = r.pf_mis == null ? "" : (r.P_cci >= 0 ? "immissione" : "prelievo") + " · " + (r.funz_mis.includes("induttivo") ? "induttivo" : "capacitivo");
    $("kR").textContent = r.rapporto == null ? "—" : fmt(r.rapporto,3);
    $("kRbar").style.width = (r.rapporto == null ? 0 : Math.max(0, Math.min(100, r.rapporto / 1.2 * 100))) + "%";

    $("ctrl").innerHTML = r.controlli.map(([l,t]) => `<div class="chk"><span class="dot ${l}"></span><span>${esc(t)}</span></div>`).join("");

    let h = "";
    if(ok){
      $("causeTit").textContent = r.cause.length ? "Ipotesi alternative compatibili" : "Ipotesi alternative";
      h = r.cause.length
        ? `<div class="note" style="margin:0 0 10px">I valori sono compatibili anche con queste ipotesi: escluderle in campo (sequenza fasi, senso del flusso noto).</div>` + r.cause.map((x,i) => causa(x,i,false)).join("")
        : `<div class="note" style="margin:0">Nessuna ipotesi alternativa compatibile: diagnosi univoca.</div>`;
    } else if(r.cause.length){
      $("causeTit").textContent = "Possibili cause (dalla più probabile)";
      h = r.cause.map((x,i) => causa(x,i,i===0)).join("");
    } else {
      $("causeTit").textContent = "Analisi";
      if(r.rapporto != null && Math.abs(r.rapporto - 1) > r.tolleranza)
        h += `<div class="note" style="margin:0 0 10px">√(P²+Q²) vale ${fmt(r.rapporto,2)} volte √3·V·I: verificare rapporti TA/TV impostati, unità di misura (W/kW), letture non contemporanee o carico molto squilibrato/distorto.</div>`;
      h += `<div class="note" style="margin:0 0 8px">Ipotesi più vicine:</div>` + r.vicine.map((x,i) => causa(x,i,false)).join("");
    }
    $("cause").innerHTML = h;
  }

  function causa(x, i, top){
    elenco.push(x);
    return `<div class="cause ${top ? "top" : ""}" data-i="${elenco.length-1}" data-n="${i+1}" tabindex="0"><div class="n">${i+1}</div>
      <div class="t">${esc(x.testo)}</div>
      <div class="m">Funzionamento reale: ${esc(x.funz)} · scarto ${fmt(x.err*100,1)}%</div>
      <div class="more">Dettagli e come correggere ›</div></div>`;
  }

  function apri(x, n){
    const d = x.dettaglio;
    $("mN").textContent = n; $("mTit").textContent = d.titolo;
    let b = "";
    if(d.cosa.length) b += `<div class="sec"><h4>Cosa significa</h4>${d.cosa.map(t=>`<p>${esc(t)}</p>`).join("")}</div>`;
    if(d.effetto.length) b += `<div class="sec"><h4>Effetto sulle misure</h4>${d.effetto.map(t=>`<p>${esc(t)}</p>`).join("")}</div>`;
    if(d.passi.length){
      b += `<div class="sec"><h4>Come correggere i collegamenti</h4>
        <div class="warn"><span>⚠</span><span>Mai aprire il secondario di un TA sotto carico: prima di toccare i fili S1/S2 chiudere i ponticelli di cortocircuito della morsettiera di prova. Operare secondo le procedure di sicurezza (CEI 11-27) e con i DPI previsti.</span></div>
        <ol class="steps">${d.passi.map(t => {
          const sub = /^\s+•/.test(t);
          return `<li class="${sub ? "sub" : ""}">${esc(t.replace(/^\s+•\s*/, ""))}</li>`;
        }).join("")}</ol></div>`;
    }
    if(d.alternativa.length) b += `<div class="sec"><h4>Da verificare prima di intervenire</h4><div class="alt">${d.alternativa.map(t=>`<p>${esc(t)}</p>`).join("")}</div></div>`;
    if(d.attesi){
      const a = d.attesi, sg = (v) => (v >= 0 ? "+" : "") + fmt(v,1);
      b += `<div class="sec"><h4>Valori attesi dopo la correzione</h4>
        <div class="att"><div><div class="k">P</div><div class="v">${sg(a.P)}</div><div class="k">kW · ${a.P>=0?"immissione":"prelievo"}</div></div>
        <div><div class="k">Q</div><div class="v">${sg(a.Q)}</div><div class="k">kvar</div></div>
        <div><div class="k">cosφ</div><div class="v">${fmt(a.cos,3)}</div><div class="k">&nbsp;</div></div></div>
        <p style="margin-top:9px;font-size:12.5px;color:var(--mut)">Stima con la convenzione CCI (P &gt; 0 immissione). Dopo l'intervento ripetere la verifica con i nuovi valori letti.</p></div>`;
    }
    $("mBd").innerHTML = b; $("mBd").scrollTop = 0;
    $("ov").classList.add("on"); $("dlg").classList.add("on"); $("mX").focus();
  }
  function chiudi(){ $("ov").classList.remove("on"); $("dlg").classList.remove("on"); }
  $("ov").addEventListener("click", chiudi); $("mX").addEventListener("click", chiudi);
  $("cause").addEventListener("click", (e) => { const c = e.target.closest(".cause"); if(c) apri(elenco[+c.dataset.i], c.dataset.n); });
  $("cause").addEventListener("keydown", (e) => { if(e.key === "Enter"){ const c = e.target.closest(".cause"); if(c){ e.stopPropagation(); apri(elenco[+c.dataset.i], c.dataset.n); } } });

  $("btnCalc").addEventListener("click", calcola);
  $("btnEx").addEventListener("click", () => {
    const d = {P:"23,4", Q:"-3,1", V12:"400", V23:"398", V31:"401", I1:"108", I2:"105", I3:"110"};
    Object.entries(d).forEach(([k,v]) => $(k).value = v);
    st.ins = "3TA"; st.flusso = "immissione"; setSeg("segIns","3TA"); setSeg("segFlusso","immissione"); aggIns(); salva(); calcola();
  });
  $("btnClr").addEventListener("click", () => {
    ["P","Q","V12","V23","V31","I1","I2","I3"].forEach(k => $(k).value = "");
    $("res").style.display = "none"; $("empty").style.display = ""; $("errMsg").textContent = ""; salva();
  });
  document.addEventListener("keydown", e => {
    if(e.key === "Escape") chiudi();
    else if(e.key === "Enter" && !$("dlg").classList.contains("on") && !e.target.closest(".cause")) calcola();
  });

  // il programma resta attivo finché la finestra è aperta
  setInterval(() => api("/api/ping").catch(() => { $("off").style.display = "grid"; }), 5000);
  api("/api/ping").catch(()=>{});
  let segnalato = false;
  function segnalaChiusura(){
    if(segnalato) return; segnalato = true;
    const u = "/api/chiudi?t=" + TOKEN;
    try{ if(navigator.sendBeacon && navigator.sendBeacon(u, "{}")) return; }catch(e){}
    try{ fetch(u, {method:"POST", body:"{}", keepalive:true}); }catch(e){}
  }
  window.addEventListener("pagehide", segnalaChiusura);
  window.addEventListener("beforeunload", segnalaChiusura);
  window.addEventListener("pageshow", () => { segnalato = false; });

  carica(); aggIns(); $("P").focus();
})();
</script>
</body>
</html>
"""


# --------------------------------------------------------------------------- #
#  Server locale
# --------------------------------------------------------------------------- #
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs


class Stato:
    ultimo_ping = None
    chiusura_richiesta = None
    termina = threading.Event()


def crea_server(porta=0):
    token = secrets.token_urlsafe(16)
    pagina = PAGINA.replace("%%TOKEN%%", token).encode("utf-8")

    class Gestore(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _invia(self, codice, corpo, tipo="application/json; charset=utf-8"):
            self.send_response(codice)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corpo)

        def do_GET(self):
            if urlparse(self.path).path in ("/", "/index.html"):
                self._invia(200, pagina, "text/html; charset=utf-8")
            else:
                self._invia(404, b"{}")

        def do_POST(self):
            u = urlparse(self.path)
            if parse_qs(u.query).get("t", [""])[0] != token:
                return self._invia(403, b'"accesso negato"')
            n = int(self.headers.get("Content-Length") or 0)
            try:
                dati = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                dati = {}
            if u.path == "/api/ping":
                Stato.ultimo_ping = time.time()
                Stato.chiusura_richiesta = None
                return self._invia(200, b"{}")
            if u.path == "/api/chiudi":
                Stato.chiusura_richiesta = time.time()
                return self._invia(200, b"{}")
            if u.path == "/api/analizza":
                try:
                    V = [float(v) for v in dati["V"]]
                    I = [None if v is None else float(v) for v in dati["I"]]
                    res = analizza(float(dati["P"]), float(dati["Q"]), V, I,
                                   float(dati.get("cosmin", 0.7)), float(dati.get("tol", 0.1)),
                                   dati.get("flusso", "immissione"), dati.get("inserzione", "3TA"))
                    corpo = json.dumps(risultato_json(res), ensure_ascii=False).encode("utf-8")
                    return self._invia(200, corpo)
                except Exception as ex:          # messaggio leggibile nell'interfaccia
                    return self._invia(400, str(ex).encode("utf-8"), "text/plain; charset=utf-8")
            self._invia(404, b"{}")

    srv = ThreadingHTTPServer(("127.0.0.1", porta), Gestore)
    srv.daemon_threads = True
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def trova_browser_app():
    """Browser basati su Chromium (Edge, Chrome, Chromium, Brave) che supportano --app."""
    cand = []
    if sys.platform.startswith("win"):
        basi = [os.environ.get(v) for v in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
        rel = [r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
               r"BraveSoftware\Brave-Browser\Application\brave.exe", r"Chromium\Application\chrome.exe"]
        cand = [os.path.join(b, r) for r in rel for b in basi if b]
    elif sys.platform == "darwin":
        cand = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
                "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"]
    else:
        for nome in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                     "microsoft-edge", "microsoft-edge-stable", "brave-browser", "vivaldi"):
            p = shutil.which(nome)
            if p:
                cand.append(p)
    for p in cand:
        if p and os.path.isfile(p):
            return p
    return None


def apri_finestra(url, forza_browser=False):
    """Apre l'interfaccia. Ritorna il processo della finestra dedicata, o None."""
    exe = None if forza_browser else trova_browser_app()
    if exe:
        profilo = tempfile.mkdtemp(prefix="verifica_ta_")
        arg = [exe, f"--app={url}", f"--user-data-dir={profilo}", "--window-size=1400,920",
               "--no-first-run", "--no-default-browser-check", "--disable-features=Translate",
               "--lang=it"]
        if sys.platform.startswith("linux") and hasattr(os, "geteuid") and os.geteuid() == 0:
            arg.append("--no-sandbox")
        try:
            proc = subprocess.Popen(arg, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            proc.profilo = profilo
            return proc
        except OSError:
            pass
    webbrowser.open(url)
    return None


def messaggio_errore(testo):
    print("ERRORE: " + testo, file=sys.stderr)
    if sys.platform.startswith("win") and (sys.stdout is None or not sys.stdout.isatty()):
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, testo, "Verifica TA CCI", 0x10)
        except Exception:
            pass


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Verifica collegamento analizzatore (CCI)")
    ap.add_argument("--browser", action="store_true",
                    help="apri nel browser predefinito invece che in una finestra dedicata")
    ap.add_argument("--porta", type=int, default=0, help="porta locale (predefinita: automatica)")
    ap.add_argument("--non-aprire", action="store_true", help="avvia solo il server e stampa l'indirizzo")
    a = ap.parse_args()

    try:
        srv, url = crea_server(a.porta)
    except OSError as ex:
        messaggio_errore(f"impossibile avviare il server locale: {ex}")
        return 1
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"Verifica TA CCI in esecuzione su {url}")

    proc = None if a.non_aprire else apri_finestra(url, a.browser)
    avvio = time.time()

    def finestra_chiusa():
        proc.wait()
        if time.time() - avvio > 4:        # la finestra dedicata è stata chiusa dall'utente
            Stato.termina.set()
    if proc is not None:
        threading.Thread(target=finestra_chiusa, daemon=True).start()

    if a.non_aprire:
        print("Apri l'indirizzo nel browser. Ctrl+C per terminare.")
    try:
        while not Stato.termina.wait(1.0):
            ora = time.time()
            if a.non_aprire:
                continue
            if Stato.chiusura_richiesta and ora - Stato.chiusura_richiesta > 4:
                break                          # pagina chiusa e non ricaricata
            if Stato.ultimo_ping is None:
                if ora - avvio > 120:
                    break                      # la pagina non si è mai collegata
            elif ora - Stato.ultimo_ping > 180:
                break                          # nessun segnale dalla pagina da 3 minuti
    except KeyboardInterrupt:
        pass
    srv.shutdown()
    if proc is not None:
        if proc.poll() is None:
            proc.terminate()
        shutil.rmtree(getattr(proc, "profilo", ""), ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
