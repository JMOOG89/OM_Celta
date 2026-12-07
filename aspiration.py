# -*- coding: utf-8 -*-
"""
=====================================================================================
 ASPIRATION DES DONNÉES GRATUITES — ANALYSE ADVERSAIRE   (version 2)
 Match ciblé : Olympique de Marseille – Celta Vigo (Ligue Europa, J6, Vélodrome, 10/12/2026)
 Équipe analysée : CELTA VIGO (vue par le staff de l'OM) — données de ses matchs de Liga uniquement
=====================================================================================

CE QUE FAIT CE SCRIPT, DANS L'ORDRE
  1. Understat (facultatif) : xG « officiels », PPDA et classement de la ligue.
     S'il ne répond pas, le script utilise un xG MAISON (voir plus bas) et continue.
  2. WhoScored : tous les événements (passes, tirs, tacles…, avec coordonnées)
       a) des matchs de Liga du Celta (indispensable),
       b) puis, si COMPARAISON_LIGUE = True, de tous les matchs de LIGA ET DE LIGUE 1 déjà joués,
          pour comparer le Celta aux 19 autres clubs de Liga et aux 18 clubs de Ligue 1
          (rangs sur 38 clubs, moyennes, points forts/faibles), tous calculés avec le même xG maison.
  3. Enrichit les événements : séquences de jeu, receveur probable de chaque passe,
     score au moment de l'action (mène / égalité / mené), titulaires de chaque système.
  4. Calcule les 30 indicateurs ★ (dont 3 approximatifs) et toutes les tables utilisées
     par les graphiques de l'application, dans le dossier 000_Extraction_des_donnees.

LE xG MAISON (quand Understat ne répond pas)
  Petit modèle statistique (régression logistique) entraîné sur 18 404 tirs de Ligue 1 et
  de Premier League (saison 2015-16, StatsBomb Open Data). Il utilise la distance au but,
  l'angle de tir, la tête, le type de coup de pied arrêté et la contre-attaque.
  Il est bien calibré (1 747 buts prédits pour 1 747 marqués) mais moins précis qu'Understat :
  il ne voit ni la position des défenseurs ni celle du gardien.

AVANT LE PREMIER LANCEMENT (une seule fois, dans le terminal de VS Code)
  & 'C:\\Users\\julie\\AppData\\Local\\Programs\\Python\\Python311\\python.exe' -m pip install soccerdata pandas numpy

LANCEMENT (depuis le dossier Celta_OM)
  & 'C:\\Users\\julie\\AppData\\Local\\Programs\\Python\\Python311\\python.exe' aspiration.py

RECALCULER SANS RIEN RETÉLÉCHARGER (quelques minutes, sans Chrome)
  Mettre CACHE_SEUL = True (paramètres ci-dessous) puis lancer le script comme d'habitude : il relit le
  calendrier déjà enregistré et les matchs en cache. Utile après une modification des calculs.
  Remettre CACHE_SEUL = False pour récupérer les nouveaux matchs.

DURÉE
  - Matchs du Celta : environ 3 minutes par match (rien n'est en cache pour la Liga).
  - Comparatif Liga + Ligue 1 (COMPARAISON_LIGUE = True) : PREMIER lancement TRÈS LONG
    (~150 matchs de Liga à télécharger ; la Ligue 1 est en grande partie en cache depuis Auxerre_OM), environ
    3 minutes par match, soit plusieurs heures pour une centaine de matchs. À lancer le soir.
    Les fichiers du Celta sont écrits AVANT cette étape : l'application est utilisable
    tout de suite, et les rangs s'ajoutent à la fin. Si tu arrêtes le script (Ctrl + C),
    tout ce qui a été téléchargé reste en cache : le lancement suivant reprend où il en était.
"""

# =====================================================================================
# 0. IMPORTS
# =====================================================================================
import json                      # écrire meta.json
import os                        # variable d'environnement SOCCERDATA_DIR (facultative)
import time                      # mesurer la durée des étapes, faire des pauses
import traceback                 # afficher le détail d'une erreur sans arrêter le script
from datetime import datetime    # horodatage
from pathlib import Path         # chemins de fichiers

import numpy as np               # calculs numériques
import pandas as pd              # tableaux de données

# =====================================================================================
# 1. PARAMÈTRES — la seule partie à modifier pour un autre match
# =====================================================================================
EQUIPE_UNDERSTAT = "Celta Vigo"     # nom de l'équipe sur Understat
EQUIPE_WHOSCORED = "Celta Vigo"     # nom de l'équipe sur WhoScored
ADVERSAIRE_DU_MATCH = "Marseille"   # notre équipe (le staff qui lira le rapport)
DATE_DU_MATCH = "2026-12-10"        # seuls les matchs AVANT cette date sont utilisés
LIGUE = "ESP-La Liga"               # identifiant soccerdata du championnat
SAISON = "2627"                     # 2627 = saison 2026-2027

COMPARAISON_LIGUE = True            # True = télécharge les championnats ci-dessous pour les rangs (long la 1re fois)
LIGUES_COMPARAISON = ["ESP-La Liga", "FRA-Ligue 1"]   # championnats comparés (celui de l'équipe en premier)
UTILISER_UNDERSTAT = True           # False = ne pas essayer Understat (xG maison uniquement)

# Coupes d'Europe de l'équipe analysée (matchs AJOUTÉS à part : l'appli permet de choisir Liga / Europe / tout).
# [] = ne pas les télécharger. Le nom WhoScored est « Région - Compétition », tel qu'affiché sur whoscored.com.
COMPETITIONS_EUROPE = ["INT-Europa League"]
NOMS_WHOSCORED_EUROPE = {"INT-Europa League": "Europe - Europa League",          # noms exacts de WhoScored
                         "INT-Champions League": "Europe - Champions League",
                         "INT-Conference League": "Europe - Conference League"}

NB_MATCHS_FORME = 5                 # nombre de matchs pour la « forme » (1.1)
MINUTES_MIN_JOUEUR = 300            # minutes minimum pour classer un joueur
FENETRE_RECUP_TIR_S = 15            # récupération → tir en moins de N secondes (5.2, 6.2)
FENETRE_ENTREE_TIR_S = 10           # entrée dans la surface → tir en moins de N secondes (3.2)
FENETRE_CENTRE_TIR_S = 6            # centre → tir en moins de N secondes (= tir « sur centre », 2e ballon compris)

CACHE_SEUL = False                  # True = relit UNIQUEMENT les matchs déjà téléchargés (pas de Chrome, pas d'Internet,
                                    #        quelques minutes) : pratique pour recalculer après une modification du script

# Dossiers : le script travaille dans SON dossier (Celta_OM)
DOSSIER_PROJET = Path(__file__).resolve().parent
DOSSIER_DONNEES = DOSSIER_PROJET / "000_Extraction_des_donnees"
DOSSIER_DONNEES.mkdir(parents=True, exist_ok=True)
CACHE_SOCCERDATA = Path(os.environ.get("SOCCERDATA_DIR", Path.home() / "soccerdata")) / "data"   # cache de soccerdata
SORTIE = {"dossier": DOSSIER_DONNEES}   # dossier où « sauver » écrit (sous-dossiers europe / toutes pour l'Europe)

# =====================================================================================
# 2. REPÈRES DU TERRAIN ET CONSTANTES
# =====================================================================================
# Coordonnées Opta/WhoScored : x de 0 (but défendu) à 100 (but attaqué), toujours du point de
# vue de l'équipe qui fait l'action ; y de 0 (côté DROIT de l'attaquant) à 100 (côté GAUCHE).
INVERSER_Y = False      # passer à True si gauche/droite semblent inversés sur les cartes
LONGUEUR_M, LARGEUR_M = 105.0, 68.0

# 5 couloirs calés sur la surface et les 6 mètres (en y)
LIMITES_COULOIRS = [(78.9, 100.1, "Couloir G"), (63.2, 78.9, "Demi-esp. G"), (36.8, 63.2, "Axe"),
                    (21.1, 36.8, "Demi-esp. D"), (-0.1, 21.1, "Couloir D")]
ORDRE_COULOIRS = ["Couloir G", "Demi-esp. G", "Axe", "Demi-esp. D", "Couloir D"]
TIERS_MEDIAN, TIERS_OFFENSIF = 33.3, 66.7
SURFACE_X, SURFACE_Y_MIN, SURFACE_Y_MAX = 83.0, 21.1, 78.9
SIX_METRES_X = 94.2

# Codes de formation Opta (qualificatif « TeamFormation ») — table courante, à vérifier si besoin
FORMATIONS_OPTA = {
    2: "4-4-2", 3: "4-1-2-1-2", 4: "4-3-3", 5: "4-5-1", 6: "4-4-1-1", 7: "4-1-4-1",
    8: "4-2-3-1", 9: "4-3-2-1", 10: "5-3-2", 11: "5-4-1", 12: "3-5-2", 13: "3-4-3",
    14: "3-1-3-1-2", 15: "4-2-2-2", 16: "3-5-1-1", 17: "3-4-2-1", 18: "3-4-1-2",
    19: "3-1-4-2", 20: "3-4-3 (losange)", 21: "4-1-3-2", 22: "4-2-4", 23: "4-3-1-2", 24: "3-2-4-1",
}

# Coefficients du xG maison (régression logistique, voir l'en-tête du fichier)
XG_CONSTANTE = 2.2553
XG_COEFS = {"log_distance": -1.7977, "angle": 0.7527, "tete": -1.1163, "corner": -0.7495,
            "autre_cpa": -0.1741, "coup_franc_direct": 0.7033, "contre": 0.5299}
XG_PENALTY = 0.76

# Événements qui gagnent / perdent le ballon
TYPES_RECUP = ["BallRecovery", "Interception", "Tackle"]
TYPES_GARDIEN = ["KeeperPickup", "Claim", "Punch", "KeeperSweeper"]

RAPPORT = []            # une ligne par étape (OK / ERREUR)
XG_SOURCE = "maison"    # devient "Understat" si Understat répond


# =====================================================================================
# 3. PETITS OUTILS
# =====================================================================================

def log(message):
    """Affiche un message horodaté dans le terminal."""
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def executer(nom_etape, fonction, *args, **kwargs):
    """Lance une étape ; si elle plante, affiche l'erreur, la note, et le script continue."""
    debut = time.time()
    log(f"▶ {nom_etape}…")
    try:
        resultat = fonction(*args, **kwargs)
        log(f"  ✔ {nom_etape} ({time.time() - debut:.0f} s)")
        RAPPORT.append({"etape": nom_etape, "statut": "OK", "message": "", "duree_s": round(time.time() - debut)})
        return resultat
    except Exception as erreur:
        log(f"  ✖ {nom_etape} a échoué : {erreur}")
        traceback.print_exc()
        RAPPORT.append({"etape": nom_etape, "statut": "ERREUR", "message": str(erreur),
                        "duree_s": round(time.time() - debut)})
        return None


def sauver(df, nom_fichier):
    """Enregistre un tableau en CSV (séparateur ; et virgule décimale, lisible dans Excel)."""
    SORTIE["dossier"].mkdir(parents=True, exist_ok=True)
    df.to_csv(SORTIE["dossier"] / nom_fichier, index=False, sep=";", decimal=",", encoding="utf-8-sig")
    log(f"    → {nom_fichier} ({len(df)} lignes)")


def couloir(y):
    """Nom du couloir (sur 5) pour une coordonnée y."""
    if pd.isna(y):
        return np.nan
    if INVERSER_Y:
        y = 100 - y
    for bas, haut, nom in LIMITES_COULOIRS:
        if bas <= y < haut:
            return nom
    return np.nan


def tiers(x):
    """Nom du tiers (défensif / médian / offensif) pour une coordonnée x."""
    if pd.isna(x):
        return np.nan
    return "Tiers déf." if x < TIERS_MEDIAN else ("Tiers médian" if x < TIERS_OFFENSIF else "Tiers off.")


def distance_m(x, y, x2, y2):
    """Distance en mètres entre deux points du repère 0-100."""
    return np.sqrt(((x2 - x) * LONGUEUR_M / 100) ** 2 + ((y2 - y) * LARGEUR_M / 100) ** 2)


def distance_au_but_m(x, y):
    """Distance en mètres jusqu'au centre du but attaqué (100, 50)."""
    return distance_m(x, y, 100, 50)


def a_qualif(df, nom):
    """Vrai si l'événement porte le qualificatif « nom » (colonne 'quals' = 'Cross|Longball|…')."""
    return df["quals"].fillna("").str.contains(rf"(?:^|\|){nom}(?:\||$)", regex=True)


def coup_arrete(df):
    """Vrai pour les passes jouées sur coup de pied arrêté (corner, coup franc, touche, 6 mètres)."""
    return (a_qualif(df, "CornerTaken") | a_qualif(df, "FreekickTaken")
            | a_qualif(df, "ThrowIn") | a_qualif(df, "GoalKick"))


def dans_surface(x, y):
    """Vrai si le point est dans la surface de réparation attaquée."""
    return (x >= SURFACE_X) & (y >= SURFACE_Y_MIN) & (y <= SURFACE_Y_MAX)


def par_90(valeur, minutes):
    """Ramène un total à 90 minutes."""
    minutes = np.asarray(minutes, dtype=float)
    return np.where(minutes > 0, np.asarray(valeur, dtype=float) / np.where(minutes > 0, minutes, 1) * 90, np.nan)


def fmt(nombre, decimales=1):
    """Nombre à la française (1,5). Renvoie '–' si vide."""
    if nombre is None or (isinstance(nombre, (float, np.floating)) and np.isnan(nombre)):
        return "–"
    return f"{nombre:.{decimales}f}".replace(".", ",")


def vers_types_simples(df):
    """Convertit les types « modernes » de pandas (Int64, string…) en types classiques sans <NA>."""
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_bool_dtype(df[col]):
            df[col] = df[col].astype(object).where(df[col].notna(), False).astype(bool)
        elif pd.api.types.is_numeric_dtype(df[col]):
            df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)
        elif pd.api.types.is_string_dtype(df[col]) and not pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = df[col].astype(object).where(df[col].notna(), "")
    return df


def nettoyer_cache_casse(source):
    """Supprime les réponses vides / pages d'erreur gardées en cache par soccerdata (et les affiche)."""
    dossier = CACHE_SOCCERDATA / source
    if not dossier.exists():
        return
    for fichier in dossier.rglob("*.json"):
        contenu = fichier.read_bytes().strip()
        if len(contenu) == 0 or contenu[:1] not in (b"{", b"["):
            apercu = contenu[:300].decode("utf-8", errors="replace").replace("\n", " ")
            log(f"    Cache cassé supprimé : {fichier.name} — début du contenu : « {apercu or '(vide)'} »")
            fichier.unlink()


# =====================================================================================
# 4. TÉLÉCHARGEMENTS
# =====================================================================================

def telecharger_understat():
    """xG, PPDA et tirs Understat de tout le championnat (facultatif : le script vit sans)."""
    import soccerdata as sd
    nettoyer_cache_casse("Understat")
    try:
        us = sd.Understat(leagues=LIGUE, seasons=SAISON)
        matchs = us.read_team_match_stats()
    except json.JSONDecodeError:
        log("    Réponse illisible d'Understat : nouvel essai sans cache dans 10 s…")
        nettoyer_cache_casse("Understat")
        time.sleep(10)
        us = sd.Understat(leagues=LIGUE, seasons=SAISON, no_cache=True)
        try:
            matchs = us.read_team_match_stats()
        except json.JSONDecodeError:
            nettoyer_cache_casse("Understat")
            raise RuntimeError("Understat renvoie une réponse illisible : le script continue avec le xG maison.")
    matchs = vers_types_simples(matchs.reset_index())
    sauver(matchs, "understat_matchs_ligue.csv")
    tirs = vers_types_simples(us.read_shot_events().reset_index())
    tirs["situation"] = tirs["situation"].replace("", np.nan).fillna("Penalty")
    sauver(tirs, "understat_tirs_ligue.csv")
    return matchs, tirs


def ouvrir_cache_seul(nom_calendrier="whoscored_calendrier_ligue.csv"):
    """
    Lecteur « hors ligne » : relit le calendrier déjà enregistré et les matchs déjà en cache
    (dossier soccerdata), sans ouvrir Chrome. Les événements sont mis en forme par soccerdata,
    exactement comme lors d'un téléchargement normal.
    """
    import soccerdata as sd
    fichier_cal = DOSSIER_DONNEES / nom_calendrier
    if not fichier_cal.exists():
        raise RuntimeError(f"CACHE_SEUL = True mais {nom_calendrier} n'existe pas : lance d'abord une extraction normale.")
    cal = pd.read_csv(fichier_cal, sep=";", decimal=",", encoding="utf-8-sig")
    cal["season"] = cal["season"].astype(str)
    dossier = CACHE_SOCCERDATA / "WhoScored"
    en_cache = [(dossier / "events" / f"{l}_{s}" / f"{g}.json").exists()
                for l, s, g in zip(cal["league"], cal["season"], cal["game_id"])]
    manquants = len(cal) - sum(en_cache)
    if manquants:
        log(f"    ⓘ {manquants} match(s) du calendrier absents du cache : ignorés")
    cal = cal[en_cache].copy()
    ws = sd.WhoScored.__new__(sd.WhoScored)      # pas d'__init__ : aucune fenêtre Chrome
    ws.no_store, ws.no_cache, ws.data_dir = False, False, dossier
    index_cal = cal.set_index(["league", "season", "game"])
    ws.read_schedule = lambda force_cache=False: index_cal

    def lire_fichier(url, filepath, var=None, no_cache=False):
        if not Path(filepath).exists():
            raise ConnectionError(f"absent du cache : {filepath}")
        return open(filepath, "rb")
    ws.get = lire_fichier
    return ws, cal


def ouvrir_whoscored():
    """Ouvre le lecteur WhoScored (une fenêtre Chrome) et lit le calendrier de la saison."""
    if CACHE_SEUL:
        return ouvrir_cache_seul()
    import soccerdata as sd
    nettoyer_cache_casse("WhoScored")
    try:
        ligues = list(dict.fromkeys([LIGUE] + (LIGUES_COMPARAISON if COMPARAISON_LIGUE else [])))
        ws = sd.WhoScored(leagues=ligues, seasons=SAISON, headless=False)
    except Exception as erreur:
        if "Chrome not found" in str(erreur):
            raise RuntimeError("Google Chrome n'est pas installé : https://www.google.com/chrome/") from erreur
        raise
    cal = ws.read_schedule().reset_index()
    dates = pd.to_datetime(cal["date"], utc=True)
    joues = (dates < pd.Timestamp.now(tz="UTC")) & (dates < pd.Timestamp(DATE_DU_MATCH, tz="UTC"))
    cal = cal[joues].copy()
    sauver(cal, "whoscored_calendrier_ligue.csv")
    return ws, cal


def declarer_competitions_europe():
    """
    soccerdata ne connaît pas les coupes d'Europe sur WhoScored : on les lui déclare dans son fichier
    league_dict.json (dossier config de soccerdata). À faire AVANT le premier « import soccerdata ».
    """
    if not COMPETITIONS_EUROPE:
        return
    dossier = Path(os.environ.get("SOCCERDATA_DIR", Path.home() / "soccerdata")) / "config"
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / "league_dict.json"
    actuel = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
    for c in COMPETITIONS_EUROPE:
        actuel[c] = {"WhoScored": NOMS_WHOSCORED_EUROPE.get(c, c), "season_start": "Jul", "season_end": "Jun"}
    fichier.write_text(json.dumps(actuel, ensure_ascii=False, indent=2), encoding="utf-8")


def ouvrir_europe():
    """Calendrier des matchs européens DE L'ÉQUIPE (déjà joués, avant le match préparé)."""
    if CACHE_SEUL:
        return ouvrir_cache_seul("whoscored_calendrier_europe.csv")
    import soccerdata as sd
    ws = sd.WhoScored(leagues=COMPETITIONS_EUROPE, seasons=SAISON, headless=False)
    cal = ws.read_schedule().reset_index()
    dates = pd.to_datetime(cal["date"], utc=True)
    joues = (dates < pd.Timestamp.now(tz="UTC")) & (dates < pd.Timestamp(DATE_DU_MATCH, tz="UTC"))
    equipe = (cal["home_team"] == EQUIPE_WHOSCORED) | (cal["away_team"] == EQUIPE_WHOSCORED)
    cal = cal[joues & equipe].copy()
    if cal.empty:
        log(f"    ⓘ aucun match européen trouvé pour '{EQUIPE_WHOSCORED}'")
    sauver(cal, "whoscored_calendrier_europe.csv")
    return ws, cal


def table_postes(game_ids, equipe):
    """
    Postes OFFICIELS (Opta, via WhoScored) de chaque joueur, match par match : poste annoncé (GK, DC, DML,
    FW…) et case occupée dans le schéma (profondeur 0-10, largeur 0-10, 10 = côté gauche), avec les minutes
    passées dans chaque case (les remplaçants prennent la case du joueur qu'ils remplacent).
    """
    import glob
    lignes = []
    for gid in game_ids:
        fichiers = glob.glob(str(CACHE_SOCCERDATA / "WhoScored" / "events" / "*" / f"{int(gid)}.json"))
        if not fichiers:
            continue
        try:
            d = json.loads(Path(fichiers[0]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for cote in ("home", "away"):
            t = d.get(cote) or {}
            if t.get("name") != equipe:
                continue
            noms = {p["playerId"]: p.get("name") for p in t.get("players", [])}
            poste_annonce = {p["playerId"]: p.get("position") for p in t.get("players", [])}
            titulaire = {p["playerId"]: bool(p.get("isFirstEleven")) for p in t.get("players", [])}
            for f in t.get("formations", []):
                duree = max(0, (f.get("endMinuteExpanded") or 0) - (f.get("startMinuteExpanded") or 0))
                cases = f.get("formationPositions", [])
                for pid, slot in zip(f.get("playerIds", []), f.get("formationSlots", [])):
                    if not slot or slot > len(cases):
                        continue
                    c = cases[slot - 1]
                    lignes.append({"game_id": gid, "player_id": pid, "player": noms.get(pid),
                                   "poste": poste_annonce.get(pid), "titulaire": titulaire.get(pid, False),
                                   "systeme": "-".join(str(f.get("formationName", ""))),
                                   "profondeur": c.get("vertical"), "largeur": c.get("horizontal"), "minutes": duree})
    return pd.DataFrame(lignes)


def telecharger_evenements(ws, ids):
    """Télécharge les événements des matchs demandés (un match en échec est sauté)."""
    if not ids:
        return pd.DataFrame()
    return ws.read_events(match_id=[int(i) for i in ids], output_fmt="events", on_error="skip").reset_index()


# =====================================================================================
# 5. PRÉPARATION DES ÉVÉNEMENTS (valable pour toutes les équipes)
# =====================================================================================

def valeur_qualif(liste, nom):
    """Valeur d'un qualificatif précis (ex. 'InvolvedPlayers') dans la liste brute WhoScored."""
    if not isinstance(liste, (list, tuple)):
        return np.nan
    for q in liste:
        if isinstance(q, dict) and isinstance(q.get("type"), dict) and q["type"].get("displayName") == nom:
            return q.get("value", np.nan)
    return np.nan


def preparer_evenements(ev, cal):
    """
    Met les événements au propre et ajoute les colonnes utiles à toutes les analyses :
    qualificatifs lisibles, formation, temps en secondes, séquences de jeu, receveur probable
    de chaque passe, et score AVANT chaque action.
    """
    ev = ev.copy().reset_index(drop=True)
    ev["ordre"] = np.arange(len(ev))   # ordre d'origine des événements (sert à départager les égalités de temps)

    # 1) Qualificatifs : liste de dictionnaires -> 'Cross|Longball|…' + valeurs utiles
    def noms(liste):
        if not isinstance(liste, (list, tuple)):
            return ""
        return "|".join(str(q["type"].get("displayName", "")) for q in liste
                        if isinstance(q, dict) and isinstance(q.get("type"), dict))
    ev["quals"] = ev["qualifiers"].apply(noms)
    ev["formation_code"] = pd.to_numeric(ev["qualifiers"].apply(lambda l: valeur_qualif(l, "TeamFormation")),
                                         errors="coerce")
    ev["joueurs_formation"] = ev["qualifiers"].apply(lambda l: valeur_qualif(l, "InvolvedPlayers"))
    ev["postes_formation"] = ev["qualifiers"].apply(lambda l: valeur_qualif(l, "TeamPlayerFormation"))

    # 2) Infos du match (date, équipes)
    infos = cal[["game_id", "date", "home_team", "away_team"]].copy()
    infos["date"] = pd.to_datetime(infos["date"], utc=True).dt.tz_convert("Europe/Paris").dt.date.astype(str)
    ev = ev.drop(columns=[c for c in ["date", "home_team", "away_team"] if c in ev.columns])
    ev = ev.merge(infos, on="game_id", how="left")

    # 2bis) Les noms d'équipe des événements peuvent différer de ceux du calendrier
    #       (ex. « PSG » contre « Paris Saint-Germain »). Sans correction, toutes les actions de
    #       cette équipe seraient comptées comme celles de l'adversaire (PPDA de 7 630 !).
    #       Pour chaque match : s'il reste un seul nom inconnu et un seul nom manquant, on les relie.
    correspondances = {}
    for gid, g in ev.groupby("game_id"):
        noms_ev = set(g["team"].dropna().unique())
        dom, ext = g["home_team"].iloc[0], g["away_team"].iloc[0]
        inconnus = sorted(noms_ev - {dom, ext})
        manquants = [n for n in (dom, ext) if n not in noms_ev]
        if len(inconnus) == 1 and len(manquants) == 1:
            correspondances[(gid, inconnus[0])] = manquants[0]
    if correspondances:
        ev["team"] = [correspondances.get((g, t), t) for g, t in zip(ev["game_id"], ev["team"])]
        renommes = sorted({f"{a} → {b}" for (_, a), b in correspondances.items()})
        log(f"   Noms d'équipe alignés sur le calendrier : {', '.join(renommes)}")

    # 3) Temps en secondes (minute Opta continue : la 2e mi-temps démarre à 45')
    ev["temps_s"] = ev["minute"].astype(float) * 60 + ev["second"].fillna(0).astype(float)
    ev = ev.sort_values(["game_id", "temps_s", "ordre"], kind="stable").reset_index(drop=True)
    for col in ["is_touch", "is_shot", "is_goal"]:
        ev[col] = ev[col].fillna(False).astype(bool)

    # 4) Séquences de jeu : une nouvelle séquence commence quand l'équipe qui touche le
    #    ballon change, ou quand la mi-temps change.
    touches = ev[ev["is_touch"]].copy()
    prec = touches.groupby("game_id")[["team", "period"]].shift(1)
    nouvelle = (touches["team"] != prec["team"]) | (touches["period"] != prec["period"])
    touches["sequence"] = nouvelle.cumsum()
    ev["sequence"] = touches["sequence"]
    ev["sequence"] = ev.groupby("game_id")["sequence"].ffill().bfill()

    # 5) Receveur probable d'une passe réussie : le joueur de la même équipe qui touche le
    #    ballon juste après (moins de 6 s, même mi-temps). Approximation : Opta ne note pas le receveur.
    suiv = touches.groupby("game_id")[["team", "player", "temps_s", "period"]].shift(-1)
    ok = (suiv["team"] == touches["team"]) & (suiv["period"] == touches["period"]) \
        & (suiv["temps_s"] - touches["temps_s"] <= 6) & (suiv["player"] != touches["player"])
    touches["receveur"] = np.where(ok, suiv["player"], np.nan)
    ev["receveur"] = touches["receveur"]
    ev.loc[~((ev["type"] == "Pass") & (ev["outcome_type"] == "Successful")), "receveur"] = np.nan

    # 6) Score avant chaque action (domicile / extérieur). Un csc compte pour l'autre équipe.
    buts = ev["type"] == "Goal"
    csc = a_qualif(ev, "OwnGoal")
    equipe_dom = ev["team"] == ev["home_team"]
    but_dom = buts & (equipe_dom != csc)
    but_ext = buts & (equipe_dom == csc)
    ev["buts_dom_avant"] = but_dom.astype(int).groupby(ev["game_id"]).cumsum() - but_dom.astype(int)
    ev["buts_ext_avant"] = but_ext.astype(int).groupby(ev["game_id"]).cumsum() - but_ext.astype(int)

    colonnes = ["game_id", "date", "home_team", "away_team", "period", "minute", "second", "temps_s", "ordre",
                "type", "outcome_type", "team", "player_id", "player", "x", "y", "end_x", "end_y", "quals",
                "is_touch", "is_shot", "is_goal", "event_id", "related_event_id", "formation_code",
                "joueurs_formation", "postes_formation", "sequence", "receveur", "buts_dom_avant", "buts_ext_avant"]
    return ev[[c for c in colonnes if c in ev.columns]]


def vue_equipe(ev, equipe):
    """
    Événements des matchs d'UNE équipe, vus de son côté : qui fait l'action (equipe_analysee),
    adversaire, domicile/extérieur, et état du score avant l'action (Mène / Égalité / Mené).
    """
    v = ev[(ev["home_team"] == equipe) | (ev["away_team"] == equipe)].copy()
    dom = v["home_team"] == equipe
    v["equipe_analysee"] = v["team"] == equipe
    v["adversaire"] = np.where(dom, v["away_team"], v["home_team"])
    v["lieu"] = np.where(dom, "Dom.", "Ext.")
    pour = np.where(dom, v["buts_dom_avant"], v["buts_ext_avant"])
    contre = np.where(dom, v["buts_ext_avant"], v["buts_dom_avant"])
    v["etat_score"] = np.select([pour > contre, pour < contre], ["Mène", "Mené"], default="Égalité")
    return v


# =====================================================================================
# 6. TIRS (avec xG) — vus d'une équipe
# =====================================================================================

def xg_maison(t):
    """Applique le modèle xG maison à un tableau de tirs WhoScored (colonnes x, y, quals)."""
    dx = (100 - t["x"]) * LONGUEUR_M / 100
    dy = (50 - t["y"]) * LARGEUR_M / 100
    dist = np.sqrt(dx ** 2 + dy ** 2).clip(lower=1)
    angle = np.arctan2(7.32 * dx, dx ** 2 + dy ** 2 - (7.32 / 2) ** 2)
    angle = np.where(angle < 0, angle + np.pi, angle)
    z = (XG_CONSTANTE + XG_COEFS["log_distance"] * np.log(dist) + XG_COEFS["angle"] * angle
         + XG_COEFS["tete"] * a_qualif(t, "Head") + XG_COEFS["corner"] * a_qualif(t, "FromCorner")
         + XG_COEFS["autre_cpa"] * (a_qualif(t, "SetPiece") | a_qualif(t, "ThrowinSetPiece"))
         + XG_COEFS["coup_franc_direct"] * a_qualif(t, "DirectFreekick")
         + XG_COEFS["contre"] * a_qualif(t, "FastBreak"))
    xg = 1 / (1 + np.exp(-z))
    return np.where(a_qualif(t, "Penalty"), XG_PENALTY, xg)


def zone_tir(x, y):
    """Zone de tir lisible pour le staff."""
    if x >= SIX_METRES_X and 36.8 <= y <= 63.2:
        return "Surface de but"
    if x >= SURFACE_X and 36.8 <= y <= 63.2:
        return "Axe de la surface"
    if x >= SURFACE_X and 63.2 < y <= SURFACE_Y_MAX:
        return "Surface côté G"
    if x >= SURFACE_X and SURFACE_Y_MIN <= y < 36.8:
        return "Surface côté D"
    if x >= 70 and SURFACE_Y_MIN <= y <= SURFACE_Y_MAX:
        return "Entrée de surface"
    return "Loin / excentré"


def tirs_vue(v):
    """Tous les tirs des matchs de l'équipe (les siens et ceux concédés), enrichis."""
    t = v[v["is_shot"] & ~a_qualif(v, "OwnGoal")].copy()
    t["camp"] = np.where(t["equipe_analysee"], "pour", "contre")
    t["xg_maison"] = xg_maison(t)
    t["xg_understat"] = np.nan
    t["but"] = t["is_goal"]
    t["cadre"] = t["type"].isin(["Goal", "SavedShot"])
    t["zone"] = [zone_tir(a, b) for a, b in zip(t["x"], t["y"])]
    t["partie_corps"] = np.select([a_qualif(t, "Head"), a_qualif(t, "LeftFoot"), a_qualif(t, "RightFoot")],
                                  ["Tête", "Pied gauche", "Pied droit"], default="Autre")
    t["situation"] = np.select(
        [a_qualif(t, "Penalty"), a_qualif(t, "FromCorner"), a_qualif(t, "DirectFreekick"),
         a_qualif(t, "SetPiece") | a_qualif(t, "ThrowinSetPiece"), a_qualif(t, "FastBreak")],
        ["Penalty", "Corner", "Coup franc direct", "Autre CPA", "Contre-attaque"], default="Jeu placé")
    # Passe décisive : la passe à laquelle le tir est relié (related_event_id, même équipe)
    passes = v[v["type"] == "Pass"][["game_id", "team", "event_id", "player", "x", "y", "quals"]]
    passes = passes.rename(columns={"event_id": "related_event_id", "player": "passeur", "x": "passe_x",
                                    "y": "passe_y", "quals": "passe_quals"})
    t = t.merge(passes, on=["game_id", "team", "related_event_id"], how="left")
    pq = t["passe_quals"].fillna("")
    t["type_action"] = np.select(
        [t["situation"] == "Penalty", pq.str.contains("CornerTaken"), pq.str.contains("FreekickTaken"),
         pq.str.contains("Cross"), pq.str.contains("Throughball"), t["passeur"].notna(),
         a_qualif(t, "DirectFreekick")],
        ["Penalty", "Sur corner", "Sur coup franc", "Sur centre", "Passe en profondeur", "Sur passe",
         "Coup franc direct"], default="Action individuelle")
    # Début de l'action (1er événement de la séquence du tir)
    debut = v.sort_values(["game_id", "temps_s", "ordre"]).groupby("sequence")[["x", "y"]].first()
    t["debut_x"] = t["sequence"].map(debut["x"])
    t["debut_y"] = t["sequence"].map(debut["y"])
    return t


def associer_xg_understat(t, tirs_us):
    """Donne à chaque tir WhoScored l'xG Understat du même match / camp / minute (±1) le plus proche."""
    us = tirs_us.copy()
    us["date"] = pd.to_datetime(us["date"])
    for gid, groupe in t.groupby("game_id"):
        d = pd.Timestamp(groupe["date"].iloc[0])
        adv = groupe["adversaire"].iloc[0]
        cand = us[((us["date"] - d).abs() <= pd.Timedelta(days=1))
                  & (us["team"].isin([EQUIPE_UNDERSTAT]) | us["team"].str.contains(str(adv)[:5], case=False))]
        if cand.empty:
            continue
        for idx, tir in groupe.iterrows():
            meme = (cand["team"] == EQUIPE_UNDERSTAT) == bool(tir["equipe_analysee"])
            p = cand[meme & ((cand["minute"] - tir["minute"]).abs() <= 1)]
            if not p.empty:
                dd = (p["location_x"] * 100 - tir["x"]) ** 2 + (p["location_y"] * 100 - tir["y"]) ** 2
                t.loc[idx, "xg_understat"] = p.loc[dd.idxmin(), "xg"]
    return t


# =====================================================================================
# 7. TABLES DÉTAILLÉES (pour une équipe, vue de son côté)
# =====================================================================================

def gardiens(v):
    """
    Identifiants des gardiens de l'équipe : joueurs qui font des gestes de gardien (prises de balle,
    sorties aériennes, poings). Les 6 mètres ne suffisent pas : certains défenseurs centraux les tirent,
    ce qui les ferait passer pour des gardiens (toutes leurs passes deviendraient des « relances »).
    """
    g = v[v["equipe_analysee"] & v["type"].isin(TYPES_GARDIEN)]["player_id"].dropna().value_counts()
    if g.empty:
        return set()
    return set(g[g >= max(3, 0.2 * g.max())].index)


def table_relances(v):
    """Relances du gardien : longueur, zone d'arrivée, receveur probable."""
    r = v[v["equipe_analysee"] & (v["type"] == "Pass") & v["player_id"].isin(gardiens(v))].copy()
    r["longueur_m"] = distance_m(r["x"], r["y"], r["end_x"], r["end_y"])
    r["type_relance"] = np.where(a_qualif(r, "Longball") | (r["longueur_m"] > 32), "Longue", "Courte")
    r["couloir_arrivee"] = r["end_y"].apply(couloir)
    r["tiers_arrivee"] = r["end_x"].apply(tiers)
    r["six_metres"] = a_qualif(r, "GoalKick")
    return r


def table_passes_progressives(v):
    """Passes réussies hors CPA qui rapprochent le ballon du but d'au moins 25 %."""
    p = v[v["equipe_analysee"] & (v["type"] == "Pass") & (v["outcome_type"] == "Successful") & ~coup_arrete(v)].copy()
    p = p[(distance_au_but_m(p["end_x"], p["end_y"]) <= 0.75 * distance_au_but_m(p["x"], p["y"]))
          & (p["end_x"] > p["x"])]
    p["couloir"] = p["y"].apply(couloir)
    return p


def table_construction(v):
    """
    Touches de balle de l'équipe dans sa moitié, pendant les séquences qui démarrent dans son
    tiers défensif (phase de construction). Sert aux joueurs sollicités et à la structure moyenne.
    """
    debut = v[v["is_touch"]].groupby("sequence")["x"].first()
    seq_constr = debut[debut < TIERS_MEDIAN].index
    c = v[v["equipe_analysee"] & v["is_touch"] & v["sequence"].isin(seq_constr) & (v["x"] < 50)
          & v["player"].notna()].copy()
    return c


def table_couloirs(v, analysee=True):
    """Actions offensives (passes, dribbles) dans le dernier tiers, par couloir."""
    a = v[(v["equipe_analysee"] == analysee) & v["type"].isin(["Pass", "TakeOn"]) & (v["x"] >= TIERS_OFFENSIF)
          & ~coup_arrete(v)].copy()
    a["couloir"] = a["y"].apply(couloir)
    return a


def table_entrees_surface(v):
    """
    Entrées dans la surface : passe, centre ou conduite qui part de l'extérieur et finit dedans.
    Les conduites sont DÉDUITES (approximation) : entre deux actions successives de l'équipe,
    un déplacement d'au moins 3 m en moins de 10 s est considéré comme une conduite de balle.
    """
    p = v[v["equipe_analysee"] & (v["type"] == "Pass") & (v["outcome_type"] == "Successful") & ~coup_arrete(v)]
    p = p[~dans_surface(p["x"], p["y"]) & dans_surface(p["end_x"], p["end_y"])].copy()
    p["mode"] = np.where(a_qualif(p, "Cross"), "Centre", "Passe")
    p = p.assign(depart_x=p["x"], depart_y=p["y"], arrivee_x=p["end_x"], arrivee_y=p["end_y"])

    e = v[v["x"].notna()].copy()
    e["fin_x"] = e["end_x"].fillna(e["x"])
    e["fin_y"] = e["end_y"].fillna(e["y"])
    pr = e.groupby("game_id")[["equipe_analysee", "period", "temps_s", "fin_x", "fin_y"]].shift(1)
    cond = (e["equipe_analysee"] & pr["equipe_analysee"].fillna(False).astype(bool) & (e["period"] == pr["period"])
            & (e["temps_s"] - pr["temps_s"] <= 10)
            & (distance_m(pr["fin_x"], pr["fin_y"], e["x"], e["y"]) >= 3)
            & ~dans_surface(pr["fin_x"], pr["fin_y"]) & dans_surface(e["x"], e["y"]))
    c = e[cond].copy()
    c = c.assign(mode="Conduite", depart_x=pr.loc[cond, "fin_x"], depart_y=pr.loc[cond, "fin_y"],
                 arrivee_x=c["x"], arrivee_y=c["y"])
    cols = ["game_id", "date", "adversaire", "temps_s", "player", "mode", "depart_x", "depart_y", "arrivee_x",
            "arrivee_y", "receveur"]
    ent = pd.concat([p.reindex(columns=cols), c.reindex(columns=cols)], ignore_index=True)
    ent["couloir"] = ent["depart_y"].apply(couloir)
    tirs = v[v["equipe_analysee"] & v["is_shot"]][["game_id", "temps_s"]]
    ent["suivie_tir"] = [((tirs["game_id"] == g) & (tirs["temps_s"] > s) & (tirs["temps_s"] <= s + FENETRE_ENTREE_TIR_S)).any()
                         for g, s in zip(ent["game_id"], ent["temps_s"])]
    return ent


def zone_arrivee_centre(x_dep, y_dep, x, y):
    """Zone d'arrivée d'un centre ou d'un corner, vue du côté d'où il part."""
    if pd.isna(x):
        return "Inconnue"
    if x < SURFACE_X:
        return "Retrait / entrée de surface"
    cote_depart_haut = y_dep >= 50                 # le centre part du côté gauche de l'attaquant (y haut)
    meme_cote = (y >= 50) == cote_depart_haut
    if x >= SIX_METRES_X and 36.8 <= y <= 63.2:
        return "Premier poteau" if meme_cote else "Second poteau"
    if 36.8 <= y <= 63.2:
        return "Point de penalty"
    return "Côté de la surface (même côté)" if meme_cote else "Côté opposé de la surface"


def table_centres(v, avec_leve):
    """Centres en jeu (hors corners / coups francs) : côté, zone de départ, zone d'arrivée, type."""
    c = v[v["equipe_analysee"] & (v["type"] == "Pass") & a_qualif(v, "Cross")
          & ~a_qualif(v, "CornerTaken") & ~a_qualif(v, "FreekickTaken")].copy()
    c["reussi"] = c["outcome_type"] == "Successful"
    c["cote"] = np.where(c["y"] >= 50, "Gauche", "Droit")
    c["zone_depart"] = np.select([c["x"] >= 94, c["x"] >= SURFACE_X], ["Près de la ligne de but", "Hauteur de la surface"],
                                 default="Avant la surface")
    c["zone_arrivee"] = [zone_arrivee_centre(a, b, cx, cy) for a, b, cx, cy in zip(c["x"], c["y"], c["end_x"], c["end_y"])]
    retrait = (c["x"] >= 94) & c["end_x"].between(SURFACE_X, SIX_METRES_X) & c["end_y"].between(36.8, 63.2)
    if avec_leve:   # le qualificatif « Chipped » (ballon levé) existe dans les données
        c["type_centre"] = np.select([retrait, a_qualif(c, "Chipped")], ["En retrait", "Levé"], default="Tendu / au sol")
    else:
        c["type_centre"] = np.where(retrait, "En retrait", "Hauteur non renseignée")
    return c


def table_passes_cles(v):
    """Dernière passe (passe clé) avant chaque tir, et avant-dernière passe (même séquence)."""
    tirs = v[v["equipe_analysee"] & v["is_shot"]]
    liens = set(zip(tirs["game_id"], tirs["related_event_id"].dropna().astype(int)))
    nous = v[v["equipe_analysee"]].sort_values(["game_id", "temps_s", "ordre"])
    passes = nous[nous["type"] == "Pass"].copy()
    passes["cle"] = [(g, int(e)) in liens if pd.notna(e) else False for g, e in zip(passes["game_id"], passes["event_id"])]
    cles = passes[passes["cle"]].copy()
    reussies = passes[passes["outcome_type"] == "Successful"]
    avant = []
    for _, r in cles.iterrows():
        cand = reussies[(reussies["game_id"] == r["game_id"]) & (reussies["sequence"] == r["sequence"])
                        & (reussies["temps_s"] <= r["temps_s"]) & (reussies["ordre"] < r["ordre"])
                        & (reussies["temps_s"] >= r["temps_s"] - 15) & (reussies["player"] != r["player"])]
        if len(cand):
            a = cand.iloc[-1]
            avant.append((a["player"], a["x"], a["y"]))
        else:
            avant.append((np.nan, np.nan, np.nan))
    cles["avant_derniere_joueur"] = [a[0] for a in avant]
    cles["avant_derniere_x"] = [a[1] for a in avant]
    cles["avant_derniere_y"] = [a[2] for a in avant]
    cles["type_passe"] = np.select([a_qualif(cles, "CornerTaken"), a_qualif(cles, "FreekickTaken"),
                                    a_qualif(cles, "Cross"), a_qualif(cles, "Throughball")],
                                   ["Corner", "Coup franc", "Centre", "Passe en profondeur"], default="Passe")
    return cles


def table_transitions(v, analysee=True):
    """
    Séquences « récupération → tir en moins de 15 s » : où le ballon est récupéré, qui le
    récupère, qui touche le ballon ensuite, qui tire. analysee=False : celles de l'adversaire
    (= les contres que l'équipe concède), avec le joueur de l'équipe qui a perdu le ballon.
    """
    e = v.sort_values(["game_id", "temps_s", "ordre"])
    rec = e[(e["equipe_analysee"] == analysee) & e["type"].isin(TYPES_RECUP)
            & ((e["type"] != "Tackle") | (e["outcome_type"] == "Successful"))]
    tirs = e[(e["equipe_analysee"] == analysee) & e["is_shot"]]
    lignes = []
    for _, r in rec.iterrows():
        t = tirs[(tirs["game_id"] == r["game_id"]) & (tirs["period"] == r["period"]) & (tirs["temps_s"] > r["temps_s"])
                 & (tirs["temps_s"] <= r["temps_s"] + FENETRE_RECUP_TIR_S)]
        if t.empty:
            continue
        tir = t.iloc[0]
        entre = e[(e["game_id"] == r["game_id"]) & (e["temps_s"] >= r["temps_s"]) & (e["temps_s"] <= tir["temps_s"])
                  & (e["equipe_analysee"] == analysee) & e["is_touch"]]
        perte = e[(e["game_id"] == r["game_id"]) & (e["ordre"] < r["ordre"]) & (e["equipe_analysee"] != analysee)
                  & e["is_touch"]].tail(1)
        lignes.append({"game_id": r["game_id"], "date": r["date"], "adversaire": r["adversaire"],
                       "lieu": r.get("lieu", ""), "periode": "1re MT" if r["period"] == "FirstHalf" else "2e MT",
                       "minute": int(r["minute"]), "score_avant": r.get("etat_score", ""),
                       "recup_x": r["x"], "recup_y": r["y"], "recuperateur": r["player"],
                       "tir_x": tir["x"], "tir_y": tir["y"], "tireur": tir["player"], "but": tir["is_goal"],
                       "tir_temps_s": tir["temps_s"],
                       "xg": float(xg_maison(t.iloc[[0]])[0]),
                       "delai_s": tir["temps_s"] - r["temps_s"],
                       "joueurs": "|".join(entre["player"].dropna().astype(str).unique()),
                       "perdu_par": perte["player"].iloc[0] if len(perte) else np.nan})
    t = pd.DataFrame(lignes)
    if t.empty:
        return t
    # Un même tir peut suivre plusieurs récupérations (récupération, interception…) : on ne garde que la
    # DERNIÈRE avant le tir, sinon le tir (et le but) serait compté plusieurs fois.
    return t.drop_duplicates(subset=["game_id", "tir_temps_s"], keep="last").reset_index(drop=True)


def table_recuperations(v):
    """Toutes les récupérations de l'équipe, et si elles mènent à un tir rapide."""
    r = v[v["equipe_analysee"] & v["type"].isin(TYPES_RECUP)
          & ((v["type"] != "Tackle") | (v["outcome_type"] == "Successful"))].copy()
    tirs = v[v["equipe_analysee"] & v["is_shot"]][["game_id", "period", "temps_s"]]
    r["suivie_tir"] = [((tirs["game_id"] == g) & (tirs["period"] == p) & (tirs["temps_s"] > s)
                        & (tirs["temps_s"] <= s + FENETRE_RECUP_TIR_S)).any()
                       for g, p, s in zip(r["game_id"], r["period"], r["temps_s"])]
    return r


def ppda(v):
    """PPDA : passes adverses dans leurs 60 % ÷ nos actions défensives dans les 60 % adverses."""
    passes_adv = v[~v["equipe_analysee"] & (v["type"] == "Pass") & (v["x"] <= 60)]
    def_ = v[v["equipe_analysee"] & (v["x"] >= 40) & (v["type"].isin(["Tackle", "Interception", "Challenge"])
                                                   | ((v["type"] == "Foul") & (v["outcome_type"] == "Unsuccessful")))]
    return passes_adv, def_


def actions_defensives(v):
    """Actions défensives de l'équipe (pour la hauteur du bloc, approximation)."""
    return v[v["equipe_analysee"] & (v["type"].isin(["Tackle", "Interception", "BallRecovery", "Challenge", "BlockedPass"])
                                     | ((v["type"] == "Foul") & (v["outcome_type"] == "Unsuccessful")))]


def table_corners(v, analysee=True):
    """Corners tirés (analysee=True) ou subis (False) : côté, trajectoire, zone de chute, 1er ballon."""
    e = v.sort_values(["game_id", "temps_s", "ordre"])
    c = e[(e["equipe_analysee"] == analysee) & (e["type"] == "Pass") & a_qualif(e, "CornerTaken")].copy()
    c["cote"] = np.where(c["y"] >= 50, "Gauche", "Droit")
    c["trajectoire"] = np.select([a_qualif(c, "Inswinger"), a_qualif(c, "Outswinger"), a_qualif(c, "Straight")],
                                 ["Rentrant", "Sortant", "Tendu"], default="Non renseigné")
    c["longueur_m"] = distance_m(c["x"], c["y"], c["end_x"], c["end_y"])
    c["zone_chute"] = [("Joué court" if (l < 15 and ex < SURFACE_X) else zone_arrivee_centre(a, b, ex, ey))
                       for a, b, ex, ey, l in zip(c["x"], c["y"], c["end_x"], c["end_y"], c["longueur_m"])]
    c["pied"] = np.select([a_qualif(c, "LeftFoot"), a_qualif(c, "RightFoot")], ["Gauche", "Droit"], default="")
    # Trajectoire déduite du pied si Opta ne la renseigne pas : un droitier côté gauche
    # (ou un gaucher côté droit) donne un corner RENTRANT ; sinon SORTANT.
    rentrant = ((c["cote"] == "Gauche") & (c["pied"] == "Droit")) | ((c["cote"] == "Droit") & (c["pied"] == "Gauche"))
    sortant = ((c["cote"] == "Gauche") & (c["pied"] == "Gauche")) | ((c["cote"] == "Droit") & (c["pied"] == "Droit"))
    inconnu = c["trajectoire"] == "Non renseigné"
    c.loc[inconnu & rentrant, "trajectoire"] = "Rentrant"
    c.loc[inconnu & sortant, "trajectoire"] = "Sortant"
    # Premier ballon (approximation) : 1er événement décisif dans les 4 s qui suivent le corner
    gagnants = ["Clearance", "Interception", "Claim", "Punch", "Save", "KeeperPickup", "BallRecovery"]
    verdicts, joueurs = [], []
    for _, r in c.iterrows():
        suite = e[(e["game_id"] == r["game_id"]) & (e["ordre"] > r["ordre"]) & (e["temps_s"] <= r["temps_s"] + 4)]
        verdict, joueur = "Indéterminé", np.nan
        for _, s in suite.iterrows():
            defend = s["equipe_analysee"] != analysee     # l'équipe qui défend ce corner
            if defend and (s["type"] in gagnants or (s["type"] == "Aerial" and s["outcome_type"] == "Successful")):
                verdict, joueur = "Défense", s["player"]
                break
            if (not defend) and (s["is_shot"] or (s["type"] == "Aerial" and s["outcome_type"] == "Successful")):
                verdict, joueur = "Attaque", s["player"]
                break
        verdicts.append(verdict)
        joueurs.append(joueur)
    c["premier_ballon"] = verdicts
    c["premier_ballon_joueur"] = joueurs
    return c


def minutes_joueurs(v):
    """Minutes jouées par joueur (titulaire = 0' ; entrée / sortie via les remplacements)."""
    nous = v[v["equipe_analysee"] & v["player_id"].notna()]
    fin = v.groupby("game_id")["minute"].max().clip(lower=90)
    lignes = []
    for (gid, pid), e in nous.groupby(["game_id", "player_id"]):
        entree = e.loc[e["type"] == "SubstitutionOn", "minute"].min()
        sortie = e.loc[e["type"] == "SubstitutionOff", "minute"].min()
        lignes.append({"game_id": gid, "player_id": pid, "player": e["player"].iloc[0],
                       "minutes": max((fin[gid] if pd.isna(sortie) else sortie) - (0 if pd.isna(entree) else entree), 0)})
    return pd.DataFrame(lignes)


def metres_gagnes(e):
    """Mètres gagnés vers le but adverse par chaque passe réussie (0 si la passe recule)."""
    ok = (e["type"] == "Pass") & (e["outcome_type"] == "Successful") & e["end_x"].notna()
    avant = distance_m(e["x"], e["y"], 100, 50)
    apres = distance_m(e["end_x"], e["end_y"], 100, 50)
    return (avant - apres).clip(lower=0).where(ok, 0)


def table_joueurs(v, t, prog, cles, ent, trans=None):
    """Statistiques individuelles par 90 minutes, dont le score « maillon faible » combiné."""
    nous = v[v["equipe_analysee"]]
    mins = minutes_joueurs(v).groupby(["player_id", "player"])["minutes"].sum().reset_index()
    nom_vers_id = nous.dropna(subset=["player"]).drop_duplicates("player").set_index("player")["player_id"]
    tp = t[t["camp"] == "pour"]
    compte = lambda masque: nous[masque].groupby("player_id").size()
    stats = pd.DataFrame({
        "tirs": tp.groupby("player_id").size(), "buts": tp[tp["but"]].groupby("player_id").size(),
        "xg": tp.groupby("player_id")["xg"].sum(),
        # Grosses occasions : qualificatif Opta « BigChance » noté par l'opérateur (pas un modèle)
        "grosses_occasions": tp[a_qualif(tp, "BigChance")].groupby("player_id").size(),
        "passes_cles": cles.groupby("player_id").size(),
        "passes_progressives": prog.groupby("player_id").size(),
        "entrees_surface": ent.groupby(ent["player"].map(nom_vers_id)).size(),
        "dribbles_reussis": compte((nous["type"] == "TakeOn") & (nous["outcome_type"] == "Successful")),
        "pertes_balle": compte((nous["type"] == "Dispossessed")
                               | ((nous["type"] == "TakeOn") & (nous["outcome_type"] == "Unsuccessful"))
                               | ((nous["type"] == "BallTouch") & (nous["outcome_type"] == "Unsuccessful"))),
        "dribbles_subis": compte(nous["type"] == "Challenge"),
        "aeriens_gagnes": compte((nous["type"] == "Aerial") & (nous["outcome_type"] == "Successful")),
        "aeriens_perdus": compte((nous["type"] == "Aerial") & (nous["outcome_type"] == "Unsuccessful")),
        "tacles": compte(nous["type"] == "Tackle"),
        "fautes": compte((nous["type"] == "Foul") & (nous["outcome_type"] == "Unsuccessful")),
        # Ballons touchés (sollicitation du joueur)
        "ballons_touches": compte(nous["is_touch"]),
        # Passes décisives (qualificatif Opta « IntentionalGoalAssist »)
        "passes_dec": compte((nous["type"] == "Pass") & a_qualif(nous, "IntentionalGoalAssist")),
        # Mètres gagnés vers le but adverse par ses passes réussies (rapprochement du but)
        "metres_gagnes": metres_gagnes(nous).groupby(nous["player_id"]).sum(),
    }).fillna(0)
    stats.index.name = "player_id"
    j = mins.merge(stats.reset_index(), on="player_id", how="left").fillna(0)
    # Implication dans les transitions (récupération → tir en moins de 15 s)
    if trans is not None and len(trans):
        impl = trans["joueurs"].dropna().astype(str).str.split("|").explode().value_counts()
        j["transitions"] = j["player"].map(impl).fillna(0)
    else:
        j["transitions"] = 0
    for col in ["tirs", "buts", "xg", "grosses_occasions", "passes_cles", "passes_progressives", "entrees_surface", "dribbles_reussis",
                "pertes_balle", "dribbles_subis", "aeriens_perdus", "fautes", "ballons_touches", "passes_dec",
                "metres_gagnes", "transitions"]:
        j[f"{col}_90"] = par_90(j[col], j["minutes"])
    j["duels_perdus_90"] = j["dribbles_subis_90"] + j["aeriens_perdus_90"]
    j["pct_duels_gagnes"] = (j["tacles"] + j["aeriens_gagnes"]) / \
        (j["tacles"] + j["aeriens_gagnes"] + j["aeriens_perdus"] + j["dribbles_subis"]).replace(0, np.nan) * 100
    # Score « maillon faible » : moyenne des écarts à la moyenne de l'équipe (en écarts-types)
    # sur 3 critères : pertes de balle, dribbles subis, duels aériens perdus (par 90 min).
    eligibles = j["minutes"] >= MINUTES_MIN_JOUEUR
    for col in ["pertes_balle_90", "dribbles_subis_90", "aeriens_perdus_90"]:
        moy, et = j.loc[eligibles, col].mean(), j.loc[eligibles, col].std()
        j[f"z_{col}"] = (j[col] - moy) / (et if et and et > 0 else 1)
    j["score_maillon_faible"] = j[["z_pertes_balle_90", "z_dribbles_subis_90", "z_aeriens_perdus_90"]].mean(axis=1)
    # Score « menace » : grosses occasions Opta / 90 (finition) + passes qui amènent un tir / 90 (création)
    #                    → deux comptages Opta, sans modèle xG
    # Score « créateur » : ballons touchés / 90 (sollicité) + mètres gagnés / 90 (fait avancer)
    #                      + implication en transition / 90 (cherché vite à la récupération)
    def z(col):
        moy, et = j.loc[eligibles, col].mean(), j.loc[eligibles, col].std()
        return (j[col] - moy) / (et if et and et > 0 else 1)
    j["score_menace"] = (z("grosses_occasions_90") + z("passes_cles_90")) / 2
    j["score_createur"] = (z("ballons_touches_90") + z("metres_gagnes_90") + z("transitions_90")) / 3
    j["menace_90"] = j["score_menace"]
    return j


def table_formations(v):
    """Systèmes de départ et changements (avec le score au moment du changement)."""
    f = v[v["equipe_analysee"] & v["type"].isin(["FormationSet", "FormationChange"])].copy()
    f["systeme"] = f["formation_code"].map(FORMATIONS_OPTA)
    f["systeme"] = f["systeme"].fillna("code " + f["formation_code"].astype("Int64").astype(str))
    return f[["game_id", "date", "adversaire", "type", "minute", "systeme", "etat_score", "joueurs_formation",
              "postes_formation"]]


def table_titulaires(f, v):
    """Titulaires de chaque match (qualificatif InvolvedPlayers du FormationSet) et système joué."""
    noms = v.dropna(subset=["player_id"]).drop_duplicates("player_id").set_index("player_id")["player"]
    lignes = []
    for _, r in f[f["type"] == "FormationSet"].drop_duplicates("game_id").iterrows():
        try:
            ids = [int(float(x)) for x in str(r["joueurs_formation"]).split(",") if x.strip() not in ("", "nan")]
            postes = [int(float(x)) for x in str(r["postes_formation"]).split(",") if x.strip() not in ("", "nan")]
        except ValueError:
            continue
        if postes and len(postes) == len(ids):
            titulaires = [i for i, p in zip(ids, postes) if p > 0]
        else:
            titulaires = ids[:11]
        for pid in titulaires:
            lignes.append({"game_id": r["game_id"], "date": r["date"], "systeme": r["systeme"], "player_id": pid,
                           "player": noms.get(float(pid), noms.get(pid, f"Joueur {pid}"))})
    return pd.DataFrame(lignes)


def points_matchs(v):
    """Score final et points de chaque match, vus de l'équipe."""
    lignes = []
    for gid, e in v.groupby("game_id"):
        buts = e[e["type"] == "Goal"]
        csc = a_qualif(buts, "OwnGoal")
        pour = int((buts["equipe_analysee"] & ~csc).sum() + (~buts["equipe_analysee"] & csc).sum())
        contre = int((~buts["equipe_analysee"] & ~csc).sum() + (buts["equipe_analysee"] & csc).sum())
        lignes.append({"game_id": gid, "date": e["date"].iloc[0], "adversaire": e["adversaire"].iloc[0],
                       "lieu": e["lieu"].iloc[0], "buts_pour": pour, "buts_contre": contre,
                       "points": 3 if pour > contre else (1 if pour == contre else 0),
                       "resultat": "V" if pour > contre else ("N" if pour == contre else "D")})
    return pd.DataFrame(lignes).sort_values("date").reset_index(drop=True)


TRANCHES_15 = ["0-15'", "15-30'", "30-45'+", "45-60'", "60-75'", "75-90'+"]


def tranche_15(df):
    """Tranche de 15 minutes d'une action (les arrêts de jeu restent dans la dernière tranche de la mi-temps)."""
    mn = df["minute"].astype(float)
    mt1 = df["period"] == "FirstHalf"
    return pd.Series(np.select(
        [mt1 & (mn < 15), mt1 & (mn < 30), mt1, mn < 60, mn < 75],
        TRANCHES_15[:5], default=TRANCHES_15[5]), index=df.index)


def apres_evenement(tirs, evts, fenetre_s):
    """
    Pour chaque tir : vrai si un événement de « evts » de la MÊME équipe a eu lieu dans les
    N secondes qui précèdent (même match, même mi-temps). Sert aux tirs « sur centre » et
    « après récupération ».
    """
    if tirs.empty or evts.empty:
        return pd.Series(False, index=tirs.index)
    a = tirs[["game_id", "team", "period", "temps_s"]].copy()
    a["_i"] = a.index
    b = evts[["game_id", "team", "period", "temps_s"]].rename(columns={"temps_s": "t_evt"}).dropna()
    m = pd.merge_asof(a.sort_values("temps_s"), b.sort_values("t_evt"), left_on="temps_s", right_on="t_evt",
                      by=["game_id", "team", "period"], direction="backward")
    ok = (m["temps_s"] - m["t_evt"]) <= fenetre_s
    return pd.Series(ok.values, index=m["_i"].values).reindex(tirs.index).fillna(False).astype(bool)


def metriques_decision(v, t, nb):
    """
    Métriques « qui font décider » (mêmes définitions pour les 38 clubs), chacune en version
    attaque (ce que l'équipe crée) et défense (ce qu'elle concède) pour croiser deux équipes :
      - passes reçues dans la surface (défense perméable ou non),
      - xG sur centres (tir dans les 6 s après un centre, 2e ballon compris),
      - xG dans les 15 s après une récupération (= xG concédés après une perte),
      - xG et buts dans l'axe du but (largeur des 6 mètres),
      - pertes de balle dans son tiers défensif, duels aériens.
    """
    m = {}
    tnp = t[t["situation"] != "Penalty"]
    pour, contre = tnp["camp"] == "pour", tnp["camp"] == "contre"

    p = v[(v["type"] == "Pass") & (v["outcome_type"] == "Successful") & ~coup_arrete(v) & v["end_x"].notna()]
    dedans = dans_surface(p["end_x"], p["end_y"])
    m["passes_surface_match"] = (p["equipe_analysee"] & dedans).sum() / nb
    m["passes_surface_concedees_match"] = (~p["equipe_analysee"] & dedans).sum() / nb

    centres = v[(v["type"] == "Pass") & a_qualif(v, "Cross") & ~a_qualif(v, "CornerTaken")
                & ~a_qualif(v, "FreekickTaken")]
    sur_centre = apres_evenement(tnp, centres, FENETRE_CENTRE_TIR_S)
    m["xg_centre_match"] = tnp.loc[pour & sur_centre, "xg"].sum() / nb
    m["xg_centre_concede_match"] = tnp.loc[contre & sur_centre, "xg"].sum() / nb
    m["centres_match_tous"] = centres["equipe_analysee"].sum() / nb
    m["centres_concedes_match"] = (~centres["equipe_analysee"]).sum() / nb
    m["buts_centre"] = int(tnp.loc[pour & sur_centre, "but"].sum())
    m["buts_centre_concedes"] = int(tnp.loc[contre & sur_centre, "but"].sum())
    m["xg_par_centre"] = m["xg_centre_match"] / m["centres_match_tous"] if m["centres_match_tous"] else np.nan
    m["xg_par_centre_concede"] = (m["xg_centre_concede_match"] / m["centres_concedes_match"]
                                  if m["centres_concedes_match"] else np.nan)

    # Jeu de tête : ce qui compte, c'est le DANGER (xG et buts de la tête), et où les duels sont gagnés
    tete = tnp["partie_corps"] == "Tête"
    m["xg_tete_match"] = tnp.loc[pour & tete, "xg"].sum() / nb
    m["xg_tete_concede_match"] = tnp.loc[contre & tete, "xg"].sum() / nb
    m["buts_tete"] = int(tnp.loc[pour & tete, "but"].sum())
    m["buts_tete_concedes"] = int(tnp.loc[contre & tete, "but"].sum())

    rec = v[v["type"].isin(TYPES_RECUP) & ((v["type"] != "Tackle") | (v["outcome_type"] == "Successful"))]
    apres_rec = apres_evenement(tnp, rec, FENETRE_RECUP_TIR_S)
    m["xg_recup15_match"] = tnp.loc[pour & apres_rec, "xg"].sum() / nb
    m["xg_perte15_concede_match"] = tnp.loc[contre & apres_rec, "xg"].sum() / nb
    # Récupération → tir : on compte les TIRS (un tir précédé de plusieurs récupérations ne compte qu'une fois)
    m["recup_tir_match"] = (pour & apres_rec).sum() / nb

    axe = tnp["y"].between(36.8, 63.2)
    m["xg_axe_match"] = tnp.loc[pour & axe, "xg"].sum() / nb
    m["xg_axe_concede_match"] = tnp.loc[contre & axe, "xg"].sum() / nb
    m["pct_xg_axe_concede"] = tnp.loc[contre & axe, "xg"].sum() / max(tnp.loc[contre, "xg"].sum(), 1e-9) * 100
    bp, bc = t[(t["camp"] == "pour") & t["but"]], t[(t["camp"] == "contre") & t["but"]]
    m["pct_buts_axe"] = bp["y"].between(36.8, 63.2).mean() * 100 if len(bp) else np.nan
    m["pct_buts_axe_concedes"] = bc["y"].between(36.8, 63.2).mean() * 100 if len(bc) else np.nan
    m["xg_par_tir_concede"] = tnp.loc[contre, "xg"].mean() if contre.any() else np.nan

    nous = v[v["equipe_analysee"]]
    perte = ((nous["type"] == "Dispossessed")
             | (nous["type"].isin(["TakeOn", "BallTouch"]) & (nous["outcome_type"] == "Unsuccessful"))
             | ((nous["type"] == "Pass") & (nous["outcome_type"] == "Unsuccessful") & ~coup_arrete(nous)
                & ~a_qualif(nous, "Longball")))
    m["pertes_tiers_def_match"] = (perte & (nous["x"] < TIERS_MEDIAN)).sum() / nb

    aer = v[v["type"] == "Aerial"]
    a_nous = aer[aer["equipe_analysee"]]
    gagne = a_nous["outcome_type"] == "Successful"
    m["pct_aeriens_gagnes"] = gagne.mean() * 100 if len(a_nous) else np.nan
    off = a_nous["x"] >= TIERS_OFFENSIF                         # duels dans le dernier tiers adverse
    m["aeriens_off_gagnes_match"] = (off & gagne).sum() / nb
    m["pct_aeriens_off_gagnes"] = gagne[off].mean() * 100 if off.any() else np.nan
    surf = a_nous["x"] <= 100 - SURFACE_X                     # duels dans sa propre surface
    m["aeriens_surface_perdus_match"] = (surf & ~gagne).sum() / nb
    m["pct_aeriens_surface_gagnes"] = gagne[surf].mean() * 100 if surf.any() else np.nan

    # xG (hors penalty) par tranche de 15 minutes, créés et concédés (par match)
    tr = tranche_15(tnp)
    for k, lib in enumerate(TRANCHES_15):
        m[f"xg_pour_{k + 1}"] = tnp.loc[pour & (tr == lib), "xg"].sum() / nb
        m[f"xg_contre_{k + 1}"] = tnp.loc[contre & (tr == lib), "xg"].sum() / nb
    mt2 = tnp["period"] == "SecondHalf"
    m["pct_xg_concede_2e_mt"] = tnp.loc[contre & mt2, "xg"].sum() / max(tnp.loc[contre, "xg"].sum(), 1e-9) * 100
    m["pct_xg_concede_dernier_quart"] = (tnp.loc[contre & (tr == TRANCHES_15[-1]), "xg"].sum()
                                         / max(tnp.loc[contre, "xg"].sum(), 1e-9) * 100)
    m["pct_xg_cree_dernier_quart"] = (tnp.loc[pour & (tr == TRANCHES_15[-1]), "xg"].sum()
                                      / max(tnp.loc[pour, "xg"].sum(), 1e-9) * 100)
    # Gardien : part des tirs cadrés (hors penalty, hors tirs contrés par un défenseur) arrêtés
    cad = tnp[contre & tnp["type"].isin(["Goal", "SavedShot"]) & ~a_qualif(tnp, "Blocked")]
    m["pct_arrets"] = (1 - cad["but"].mean()) * 100 if len(cad) else np.nan
    # Gardien : sorties aériennes (captées ou boxées) et sorties « balayeur » hors de sa surface, par match
    nous = v[v["equipe_analysee"]]
    m["sorties_aeriennes_match"] = nous["type"].isin(["Claim", "Punch"]).sum() / nb
    m["balayeur_match"] = (nous["type"] == "KeeperSweeper").sum() / nb
    return m


# =====================================================================================
# 8. MÉTRIQUES D'UNE ÉQUIPE (mêmes définitions pour l'équipe analysée et pour toute la ligue)
# =====================================================================================

def analyser_equipe(ev, equipe, tirs_us=None, avec_leve=True, detail=False):
    """
    Calcule toutes les métriques d'une équipe. Si detail=True, renvoie aussi les tables
    détaillées utilisées par l'application (seulement pour l'équipe analysée).
    """
    v = vue_equipe(ev, equipe)
    nb = max(v["game_id"].nunique(), 1)
    t = tirs_vue(v)
    if tirs_us is not None and len(t):
        t = associer_xg_understat(t, tirs_us)
    # xG utilisé : Understat quand on l'a pour ce tir, sinon le xG maison
    t["xg"] = t["xg_understat"].where(t["xg_understat"].notna(), t["xg_maison"])
    tp, tc = t[t["camp"] == "pour"], t[t["camp"] == "contre"]
    np_p, np_c = tp[tp["situation"] != "Penalty"], tc[tc["situation"] != "Penalty"]
    cpa = ["Corner", "Coup franc direct", "Autre CPA"]

    pm = points_matchs(v)
    passes = v[v["type"] == "Pass"]
    poss = passes.groupby("game_id")["equipe_analysee"].mean() * 100
    der = passes[passes["x"] >= TIERS_OFFENSIF]
    tilt = der.groupby("game_id")["equipe_analysee"].mean() * 100
    rel = table_relances(v)
    prog = table_passes_progressives(v)
    coul = table_couloirs(v, True)
    rep_coul = coul["couloir"].value_counts(normalize=True).reindex(ORDRE_COULOIRS).fillna(0) * 100
    ent = table_entrees_surface(v)
    cent = table_centres(v, avec_leve)
    rec = table_recuperations(v)
    hautes = rec[rec["x"] >= (1 - 40 / LONGUEUR_M) * 100]
    passes_adv, def_ = ppda(v)
    defs = actions_defensives(v)
    corners_subis = table_corners(v, analysee=False)
    pb = corners_subis[corners_subis["premier_ballon"] != "Indéterminé"]

    m = {
        "equipe": equipe, "matchs": nb,
        "points_5": pm.tail(NB_MATCHS_FORME)["points"].sum(),
        "buts_pour_match": pm["buts_pour"].mean(), "buts_contre_match": pm["buts_contre"].mean(),
        "buts_moins_xg": tp["but"].sum() - tp["xg"].sum(),
        "possession": poss.mean(), "field_tilt": tilt.mean(),
        "relances_courtes_pct": (rel["type_relance"] == "Courte").mean() * 100 if len(rel) else np.nan,
        "passes_prog_match": len(prog) / nb,
        "entrees_surface_match": len(ent) / nb,
        "entrees_suivies_tir_pct": ent["suivie_tir"].mean() * 100 if len(ent) else np.nan,
        "centres_match": len(cent) / nb,
        "centres_reussis_pct": cent["reussi"].mean() * 100 if len(cent) else np.nan,
        "tirs_match": len(tp) / nb, "xg_match": np_p["xg"].sum() / nb,
        "xg_par_tir": np_p["xg"].mean() if len(np_p) else np.nan,
        "pct_tirs_surface": (tp["x"] >= SURFACE_X).mean() * 100 if len(tp) else np.nan,
        "pct_xg_cpa": tp[tp["situation"].isin(cpa)]["xg"].sum() / max(tp["xg"].sum(), 1e-9) * 100,
        "contres_tir_match": (tp["situation"] == "Contre-attaque").sum() / nb,
        "recup_tir_match": rec["suivie_tir"].sum() / nb,
        "tirs_concedes_contre_match": (tc["situation"] == "Contre-attaque").sum() / nb,
        "ppda": len(passes_adv) / max(len(def_), 1),
        "recup_hautes_match": len(hautes) / nb,
        "hauteur_def_m": defs["x"].mean() * LONGUEUR_M / 100 if len(defs) else np.nan,
        "tirs_concedes_match": len(tc) / nb, "xg_concede_match": np_c["xg"].sum() / nb,
        "xg_cpa_match": tp[tp["situation"].isin(cpa)]["xg"].sum() / nb,
        "xg_cpa_concede_match": tc[tc["situation"].isin(cpa)]["xg"].sum() / nb,
        "pct_buts_cpa": tp[tp["situation"].isin(cpa)]["but"].sum() / max(tp["but"].sum(), 1) * 100,
        "pct_buts_encaisses_cpa": tc[tc["situation"].isin(cpa)]["but"].sum() / max(tc["but"].sum(), 1) * 100,
        "corners_match": len(table_corners(v, True)) / nb,
        "premier_ballon_pct": (pb["premier_ballon"] == "Défense").mean() * 100 if len(pb) else np.nan,
    }
    for nom, val in rep_coul.items():
        m[f"pct_{nom}"] = val
    m.update(metriques_decision(v, t, nb))
    if not detail:
        return m

    tables = {"vue": v, "tirs": t, "points": pm, "relances": rel, "prog": prog, "couloirs": coul, "entrees": ent,
              "centres": cent, "recuperations": rec, "corners_subis": corners_subis, "passes_adv": passes_adv,
              "def": def_, "defs": defs, "poss": poss, "tilt": tilt}
    return m, tables


# =====================================================================================
# 9. INDICATEURS ★ (valeur, rang dans le championnat, statut point fort / point faible)
# =====================================================================================

def statut(rang_num, nb, sens):
    """Point fort (tiers du haut), point faible (tiers du bas) ou moyenne, selon le sens de la métrique."""
    if not rang_num or nb < 6 or sens == 0:
        return "Style" if sens == 0 and nb >= 6 else ""
    if rang_num <= nb / 3:
        return "Point fort"
    if rang_num > 2 * nb / 3:
        return "Point faible"
    return "Dans la moyenne"


def calculer_rang(serie, equipe, sens):
    """Rang de l'équipe dans la série (1 = le plus haut si sens ≥ 0, le plus bas si sens < 0)."""
    s = pd.Series(serie).dropna()
    if equipe not in s.index or len(s) < 2:
        return None, len(s)
    v = s[equipe]
    r = int((s < v).sum() + 1) if sens < 0 else int((s > v).sum() + 1)
    return r, len(s)


ZONES_BUT = ["HighLeft", "HighCentre", "HighRight", "LowLeft", "LowCentre", "LowRight"]


def gardiens_ligue(ev_l):
    """
    Repère des championnats comparés : % de tirs cadrés arrêtés par zone du but (qualificatifs Opta
    HighLeft… vus du tireur), hors penalty et tirs contrés. Écrit gardiens_ligue.json pour l'appli.
    """
    t = ev_l[ev_l["is_shot"] & ~a_qualif(ev_l, "OwnGoal") & ~a_qualif(ev_l, "Penalty")]
    t = t[t["type"].isin(["Goal", "SavedShot"]) & ~a_qualif(t, "Blocked")]
    res = {}
    for z in ZONES_BUT:
        c = t[a_qualif(t, z)]
        if len(c):
            res[z] = {"cadres": int(len(c)), "pct_arrets": round(float((c["type"] != "Goal").mean()) * 100, 1)}
    res["total"] = {"cadres": int(len(t)), "pct_arrets": round(float((t["type"] != "Goal").mean()) * 100, 1)}
    # repères par zone de tir (surface de but, axe de la surface…), surface de frappe et situation
    t = t.assign(zone_tir=[zone_tir(a, b) for a, b in zip(t["x"], t["y"])],
                 corps=np.where(a_qualif(t, "Head"), "Tête", "Pied"),
                 situation=np.select([a_qualif(t, "FromCorner") | a_qualif(t, "SetPiece") | a_qualif(t, "DirectFreekick")
                                      | a_qualif(t, "ThrowinSetPiece"), a_qualif(t, "FastBreak")],
                                     ["Coup de pied arrêté", "Contre-attaque"], default="Jeu placé"))
    for col in ("zone_tir", "corps", "situation"):
        res[col] = {k: {"cadres": int(len(g)), "pct_arrets": round(float((g["type"] != "Goal").mean()) * 100, 1)}
                    for k, g in t.groupby(col)}
    (DOSSIER_DONNEES / "gardiens_ligue.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


def valider_xg(ev_l):
    """
    Contrôle du modèle xG maison sur TOUS les tirs des championnats comparés (hors penalty) :
    somme des xG contre buts réels, corrélation par club, grosses occasions Opta. Écrit validation_xg.json,
    affiché dans l'appli (onglet « Liste des indicateurs ») pour savoir quelle confiance accorder aux xG.
    """
    t = ev_l[ev_l["is_shot"] & ~a_qualif(ev_l, "OwnGoal") & ~a_qualif(ev_l, "Penalty")].copy()
    t["xg"] = xg_maison(t)
    t["but"] = t["is_goal"].astype(int)
    t["big"] = a_qualif(t, "BigChance")
    eq = t.groupby("team").agg(buts=("but", "sum"), xg=("xg", "sum"))
    res = {"matchs": int(t["game_id"].nunique()), "tirs": int(len(t)), "buts": int(t["but"].sum()),
           "xg": round(float(t["xg"].sum()), 1), "corr_equipes": round(float(eq.corr().iloc[0, 1]), 2),
           "ecart_equipe_buts": round(float((eq["buts"] - eq["xg"]).abs().mean()), 1),
           "grosses_occasions_opta": int(t["big"].sum()),
           "taux_but_grosses": round(float(t.loc[t["big"], "but"].mean()) * 100) if t["big"].any() else None,
           "ligues": " + ".join(LIGUES_COMPARAISON) + f" {SAISON}"}
    (DOSSIER_DONNEES / "validation_xg.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"    xG maison : {res['xg']} xG pour {res['buts']} buts sur {res['tirs']} tirs (corrélation clubs {res['corr_equipes']})")


def construire_indicateurs(m, tab, comparatif, us_ligue):
    """
    Construit le tableau des 30 indicateurs ★. 'comparatif' = métriques WhoScored de toutes les
    équipes (ou None), 'us_ligue' = classement Understat (ou None) pour les xG et le PPDA.
    """
    lignes = []
    series = {}   # métrique -> (série des valeurs par équipe, nom de l'équipe dans cette série)
    if comparatif is not None and len(comparatif) > 1:
        for col in comparatif.columns:
            if col not in ("equipe", "ligue"):
                series[col] = (comparatif.set_index("equipe")[col], EQUIPE_WHOSCORED)
    if us_ligue is not None:
        for cle, col in {"xg_match": "npxg_pour", "xg_concede_match": "npxg_contre", "ppda": "ppda",
                         "buts_moins_xg": "buts_moins_xg"}.items():
            series[cle] = (us_ligue.set_index("equipe")[col], EQUIPE_UNDERSTAT)

    def val(cle):
        """Valeur de l'équipe pour une métrique (Understat prioritaire quand disponible)."""
        if cle in series and series[cle][1] in series[cle][0].index:
            return series[cle][0][series[cle][1]]
        return m.get(cle, np.nan)

    def ajouter(id_, libelle, valeur, detail, cle=None, sens=0, approx=False, source="WhoScored"):
        r, n = calculer_rang(*series[cle], sens) if cle in series else (None, 0)
        moy = series[cle][0].mean() if cle in series else np.nan
        lignes.append({"id": id_, "onglet": id_.split(".")[0], "libelle": libelle, "valeur": valeur,
                       "detail": detail, "cle": cle or "", "valeur_num": val(cle) if cle else np.nan,
                       "moyenne_ligue": moy, "rang": f"{r}{'er' if r == 1 else 'e'} / {n}" if r else "",
                       "rang_num": r or np.nan, "nb_equipes": n, "sens": sens, "statut": statut(r, n, sens),
                       "approx": approx, "source": source})

    t, pm, v = tab["tirs"], tab["points"], tab["vue"]
    xg_src = "Understat" if XG_SOURCE == "Understat" else "xG estimé (modèle maison)"
    # Pour les métriques comparées entre clubs, l'xG est le xG maison (le même pour tous)
    xg_cmp = "xG maison (comparable entre clubs)" if len(series) and XG_SOURCE == "Understat" else xg_src
    der5 = pm.tail(NB_MATCHS_FORME)

    # --- Onglet 1 ---
    ajouter("1.1", "Forme sur 5 matchs", f"{int(der5['points'].sum())} pts / {3 * len(der5)}",
            f"{''.join(der5['resultat'])} · buts {fmt(der5['buts_pour'].mean())} pour, {fmt(der5['buts_contre'].mean())} contre",
            "points_5", +1)
    e = val("buts_moins_xg")
    ajouter("1.2", "Écart buts − xG", f"{'+' if e >= 0 else ''}{fmt(e)} buts",
            "positif = plus efficaces que leurs occasions", "buts_moins_xg", +1, source=xg_src)
    f = tab["formations"]
    depart = f[f["type"] == "FormationSet"].drop_duplicates("game_id")
    if len(depart):
        top = depart["systeme"].value_counts()
        # Vrais changements de système : le système change par rapport au précédent du même match
        # (Opta note aussi des « FormationChange » sans changement de système, lors de remplacements)
        fo = f.sort_values(["game_id", "minute"])
        nb_chg = int(((fo["type"] == "FormationChange")
                      & (fo["systeme"] != fo.groupby("game_id")["systeme"].shift(1))).sum())
        ajouter("1.3", "Système de départ", f"{top.index[0]} · {top.iloc[0] / len(depart) * 100:.0f} %",
                f"{len(top)} systèmes utilisés · {nb_chg} changements en match")

    # --- Onglet 2 ---
    ajouter("2.1", "Field tilt (territoire)", f"{fmt(val('field_tilt'), 0)} %",
            f"possession estimée {fmt(val('possession'), 0)} %", "field_tilt", +1)
    ajouter("2.2", "Relances courtes du gardien", f"{fmt(val('relances_courtes_pct'), 0)} %",
            f"{len(tab['relances'])} relances analysées", "relances_courtes_pct", 0)
    # Répartition en 3 bandes (côté gauche / axe / côté droit) : plus lisible que 5 couloirs
    bandes = tab["prog"]["couloir"].map({"Couloir G": "G", "Demi-esp. G": "G", "Axe": "Axe",
                                         "Demi-esp. D": "D", "Couloir D": "D"})
    rep = bandes.value_counts(normalize=True) * 100
    ajouter("2.3", "Passes progressives", f"{fmt(val('passes_prog_match'), 0)} / match",
            " · ".join(f"{b} {rep.get(b, 0):.0f} %" for b in ("G", "Axe", "D")),
            "passes_prog_match", +1)

    # --- Onglet 3 ---
    pct = {c: m.get(f"pct_{c}", np.nan) for c in ORDRE_COULOIRS}
    dom = max(pct, key=lambda c: -1 if pd.isna(pct[c]) else pct[c])
    ajouter("3.1", "Couloir dominant", f"{dom} · {fmt(pct[dom], 0)} %",
            f"moyenne de la ligue sur ce couloir : {fmt(series[f'pct_{dom}'][0].mean(), 0) if f'pct_{dom}' in series else '–'} %",
            f"pct_{dom}", 0)
    ajouter("3.2", "Entrées dans la surface", f"{fmt(val('entrees_surface_match'), 0)} / match",
            f"{fmt(val('entrees_suivies_tir_pct'), 0)} % suivies d'un tir en moins de {FENETRE_ENTREE_TIR_S} s",
            "entrees_surface_match", +1, approx=True)
    ajouter("3.3", "Centres", f"{fmt(val('centres_match'), 0)} / match",
            f"{fmt(val('centres_reussis_pct'), 0)} % réussis", "centres_match", 0)

    # --- Onglet 4 ---
    ajouter("4.1", "xG hors penalty", f"{fmt(val('xg_match'), 2)} / match", f"{fmt(m['xg_par_tir'], 2)} xG par tir",
            "xg_match", +1, source=xg_src)
    ajouter("4.2", "Tirs dans la surface", f"{fmt(val('pct_tirs_surface'), 0)} %", f"{fmt(m['tirs_match'])} tirs / match",
            "pct_tirs_surface", +1)
    ajouter("4.3", "Part des xG sur CPA", f"{fmt(val('pct_xg_cpa'), 0)} %", f"{fmt(m['pct_buts_cpa'], 0)} % des buts",
            "pct_xg_cpa", 0, source=xg_cmp)

    # --- Onglet 5 ---
    ajouter("5.1", "Contres jusqu'au tir", f"{fmt(val('contres_tir_match'))} / match",
            f"{int(t[(t['camp'] == 'pour') & (t['situation'] == 'Contre-attaque')]['but'].sum())} but(s) en contre",
            "contres_tir_match", +1)
    ajouter("5.2", f"Récupération → tir ≤ {FENETRE_RECUP_TIR_S} s", f"{fmt(val('recup_tir_match'))} / match", "",
            "recup_tir_match", +1)
    ajouter("5.3", "Tirs concédés en contre", f"{fmt(val('tirs_concedes_contre_match'))} / match",
            f"{int(t[(t['camp'] == 'contre') & (t['situation'] == 'Contre-attaque')]['but'].sum())} but(s) encaissé(s)",
            "tirs_concedes_contre_match", -1)

    # --- Onglet 6 ---
    ajouter("6.1", "PPDA (intensité du pressing)", fmt(val("ppda")), "plus c'est bas, plus ils pressent", "ppda", -1,
            source="Understat" if us_ligue is not None and "ppda" in series else "WhoScored")
    ajouter("6.2", "Récupérations hautes", f"{fmt(val('recup_hautes_match'))} / match",
            "dans les 40 derniers mètres", "recup_hautes_match", +1)
    ajouter("6.3", "Hauteur des actions défensives", f"{fmt(val('hauteur_def_m'), 0)} m",
            "depuis leur but", "hauteur_def_m", 0, approx=True)

    # --- Onglet 7 ---
    ajouter("7.1", "xG concédés hors penalty", f"{fmt(val('xg_concede_match'), 2)} / match",
            f"{fmt(m['tirs_concedes_match'])} tirs concédés / match", "xg_concede_match", -1, source=xg_src)
    tc = t[t["camp"] == "contre"]
    if len(tc):
        z = tc["zone"].value_counts(normalize=True) * 100
        ajouter("7.2", "Zone la plus touchée", f"{z.idxmax()} · {z.max():.0f} %", "des tirs concédés")
        # Côté faible : où commencent les actions adverses qui finissent en tir, pondéré par le
        # danger (xG), en comparant le côté droit et le côté gauche de l'équipe analysée (hors axe).
        # Pour l'attaquant adverse, son côté gauche (y haut) = le côté droit de l'équipe analysée.
        orig = tc.dropna(subset=["debut_y"])
        droite_aja = orig.loc[orig["debut_y"] >= 63.2, "xg"].sum()
        gauche_aja = orig.loc[orig["debut_y"] < 36.8, "xg"].sum()
        if droite_aja + gauche_aja > 0:
            cote_f, part = (("droit", droite_aja) if droite_aja >= gauche_aja else ("gauche", gauche_aja))
            ajouter("7.3", "Côté faible", f"Leur côté {cote_f} · {part / (droite_aja + gauche_aja) * 100:.0f} %",
                    "des xG concédés venant des côtés (départ de l'action)", source=f"WhoScored + {xg_src}")

    # --- Onglet 8 ---
    ajouter("8.1", "xG sur CPA", f"{fmt(val('xg_cpa_match'), 2)} / match", f"{fmt(m['pct_buts_cpa'], 0)} % de leurs buts",
            "xg_cpa_match", +1, source=xg_cmp)
    c = tab["corners"]
    if len(c):
        traj = c.loc[c["trajectoire"] != "Non renseigné", "trajectoire"].value_counts(normalize=True)
        ajouter("8.2", "Corners", f"{fmt(val('corners_match'))} / match",
                f"{traj.iloc[0] * 100:.0f} % {traj.index[0].lower()}s (déduit du pied)" if len(traj)
                else "trajectoire non renseignée", "corners_match", 0)
        top = c["player"].value_counts()
        ajouter("8.3", "Tireur principal", str(top.index[0]), f"{top.iloc[0] / len(c) * 100:.0f} % des corners")

    # --- Onglet 9 ---
    ajouter("9.1", "xG concédés sur CPA", f"{fmt(val('xg_cpa_concede_match'), 2)} / match",
            f"{fmt(m['pct_buts_encaisses_cpa'], 0)} % des buts encaissés", "xg_cpa_concede_match", -1, source=xg_cmp)
    cs = tab["corners_subis"]
    if len(cs):
        z = cs["zone_chute"].value_counts(normalize=True) * 100
        ajouter("9.2", "Zone visée par les adversaires", f"{z.idxmax()} · {z.max():.0f} %", "des corners subis")
    ajouter("9.3", "Premier ballon gagné (corners subis)", f"{fmt(val('premier_ballon_pct'), 0)} %", "",
            "premier_ballon_pct", +1, approx=True)

    # --- Onglet 10 ---
    j = tab["joueurs"]
    # joueurs réguliers seulement (≥ 35 % des minutes du plus utilisé) ; pas de défenseur en « menace n° 1 »
    el = j[j["minutes"] >= max(MINUTES_MIN_JOUEUR, 0.35 * j["minutes"].max())]
    vue_ = tab["vue"]
    x_moy = vue_[vue_["equipe_analysee"] & vue_["is_touch"]].groupby("player_id")["x"].mean()
    devant = el[el["player_id"].map(x_moy).fillna(50) >= 40]
    if len(el):
        a = (devant if len(devant) else el).sort_values("score_menace", ascending=False).iloc[0]
        ajouter("10.1", "Menace n° 1", f"{a['player']}",
                f"{fmt(a['grosses_occasions_90'])} grosses occ. / 90 · {fmt(a['passes_cles_90'])} passes → tir / 90 · "
                f"{int(a['buts'])} but(s)", source="WhoScored (Opta)")
        b = el[el["player_id"] != a["player_id"]].sort_values("score_createur", ascending=False).iloc[0]
        ajouter("10.2", "Créateur", f"{b['player']}",
                f"{fmt(b['ballons_touches_90'], 0)} ballons / 90 · {fmt(b['metres_gagnes_90'], 0)} m gagnés / 90")
        w = el[~el["player_id"].isin([a["player_id"], b["player_id"]])].sort_values("score_maillon_faible",
                                                                                ascending=False).iloc[0]
        ajouter("10.3", "Maillon faible", f"{w['player']}",
                f"{fmt(w['pertes_balle_90'])} pertes · {fmt(w['dribbles_subis_90'])} dribbles subis · "
                f"{fmt(w['aeriens_perdus_90'])} duels aériens perdus / 90")

    ind = pd.DataFrame(lignes)
    ind["ordre"] = ind["id"].apply(lambda s: tuple(int(p) for p in s.split(".")))
    return ind.sort_values("ordre").drop(columns="ordre")


# =====================================================================================
# 10. ÉCRITURE DES FICHIERS DE L'ÉQUIPE ANALYSÉE
# =====================================================================================

def ecrire_fichiers_equipe(m, tab):
    """Écrit toutes les tables utilisées par l'application."""
    v = tab["vue"]
    garder = ["game_id", "date", "adversaire", "lieu", "period", "minute", "temps_s", "ordre", "type", "outcome_type",
              "team", "equipe_analysee", "player_id", "player", "x", "y", "end_x", "end_y", "quals", "is_touch",
              "is_shot", "is_goal", "sequence", "receveur", "etat_score", "event_id", "related_event_id"]
    sauver(v[[c for c in garder if c in v.columns]], "whoscored_evenements.csv")
    sauver(tab["tirs"].drop(columns=[c for c in ["qualifiers", "joueurs_formation", "postes_formation"]
                                     if c in tab["tirs"].columns]), "tirs_whoscored.csv")
    # Un match = une ligne (pour la courbe de forme et le détail match par match)
    pm = tab["points"].copy()
    tp = tab["tirs"]
    g = tp.groupby(["game_id", "camp"])["xg"].sum().unstack(fill_value=0)
    pm["xg_pour"] = pm["game_id"].map(g.get("pour", pd.Series(dtype=float)))
    pm["xg_contre"] = pm["game_id"].map(g.get("contre", pd.Series(dtype=float)))
    pm["possession"] = pm["game_id"].map(tab["poss"])
    pm["field_tilt"] = pm["game_id"].map(tab["tilt"])
    pa = tab["passes_adv"].groupby("game_id").size()
    de = tab["def"].groupby("game_id").size()
    pm["ppda"] = pm["game_id"].map(pa / de)
    pm["couloir_dominant"] = pm["game_id"].map(tab["couloirs"].groupby("game_id")["couloir"]
                                               .agg(lambda s: s.value_counts().idxmax() if len(s) else ""))
    pm["xg_cpa"] = pm["game_id"].map(tp[(tp["camp"] == "pour") & tp["situation"].isin(
        ["Corner", "Coup franc direct", "Autre CPA"])].groupby("game_id")["xg"].sum()).fillna(0)
    if "competition" in v.columns:
        pm["competition"] = pm["game_id"].map(v.drop_duplicates("game_id").set_index("game_id")["competition"])
    sauver(pm, "t1_matchs.csv")
    try:
        sauver(table_postes(pm["game_id"].tolist(), EQUIPE_WHOSCORED), "t1_postes.csv")
    except Exception as erreur:          # les postes officiels sont un plus : l'appli sait s'en passer
        log(f"    ⓘ postes officiels indisponibles : {erreur}")
    sauver(tab["formations"].drop(columns=["joueurs_formation", "postes_formation"]), "t1_formations.csv")
    sauver(tab["titulaires"], "t1_titulaires.csv")
    sauver(tab["relances"][["game_id", "date", "player", "x", "y", "end_x", "end_y", "longueur_m", "type_relance",
                            "couloir_arrivee", "tiers_arrivee", "six_metres", "receveur", "outcome_type"]],
           "t2_relances_gardien.csv")
    sauver(tab["prog"][["game_id", "date", "player", "x", "y", "end_x", "end_y", "couloir", "receveur"]],
           "t2_passes_progressives.csv")
    sauver(tab["construction"][["game_id", "player", "x", "y", "type"]], "t2_construction_touches.csv")
    sauver(pd.DataFrame({"couloir": ORDRE_COULOIRS, "pct": [m.get(f"pct_{c}", np.nan) for c in ORDRE_COULOIRS]}),
           "t3_couloirs.csv")
    sauver(tab["entrees"], "t3_entrees_surface.csv")
    sauver(tab["centres"][["game_id", "date", "player", "x", "y", "end_x", "end_y", "reussi", "cote", "zone_depart",
                           "zone_arrivee", "type_centre", "receveur"]], "t3_centres.csv")
    sauver(tab["cles"][["game_id", "date", "player", "x", "y", "end_x", "end_y", "type_passe", "avant_derniere_joueur",
                        "avant_derniere_x", "avant_derniere_y"]], "t3_passes_cles.csv")
    sauver(tab["transitions"], "t5_transitions.csv")
    sauver(tab["contres_subis"], "t5_contres_subis.csv")
    sauver(tab["recuperations"][["game_id", "date", "type", "player", "x", "y", "suivie_tir"]], "t6_recuperations.csv")
    pa_t = tab["passes_adv"].assign(t=(tab["passes_adv"]["minute"].clip(upper=89) // 15 * 15)).groupby("t").size()
    de_t = tab["def"].assign(t=(tab["def"]["minute"].clip(upper=89) // 15 * 15)).groupby("t").size()
    pt = (pa_t / de_t).rename("ppda").reset_index().rename(columns={"t": "tranche"})
    pt["tranche"] = pt["tranche"].astype(int).astype(str) + "-" + (pt["tranche"].astype(int) + 15).astype(str) + "'"
    sauver(pt, "t6_ppda_tranches.csv")
    sauver(tab["defs"][["game_id", "type", "player", "x", "y"]], "t6_actions_defensives.csv")
    sauver(tab["couloirs_adverses"], "t7_couloirs_adverses.csv")
    sauver(tab["corners"].drop(columns=["quals"], errors="ignore")[
        ["game_id", "date", "player", "cote", "trajectoire", "zone_chute", "pied", "x", "y", "end_x", "end_y",
         "premier_ballon", "premier_ballon_joueur"]], "t8_corners.csv")
    sauver(tab["corners_subis"][["game_id", "date", "adversaire", "cote", "trajectoire", "zone_chute", "x", "y", "end_x",
                                 "end_y", "premier_ballon", "premier_ballon_joueur"]], "t9_corners_subis.csv")
    sauver(tab["joueurs"].sort_values("minutes", ascending=False), "t10_joueurs.csv")


def ecrire_perimetre(nom, ev_p, comparatif, avec_leve):
    """
    Refait TOUS les fichiers de l'équipe sur un sous-ensemble de matchs (ex. « europe ») dans
    000_Extraction_des_donnees/<nom>. Les rangs comparent ces chiffres aux clubs de championnat.
    """
    SORTIE["dossier"] = DOSSIER_DONNEES / nom
    try:
        m, tab = details_equipe(ev_p, None, avec_leve)
        ecrire_fichiers_equipe(m, tab)
        comp = comparatif.copy()
        if "equipe" in comp.columns and EQUIPE_WHOSCORED in set(comp["equipe"]):
            for cle, val_ in m.items():
                if cle in comp.columns and cle != "equipe":
                    comp.loc[comp["equipe"] == EQUIPE_WHOSCORED, cle] = val_
        sauver(construire_indicateurs(m, tab, comp, None), "indicateurs_cles.csv")
        meta = json.loads((DOSSIER_DONNEES / "meta.json").read_text(encoding="utf-8"))
        meta.update({"perimetre": nom, "nb_matchs": int(m["matchs"]),
                     "extrait_le": datetime.now().isoformat(timespec="seconds")})
        (SORTIE["dossier"] / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        SORTIE["dossier"] = DOSSIER_DONNEES


def details_equipe(ev, tirs_us, avec_leve):
    """Métriques + toutes les tables détaillées de l'équipe analysée."""
    m, tab = analyser_equipe(ev, EQUIPE_WHOSCORED, tirs_us, avec_leve, detail=True)
    v = tab["vue"]
    tab["formations"] = table_formations(v)
    tab["titulaires"] = table_titulaires(tab["formations"], v)
    tab["construction"] = table_construction(v)
    tab["cles"] = table_passes_cles(v)
    tab["transitions"] = table_transitions(v, True)
    tab["contres_subis"] = table_transitions(v, False)
    tab["couloirs_adverses"] = table_couloirs(v, False)[["game_id", "player", "team", "x", "y", "couloir"]]
    tab["corners"] = table_corners(v, True)
    tab["joueurs"] = table_joueurs(v, tab["tirs"], tab["prog"], tab["cles"], tab["entrees"], tab["transitions"])
    return m, tab


def classement_understat(matchs):
    """Moyennes Understat par équipe (xG, PPDA…) pour les rangs, quand Understat répond."""
    mm = matchs.copy()
    mm["date"] = pd.to_datetime(mm["date"])
    mm = mm[(mm["date"] < pd.Timestamp(DATE_DU_MATCH)) & mm["home_goals"].notna()]
    parts = []
    for c, a in (("home", "away"), ("away", "home")):
        parts.append(pd.DataFrame({"equipe": mm[f"{c}_team"], "npxg_pour": mm[f"{c}_np_xg"],
                                   "npxg_contre": mm[f"{a}_np_xg"], "ppda": mm[f"{c}_ppda"],
                                   "buts": mm[f"{c}_goals"], "xg": mm[f"{c}_xg"]}))
    t = pd.concat(parts)
    g = t.groupby("equipe").agg(npxg_pour=("npxg_pour", "mean"), npxg_contre=("npxg_contre", "mean"),
                                ppda=("ppda", "mean"), buts=("buts", "sum"), xg=("xg", "sum")).reset_index()
    g["buts_moins_xg"] = g["buts"] - g["xg"]
    return g


# =====================================================================================
# 11. PROGRAMME PRINCIPAL
# =====================================================================================

def main():
    global XG_SOURCE
    debut = time.time()
    declarer_competitions_europe()
    log("=" * 70)
    log(f"Extraction : {EQUIPE_WHOSCORED} (adversaire de {ADVERSAIRE_DU_MATCH}) — match du {DATE_DU_MATCH}")
    log("=" * 70)

    # ---------- 1. Understat (facultatif) ----------
    tirs_us, us_ligue = None, None
    if UTILISER_UNDERSTAT:
        res = executer("Téléchargement Understat (facultatif)", telecharger_understat)
        if res:
            matchs_us, tirs_us = res
            us_ligue = executer("Classement Understat", classement_understat, matchs_us)
            XG_SOURCE = "Understat"
    if XG_SOURCE != "Understat":
        log("  ⓘ xG utilisé : xG MAISON (Understat indisponible ou désactivé)")

    # ---------- 2. WhoScored : matchs de l'équipe ----------
    res = executer("Ouverture de WhoScored et calendrier", ouvrir_whoscored)
    if not res:
        sauver(pd.DataFrame(RAPPORT), "rapport_extraction.csv")
        return
    ws, cal = res
    est_equipe = (cal["home_team"] == EQUIPE_WHOSCORED) | (cal["away_team"] == EQUIPE_WHOSCORED)
    ids_equipe = cal.loc[est_equipe, "game_id"].tolist()
    if not ids_equipe:
        log(f"  ✖ Aucun match trouvé pour '{EQUIPE_WHOSCORED}' : vérifie EQUIPE_WHOSCORED "
            "(orthographe dans whoscored_calendrier_ligue.csv)")
        sauver(pd.DataFrame(RAPPORT), "rapport_extraction.csv")
        return
    log(f"    {len(ids_equipe)} matchs de {EQUIPE_WHOSCORED}")
    brut = executer("Événements des matchs de l'équipe", telecharger_evenements, ws, ids_equipe)
    if brut is None or brut.empty:
        sauver(pd.DataFrame(RAPPORT), "rapport_extraction.csv")
        return
    ev = executer("Préparation des événements", preparer_evenements, brut, cal)
    if ev is not None:
        ev["competition"] = "Liga"
    avec_leve = bool(a_qualif(ev, "Chipped").any())   # le qualificatif « ballon levé » existe-t-il ?

    # ---------- 3. Calculs et fichiers de l'équipe (l'application est utilisable dès ici) ----------
    res = executer("Calculs de l'équipe analysée", details_equipe, ev, tirs_us, avec_leve)
    if not res:
        sauver(pd.DataFrame(RAPPORT), "rapport_extraction.csv")
        return
    m, tab = res
    executer("Écriture des fichiers de l'équipe", ecrire_fichiers_equipe, m, tab)
    comparatif = pd.DataFrame([m])

    def finaliser(comparatif):
        plusieurs = "ligue" in comparatif.columns and comparatif["ligue"].nunique() > 1
        ind = construire_indicateurs(m, tab, comparatif, None if plusieurs else us_ligue)
        sauver(ind, "indicateurs_cles.csv")
        sauver(comparatif, "comparatif_ligue.csv")
        if us_ligue is not None:
            sauver(us_ligue, "classement_ligue_understat.csv")
        meta = {"equipe_analysee": EQUIPE_WHOSCORED, "adversaire_du_match": ADVERSAIRE_DU_MATCH,
                "date_du_match": DATE_DU_MATCH, "ligue": LIGUE, "saison": SAISON,
                "extrait_le": datetime.now().isoformat(timespec="seconds"),
                "nb_matchs": int(m["matchs"]), "nb_equipes_comparees": int(len(comparatif)),
                "xg_source": XG_SOURCE, "hauteur_centre_renseignee": avec_leve,
                "ligues_comparees": sorted(comparatif["ligue"].dropna().unique().tolist())
                if "ligue" in comparatif.columns else [LIGUE]}
        (DOSSIER_DONNEES / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        sauver(pd.DataFrame(RAPPORT), "rapport_extraction.csv")

    executer("Indicateurs (sans comparatif ligue)", finaliser, comparatif)
    log("  ⓘ Les fichiers de l'équipe sont prêts : l'application peut déjà être lancée.")

    # ---------- 4. Comparatif championnat (long la première fois) ----------
    if COMPARAISON_LIGUE:
        autres = [i for i in cal["game_id"].tolist() if i not in ids_equipe]
        log(f"▶ Comparatif {' + '.join(LIGUES_COMPARAISON)} : {len(autres)} autres matchs à lire (déjà en cache = rapide ; "
            f"sinon environ 3 min par match). Ctrl + C pour arrêter : la reprise se fera au prochain lancement.")
        brut_l = executer("Événements des championnats comparés", telecharger_evenements, ws, autres)
        if brut_l is not None and not brut_l.empty:
            ev_l = executer("Préparation des événements de la ligue", preparer_evenements,
                            pd.concat([brut, brut_l], ignore_index=True), cal)
            if ev_l is not None:
                equipes = sorted(set(cal["home_team"]) | set(cal["away_team"]))
                ligue_de = {}
                if "league" in cal.columns:
                    for c in ("home_team", "away_team"):
                        ligue_de.update(dict(zip(cal[c], cal["league"])))
                lignes = []
                for e in equipes:
                    r = executer(f"Métriques — {e}", analyser_equipe, ev_l, e, None, avec_leve)
                    if r:
                        r["ligue"] = ligue_de.get(e, "")
                        lignes.append(r)
                # Toutes les équipes sont calculées avec le MÊME xG (maison) : les rangs restent comparables
                comparatif = pd.DataFrame(lignes)
                executer("Indicateurs (avec comparatif ligue)", finaliser, comparatif)
                executer("Contrôle du modèle xG", valider_xg, ev_l)
                executer("Repère gardiens (zones du but)", gardiens_ligue, ev_l)
                # Tirs pour / contre de NOTRE équipe (blocs « menaces » et « armes » de la synthèse)
                if ADVERSAIRE_DU_MATCH in equipes:
                    def tirs_notre_equipe():
                        tn = tirs_vue(vue_equipe(ev_l, ADVERSAIRE_DU_MATCH))
                        tn["xg"] = tn["xg_maison"]
                        sauver(tn[["game_id", "date", "adversaire", "camp", "period", "minute", "player", "x", "y", "xg",
                                   "but", "zone", "situation", "type_action", "partie_corps"]], "nous_tirs.csv")
                    executer(f"Tirs de {ADVERSAIRE_DU_MATCH}", tirs_notre_equipe)

    # ---------- 5. Coupe d'Europe : fichiers « europe » et « toutes » (l'appli propose le choix) ----------
    if COMPETITIONS_EUROPE and CACHE_SEUL and not (DOSSIER_DONNEES / "whoscored_calendrier_europe.csv").exists():
        log("  ⓘ Europe : pas encore téléchargée (relancer une fois avec CACHE_SEUL = False)")
    elif COMPETITIONS_EUROPE:
        try:                                  # on ferme le Chrome du championnat avant d'en ouvrir un pour l'Europe
            ws._driver.quit()
        except Exception:
            pass
        res_eu = executer("Ouverture de WhoScored (Europe)", ouvrir_europe)
        if res_eu:
            ws_eu, cal_eu = res_eu
            log(f"    {len(cal_eu)} match(s) européen(s) de {EQUIPE_WHOSCORED}")
            brut_eu = executer("Événements des matchs européens", telecharger_evenements, ws_eu,
                               cal_eu["game_id"].tolist()) if len(cal_eu) else None
            if brut_eu is not None and not brut_eu.empty:
                cal_tout = pd.concat([cal[cal["game_id"].isin(ids_equipe)], cal_eu], ignore_index=True)
                ev_tout = executer("Préparation (toutes compétitions)", preparer_evenements,
                                   pd.concat([brut, brut_eu], ignore_index=True), cal_tout)
                if ev_tout is not None:
                    ids_eu = set(cal_eu["game_id"])
                    ev_tout["competition"] = np.where(ev_tout["game_id"].isin(ids_eu), "Europe", "Liga")
                    executer("Fichiers Europe", ecrire_perimetre, "europe", ev_tout[ev_tout["game_id"].isin(ids_eu)],
                             comparatif, avec_leve)
                    executer("Fichiers toutes compétitions", ecrire_perimetre, "toutes", ev_tout, comparatif, avec_leve)

    log("=" * 70)
    erreurs = [r for r in RAPPORT if r["statut"] == "ERREUR"]
    log(f"Terminé en {(time.time() - debut) / 60:.1f} min · xG : {XG_SOURCE} · "
        f"{len(comparatif)} équipe(s) comparée(s) · {len(erreurs)} étape(s) en erreur")
    for r in erreurs:
        log(f"   ✖ {r['etape']} : {r['message']}")
    log("Lance ensuite l'application :  ...python.exe -m streamlit run app.py")


if __name__ == "__main__":
    main()
