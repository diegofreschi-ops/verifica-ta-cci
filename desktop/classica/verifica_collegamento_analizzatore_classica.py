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

Funziona su Windows e Ubuntu con Python 3.8+ (usa solo tkinter, già incluso;
su Ubuntu, se manca: sudo apt install python3-tk). Su Linux si può avviare con
./avvia_verifica.sh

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

try:                                   # la parte di calcolo funziona anche senza tkinter
    import tkinter as tk
    from tkinter import ttk, messagebox
except ImportError:                    # pragma: no cover
    tk = None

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
#  Resoconto (segmenti di testo con stile; le cause portano l'ipotesi associata)
# --------------------------------------------------------------------------- #
def report_segmenti(res):
    """Lista di (testo, stile, ipotesi_o_None). stile: titolo/ok/ko/OK/ATT/ERR/causa/sub/nota/None."""
    seg = []

    def riga(t="", stile=None, h=None):
        seg.append((t + "\n", stile, h))

    riga("GRANDEZZE  (convenzione CCI: P > 0 immissione, P < 0 prelievo)", "titolo")
    riga(f"P misurata                  : {res['P_cci']:+.2f} kW   "
         f"({'immissione' if res['P_cci'] >= 0 else 'prelievo'})")
    riga(f"Q misurata                  : {res['Q_cci']:+.2f} kvar")
    riga(f"Flusso atteso impostato     : {res['flusso']}")
    riga("Inserzione                  : " + ("ARON (2 TA su L1 e L3)"
                                            if res["inserzione"].upper() == "ARON" else "3 TA (3 elementi)"))
    riga(f"Tensione concatenata media  : {res['v_med']:.1f} V")
    riga(f"Corrente media (TA)         : {res['i_med']:.2f} A")
    riga(f"POTENZA IDEALE (cosφ = 1)    : {res['S_calc']:.2f} kW   (= √3 · V · I, tensioni × correnti)", "grande")
    riga(f"Potenza apparente misurata  : {res['S_mis']:.2f} kVA  (√(P²+Q²))")
    if res["S_mis"] > 0:
        riga(f"Fattore di potenza misurato : {res['pf_mis']:.3f}  ({tipo_cos(res['phi_mis'])})")
    riga(f"Rapporto S_mis / S_calc     : {res['rapporto']:.3f}   (atteso ≈ 1,00)")
    riga()
    riga("CONTROLLI PRELIMINARI", "titolo")
    for liv, t in res["controlli"]:
        riga(f"[{liv:3}] {t}", liv)
    riga()
    riga("ESITO", "titolo")
    comp = res["compatibili"]

    def causa(n, x):
        riga(f" {n}. {x['testo']}", "causa", x)
        riga(f"    → funzionamento reale: {tipo_cos(x['phi'])}, scarto modulo {x['err'] * 100:.1f}%"
             "     ▶ clicca per dettagli e correzione", "sub", x)

    if res["corretto"]:
        riga("✔ PARAMETRI CONGRUENTI: il collegamento risulta CORRETTO.", "ok")
        riga(f"  Funzionamento: {tipo_cos(res['corretto']['phi'])}.")
        altri = [x for x in comp if x is not res["corretto"]]
        if altri:
            riga("  Nota: i dati sono compatibili anche con le seguenti ipotesi (da escludere con "
                 "verifica in campo, es. sequenza fasi / senso di flusso noto):", "nota")
            for n, x in enumerate(altri[:4], 1):
                causa(n, x)
    elif comp:
        riga("✘ PARAMETRI NON CONGRUENTI con un collegamento corretto.", "ko")
        riga("  Possibili cause, dalla più probabile (clicca su una causa per i dettagli):", "nota")
        for n, x in enumerate(comp[:6], 1):
            causa(n, x)
    else:
        riga("✘ PARAMETRI NON CONGRUENTI e nessuna ipotesi di cablaggio standard li spiega "
             f"entro la tolleranza del {res['tolleranza'] * 100:.0f}%.", "ko")
        rp = res["rapporto"]
        if rp == rp and abs(rp - 1) > res["tolleranza"]:
            riga(f"  Il modulo √(P²+Q²) è {rp:.2f} volte √3·V·I: verificare rapporti TA/TV impostati, unità "
                 "di misura (W/kW), letture non contemporanee o carico molto squilibrato/distorto (armoniche).")
        if res["ipotesi"]:
            riga("  Ipotesi più vicine:", "nota")
            for n, x in enumerate(res["ipotesi"][:3], 1):
                causa(n, x)
    riga()
    riga("Nota: diagnosi basata sui totali P e Q; con carico molto squilibrato o fortemente distorto il "
         "risultato è indicativo. Per conferma usare i valori di P/Q per fase e il diagramma vettoriale "
         "dell'analizzatore.", "nota")
    return seg


def report(res):
    """Resoconto in testo semplice."""
    return "".join(t for t, _, _ in report_segmenti(res))


def dettaglio_testo(d):
    """Scheda di dettaglio in testo semplice (lista di (testo, stile))."""
    out = []

    def r(t="", s=None):
        out.append((t + "\n", s))

    if d["cosa"]:
        r("COSA SIGNIFICA", "titolo")
        for t in d["cosa"]:
            r(t, None)
            r()
    if d["effetto"]:
        r("EFFETTO SULLE MISURE", "titolo")
        for t in d["effetto"]:
            r(t, None)
            r()
    if d["passi"]:
        r("COME CORREGGERE I COLLEGAMENTI", "titolo")
        r("⚠ Mai aprire il secondario di un TA sotto carico: prima di toccare i fili S1/S2 chiudere i "
          "ponticelli di cortocircuito della morsettiera di prova. Operare secondo le procedure di "
          "sicurezza (CEI 11-27) e i DPI previsti.", "warn")
        r()
        n = 0
        for t in d["passi"]:
            if t.lstrip().startswith("•"):
                r("        → " + t.lstrip()[1:].strip(), "sub")
            else:
                n += 1
                r(f"  {n}. {t}", "passo")
        r()
    if d["alternativa"]:
        r("DA VERIFICARE PRIMA DI INTERVENIRE", "titolo")
        for t in d["alternativa"]:
            r(t, "alt")
        r()
    if d["attesi"]:
        a = d["attesi"]
        r("VALORI ATTESI DOPO LA CORREZIONE", "titolo")
        sp = lambda x: ("+" if x >= 0 else "") + fx(x, 1)
        r(f"P = {sp(a['P'])} kW ({'immissione' if a['P'] >= 0 else 'prelievo'})    "
          f"Q = {sp(a['Q'])} kvar    cosφ = {fx(a['cos'], 3)}", "grande")
        r("Stima con la convenzione CCI (P > 0 immissione). Dopo l'intervento ripetere la verifica con "
          "i nuovi valori letti.", "nota")
    return out


# --------------------------------------------------------------------------- #
#  Interfaccia grafica
# --------------------------------------------------------------------------- #
if tk is not None:
    class App(tk.Tk):
        CAMPI = [("P", "Potenza attiva P", "kW"),
                 ("Q", "Potenza reattiva Q", "kvar"),
                 ("V12", "Tensione V12", "V"),
                 ("V23", "Tensione V23", "V"),
                 ("V31", "Tensione V31", "V"),
                 ("I1", "Corrente I1", "A"),
                 ("I2", "Corrente I2", "A"),  # in Aron: calcolata, facoltativa
                 ("I3", "Corrente I3", "A")]

        def __init__(self):
            super().__init__()
            self.title("Verifica collegamento analizzatore - punto di consegna")
            self.geometry("1000x720")
            self.minsize(820, 580)
            self.mono = ("Consolas", 10) if self._win() else ("DejaVu Sans Mono", 10)

            frm = ttk.Frame(self, padding=10)
            frm.pack(fill="both", expand=True)

            inp = ttk.LabelFrame(frm, text="Valori letti sull'analizzatore", padding=8)
            inp.grid(row=0, column=0, sticky="nw")
            self.entries = {}
            for r, (key, lab, um) in enumerate(self.CAMPI):
                lbl = ttk.Label(inp, text=lab, width=19)   # larghezza fissa: niente salti di layout
                lbl.grid(row=r, column=0, sticky="w", pady=2)
                e = ttk.Entry(inp, width=12, justify="right")
                e.grid(row=r, column=1, padx=4)
                ttk.Label(inp, text=um).grid(row=r, column=2, sticky="w")
                self.entries[key] = e
                if key == "I2":
                    self.lbl_i2 = lbl
            ttk.Label(inp, text="P > 0 immissione, P < 0 prelievo", foreground="#666").grid(
                row=len(self.CAMPI), column=0, columnspan=3, sticky="w", pady=(4, 0))

            opt = ttk.LabelFrame(frm, text="Parametri di verifica", padding=8)
            opt.grid(row=1, column=0, sticky="nw", pady=(10, 0))
            ttk.Label(opt, text="cosφ minimo plausibile").grid(row=0, column=0, sticky="w")
            self.e_cos = ttk.Entry(opt, width=8, justify="right")
            self.e_cos.insert(0, "0.70")
            self.e_cos.grid(row=0, column=1, padx=4)
            ttk.Label(opt, text="Tolleranza modulo [%]").grid(row=1, column=0, sticky="w")
            self.e_tol = ttk.Entry(opt, width=8, justify="right")
            self.e_tol.insert(0, "10")
            self.e_tol.grid(row=1, column=1, padx=4)
            ttk.Label(opt, text="Flusso atteso al momento della misura:").grid(
                row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
            self.var_flusso = tk.StringVar(value="immissione")
            for r_, (val_, txt_) in enumerate([("immissione", "Immissione in rete (P > 0)"),
                                               ("prelievo", "Prelievo / acquisto (P < 0)"),
                                               ("entrambi", "Non noto")], start=3):
                ttk.Radiobutton(opt, text=txt_, value=val_, variable=self.var_flusso).grid(
                    row=r_, column=0, columnspan=2, sticky="w")
            ttk.Label(opt, text="Inserzione:").grid(row=6, column=0, sticky="w", pady=(6, 0))
            self.var_ins = tk.StringVar(value="3TA")
            ttk.Radiobutton(opt, text="3 TA (3 elementi)", value="3TA", variable=self.var_ins,
                            command=self._agg_ins).grid(row=7, column=0, columnspan=2, sticky="w")
            ttk.Radiobutton(opt, text="Aron - 2 TA (L1 e L3)", value="ARON", variable=self.var_ins,
                            command=self._agg_ins).grid(row=8, column=0, columnspan=2, sticky="w")

            btn = ttk.Frame(frm)
            btn.grid(row=2, column=0, sticky="we", pady=10)
            ttk.Button(btn, text="CALCOLA", command=self.calcola).pack(fill="x", pady=2)
            ttk.Button(btn, text="Esempio", command=self.esempio).pack(fill="x", pady=2)
            ttk.Button(btn, text="Pulisci", command=self.pulisci).pack(fill="x", pady=2)

            out = ttk.LabelFrame(frm, text="Risultato  (clicca su una causa per dettagli e correzione)",
                                 padding=4)
            out.grid(row=0, column=1, rowspan=4, sticky="nsew", padx=(10, 0))
            self.txt = self._crea_text(out)

            frm.columnconfigure(1, weight=1)
            frm.rowconfigure(3, weight=1)
            self.bind("<Return>", lambda e: self.calcola())
            self.res = None

        # ----- widget di testo con stili
        def _crea_text(self, parent):
            txt = tk.Text(parent, wrap="word", font=self.mono, padx=8, pady=6, cursor="arrow")
            sb = ttk.Scrollbar(parent, command=txt.yview)
            txt.configure(yscrollcommand=sb.set)
            txt.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            base = ("TkDefaultFont",)
            txt.tag_configure("titolo", font=base + (10, "bold"), foreground="#4b2aa8", spacing1=4)
            txt.tag_configure("grande", font=(self.mono[0], 11, "bold"), foreground="#075985")
            txt.tag_configure("ok", foreground="#0a7d16", font=base + (12, "bold"))
            txt.tag_configure("ko", foreground="#c0001a", font=base + (12, "bold"))
            txt.tag_configure("OK", foreground="#0a7d16")
            txt.tag_configure("ATT", foreground="#b45309")
            txt.tag_configure("ERR", foreground="#c0001a")
            txt.tag_configure("causa", font=base + (10, "bold"), foreground="#0b4f8a",
                              lmargin1=4, lmargin2=28, spacing1=6)
            txt.tag_configure("sub", foreground="#555", lmargin1=4, lmargin2=28)
            txt.tag_configure("nota", foreground="#666")
            txt.tag_configure("warn", background="#fff4d6", foreground="#7a4a00",
                              lmargin1=6, lmargin2=6, rmargin=6, spacing1=4, spacing3=4)
            txt.tag_configure("passo", lmargin1=4, lmargin2=26, spacing1=3)
            txt.tag_configure("alt", background="#efe9ff", foreground="#3b2a7a",
                              lmargin1=6, lmargin2=6, rmargin=6, spacing1=3, spacing3=3)
            txt.tag_configure("hover", background="#e6f0ff")
            return txt

        def _agg_ins(self):
            self.lbl_i2.configure(text="I2 calcolata (facolt.)" if self.var_ins.get() == "ARON"
                                  else "Corrente I2")

        @staticmethod
        def _win():
            import sys
            return sys.platform.startswith("win")

        def _num(self, s, nome):
            try:
                return float(s.strip().replace(",", "."))
            except ValueError:
                raise ValueError(f"Valore non valido per {nome}: '{s}'")

        def calcola(self):
            try:
                aron = self.var_ins.get() == "ARON"
                val = {}
                for k, _, _ in self.CAMPI:
                    testo_ = self.entries[k].get()
                    if aron and k == "I2" and not testo_.strip():
                        val[k] = None                      # I2 calcolata non disponibile
                    else:
                        val[k] = self._num(testo_, k)
                cosmin = self._num(self.e_cos.get(), "cosφ minimo")
                tol = self._num(self.e_tol.get(), "tolleranza") / 100.0
                V = [val["V12"], val["V23"], val["V31"]]
                I = [val["I1"], val["I2"], val["I3"]]
                if any(v is not None and v < 0 for v in V + I):
                    raise ValueError("Tensioni e correnti devono essere valori positivi (moduli).")
                if sum(V) <= 0 or sum(i for i in I if i is not None) <= 0:
                    raise ValueError("Inserire tensioni e correnti diverse da zero.")
            except ValueError as ex:
                messagebox.showerror("Errore di input", str(ex))
                return
            self.res = analizza(val["P"], val["Q"], V, I, cosmin, tol, self.var_flusso.get(),
                                self.var_ins.get())
            self._mostra(self.res)

        def _mostra(self, res):
            t = self.txt
            t.configure(state="normal")
            t.delete("1.0", "end")
            for tg in t.tag_names():
                if tg.startswith("link"):
                    t.tag_delete(tg)
            ultimo, n_link = None, 0
            for testo, stile, h in report_segmenti(res):
                tags = [stile] if stile else []
                if h is not None:
                    if h is not ultimo:
                        n_link += 1
                        nome = f"link{n_link}"
                        t.tag_bind(nome, "<Button-1>", lambda e, hh=h: self.apri_dettaglio(hh))
                        t.tag_bind(nome, "<Enter>", lambda e, nm=nome: self._hover(nm, True))
                        t.tag_bind(nome, "<Leave>", lambda e, nm=nome: self._hover(nm, False))
                        ultimo = h
                    tags.append(f"link{n_link}")
                t.insert("end", testo, tuple(tags))
            t.configure(state="disabled")

        def _hover(self, nome, on):
            t = self.txt
            t.configure(cursor="hand2" if on else "arrow")
            t.tag_remove("hover", "1.0", "end")
            if on:
                rng = t.tag_ranges(nome)
                for a, b in zip(rng[0::2], rng[1::2]):
                    t.tag_add("hover", a, b)

        def apri_dettaglio(self, h):
            d = spiega(h, self.res)
            w = tk.Toplevel(self)
            w.title("Dettaglio causa e correzione")
            w.geometry("760x620")
            w.transient(self)
            hd = ttk.Frame(w, padding=(12, 10, 12, 6))
            hd.pack(fill="x")
            ttk.Label(hd, text=d["titolo"], font=("TkDefaultFont", 11, "bold"),
                      wraplength=720, justify="left", foreground="#0b4f8a").pack(anchor="w")
            ttk.Button(w, text="Chiudi", command=w.destroy).pack(side="bottom", pady=(0, 10))
            corpo = ttk.Frame(w, padding=(10, 0, 10, 4))
            corpo.pack(fill="both", expand=True)
            txt = self._crea_text(corpo)
            txt.configure(font=("TkDefaultFont", 10))
            for testo, stile in dettaglio_testo(d):
                txt.insert("end", testo, (stile,) if stile else ())
            txt.configure(state="disabled")
            w.bind("<Escape>", lambda e: w.destroy())
            w.focus_set()

        def esempio(self):
            # un TA con polarità invertita (3 TA): P e Q risultano circa 1/3 del valore reale
            dati = dict(P="23.4", Q="-3.1", V12="400", V23="398", V31="401",
                        I1="108", I2="105", I3="110")
            self.var_ins.set("3TA")
            self.var_flusso.set("immissione")
            self._agg_ins()
            for k, v in dati.items():
                self.entries[k].delete(0, "end")
                self.entries[k].insert(0, v)
            self.calcola()

        def pulisci(self):
            for e in self.entries.values():
                e.delete(0, "end")
            self.txt.configure(state="normal")
            self.txt.delete("1.0", "end")
            self.res = None


def main():
    if tk is None:
        print("Errore: tkinter non è installato.\n"
              "  Ubuntu/Debian: sudo apt install python3-tk\n"
              "  Windows: reinstallare Python da python.org includendo 'tcl/tk and IDLE'.")
        raise SystemExit(1)
    try:
        app = App()
    except tk.TclError as ex:
        print(f"Errore: impossibile aprire la finestra grafica ({ex}).\n"
              "Avvia il programma da una sessione desktop (o via SSH con 'ssh -X').")
        raise SystemExit(1)
    app.mainloop()


if __name__ == "__main__":
    main()
