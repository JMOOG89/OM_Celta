# -*- coding: utf-8 -*-
"""
=====================================================================================
 APPLICATION STREAMLIT — ANALYSE ADVERSAIRE (Celta Vigo, avant OM – Celta)   (version 3, générique)
=====================================================================================

CE QUE FAIT CE FICHIER
  Lit les fichiers produits par aspiration.py (dossier 000_Extraction_des_donnees) et
  construit le rapport : Synthèse → 10 onglets → Détail match par match.

PRINCIPES DE LECTURE (identiques sur toutes les pages)
  - Chaque graphique a un TITRE COURT (4-5 mots) qui dit ce qu'on va voir.
  - Sous chaque carte, une ligne « → » donne la conclusion à retenir, calculée automatiquement.
  - Cartes du terrain en 9 zones (3 tiers × gauche / axe / droite) :
        VERT = zone la plus utilisée, ROUGE = la moins utilisée.
  - Les chiffres des joueurs sont ramenés à 90 minutes (= un match) pour être comparables.
  - Les « nuages de points » placent chaque joueur (ou chaque club) selon 2 critères :
        en haut à droite = le plus dangereux.

LANCEMENT (après aspiration.py), depuis le dossier Celta_OM :
  & 'C:\\Users\\julie\\AppData\\Local\\Programs\\Python\\Python311\\python.exe' -m streamlit run app.py
"""

# =====================================================================================
# 0. IMPORTS
# =====================================================================================
import json
import re
from io import BytesIO
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import numpy as np
import pandas as pd
import streamlit as st
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle
from mplsoccer import Pitch

# =====================================================================================
# 1. RÉGLAGES ET COULEURS
# =====================================================================================
DOSSIER_DONNEES = Path(__file__).resolve().parent / "000_Extraction_des_donnees"
FICHIER_NOTES = DOSSIER_DONNEES / "notes_analyste.json"   # notes : communes à tous les périmètres

ORANGE, TEAL, VIOLET, MAGENTA, NAVY, GRIS = "#C2410C", "#0E7C70", "#7C6CE0", "#C2417A", "#1F3A5A", "#5B6573"
VERT, ROUGE, TEXTE = "#15803D", "#B91C1C", "#14202E"
FOND_TERRAIN, LIGNES_TERRAIN = "#F3F5F1", "#9AA79A"
CMAP_ZONES = plt.get_cmap("RdYlGn")   # rouge = peu, vert = beaucoup
MINUTES_MIN = 270                      # minutes minimum pour apparaître dans un classement « par 90 min »

STATUTS = {"Point fort": ("#DCFCE7", "#166534"), "Point faible": ("#FEE2E2", "#991B1B"),
           "Dans la moyenne": ("#EEF1F5", "#334155"), "Style": ("#E0E7FF", "#3730A3")}
ORDRE_COULOIRS = ["Couloir G", "Demi-esp. G", "Axe", "Demi-esp. D", "Couloir D"]
BORNES_Y5 = [0, 21.1, 36.8, 63.2, 78.9, 100]            # 5 couloirs (bas → haut du terrain)
BORNES_X3 = [0, 33.3, 66.7, 100]                         # 3 tiers
BORNES_Y3 = [0, 36.8, 63.2, 100]                         # 3 bandes : droite / axe / gauche
SITUATIONS_CPA = ["Corner", "Coup franc direct", "Autre CPA"]

PAGES = [
    ("Synthèse", "Profil", "Ce qu'il faut retenir en 2 minutes"),
    ("1. Identité & système", "Profil", "Dans quel système arrivent-ils, avec qui, et que changent-ils selon le score ?"),
    ("2. Possession & construction", "Avec ballon", "Comment sortent-ils le ballon, par qui, et vers où ?"),
    ("3. Attaques par zones", "Avec ballon", "Par où attaquent-ils et qui amène le danger dans la surface ?"),
    ("4. Occasions & finition", "Avec ballon", "D'où frappent-ils, comment marquent-ils, et qui tire ?"),
    ("5. Transitions", "Avec ballon", "Sont-ils dangereux à la récupération, et qui est impliqué ?"),
    ("6. Pressing & récupération", "Sans ballon", "À quelle hauteur et avec quelle intensité vont-ils nous presser ?"),
    ("7. Bloc défensif", "Sans ballon", "D'où vient le danger quand on les attaque ?"),
    ("8. CPA offensifs", "Coups de pied arrêtés", "Quelle menace sur corners et coups francs, et qui est visé ?"),
    ("9. CPA défensifs", "Coups de pied arrêtés", "Où les adversaires les mettent-ils en difficulté sur CPA ?"),
    ("10. Joueurs clés", "Profil", "Qui faut-il neutraliser, et qui peut-on attaquer ?"),
    ("11. Temps forts (15 min)", "Sans ballon", "Quand créent-ils et quand concèdent-ils, et quelles grosses occasions ?"),
    ("12. Liga vs Europe", "Profil", "Jouent-ils différemment en Europe, et avec quels joueurs ?"),
    ("13. Gardien", "Sans ballon", "Où prend-il ses buts, que sort-il, et comment joue-t-il au pied ?"),
    ("Détail match par match", "Niveau 3", "Tous les chiffres, match par match"),
    ("Liste des indicateurs", "Niveau 3", "Que mesure chaque indicateur, d'où vient-il, et quelle confiance lui accorder ?"),
]
COULEURS_PHASE = {"Profil": ("#EEF1F5", "#334155"), "Avec ballon": ("#ECE9FB", "#4C3DB0"),
                  "Sans ballon": ("#FBE9F1", "#9D2257"), "Coups de pied arrêtés": ("#E3F5F8", "#0E6675"),
                  "Niveau 3": ("#FFF4E0", "#92400E")}

st.set_page_config(page_title="Analyse adversaire", layout="wide", initial_sidebar_state="expanded")
# Les couleurs de texte sont fixées pour rester lisibles même si le navigateur est en mode sombre.
st.markdown(f"""
<style>
.block-container {{padding-top: 3.2rem; padding-bottom: 1rem;}}
.carte {{background:#fff;border:1px solid #E1E4DC;border-radius:10px;padding:10px 14px 6px 14px;color:{TEXTE};}}
.kl {{font-size:12.5px;color:#5B6573;}}
.kv {{font-size:30px;font-weight:700;line-height:1.15;margin:2px 0 2px 0;}}
.pill {{display:inline-block;font-size:11.5px;padding:2px 9px;border-radius:999px;background:#EEF1F5;color:#334155;
       margin:4px 4px 0 0;font-weight:600;}}
.question {{font-size:14px;color:#5B6573;margin:2px 0 10px 0;}}
.titre {{font-size:18px;font-weight:700;margin:18px 0 2px 0;color:{TEXTE};background:#F3F5F1;
         border-left:5px solid {NAVY};padding:5px 10px;}}
.sous {{font-size:12.5px;color:#5B6573;margin:2px 0 6px 0;}}
.lecture {{font-size:14px;color:{TEXTE};background:#FFF7ED;border-left:5px solid {ORANGE};padding:6px 10px;
           margin:4px 0 10px 0;border-radius:0 6px 6px 0;}}
.ar {{display:inline-block;font-size:10.5px;font-weight:800;color:#fff;padding:1px 7px;border-radius:4px;
      margin-right:8px;letter-spacing:0.3px;vertical-align:1px;}}
.cote {{font-size:17px;font-weight:700;color:#fff;padding:6px 12px;margin:20px 0 6px 0;border-radius:6px;}}
.tabh {{width:100%;border-collapse:collapse;color:{TEXTE};margin:2px 0 8px 0;}}
.tabh th {{background:#F3F5F1;font-weight:600;padding:4px 6px;border-bottom:1px solid #D9DDD3;font-size:0.95em;}}
.tabh td {{padding:3px 6px;border-bottom:1px solid #ECEEE8;}}
</style>
""", unsafe_allow_html=True)


# Périmètre des matchs : chaque choix a son dossier de fichiers (créé par aspiration.py)
DOSSIER_BASE = DOSSIER_DONNEES
PERIMETRES = [("Liga", "Liga (championnat)", DOSSIER_BASE), ("Europe", "Ligue Europa", DOSSIER_BASE / "europe"),
              ("Toutes", "Toutes compétitions", DOSSIER_BASE / "toutes")]
PERIM_DISPO = [p_ for p_ in PERIMETRES if (p_[2] / "t1_matchs.csv").exists()]
with st.sidebar:
    st.markdown("**Matchs analysés**")
    if len(PERIM_DISPO) > 1:
        _lib = st.radio("Matchs analysés", [p_[1] for p_ in PERIM_DISPO], key="perimetre", label_visibility="collapsed")
    else:
        _lib = PERIM_DISPO[0][1] if PERIM_DISPO else PERIMETRES[0][1]
        st.caption(f"{_lib} · Europe pas encore extraite (voir l'onglet « Liga vs Europe »)")
PERIMETRE, PERIMETRE_LIB, DOSSIER_DONNEES = next((p_ for p_ in PERIMETRES if p_[1] == _lib), PERIMETRES[0])


# =====================================================================================
# 2. LECTURE DES DONNÉES
# =====================================================================================

@st.cache_data
def lire(chemin, date_fichier=None):
    """
    Lit un CSV produit par aspiration.py (None s'il n'existe pas). date_fichier fait partie de la clé
    du cache : un fichier réécrit par une nouvelle extraction est relu automatiquement.
    """
    chemin = Path(chemin)
    if not chemin.exists():
        return None
    df = pd.read_csv(chemin, sep=";", decimal=",", encoding="utf-8-sig", dtype={"id": str}, low_memory=False)
    for col in df.columns:   # les booléens relus depuis un CSV arrivent en texte
        if df[col].dtype == object and set(df[col].dropna().astype(str).str.lower().unique()) <= {"true", "false"}:
            df[col] = df[col].astype(str).str.lower().eq("true")
    return df


def charger(nom, dossier=None):
    """Lit un fichier du périmètre choisi (à défaut, le fichier commun du dossier principal)."""
    chemin = (dossier or DOSSIER_DONNEES) / nom
    if not chemin.exists() and dossier is None:
        chemin = DOSSIER_BASE / nom
    return lire(str(chemin), chemin.stat().st_mtime if chemin.exists() else None)


def lire_notes():
    return json.loads(FICHIER_NOTES.read_text(encoding="utf-8")) if FICHIER_NOTES.exists() else {}


def sauver_note(cle):
    notes = lire_notes()
    notes[cle] = st.session_state[cle]
    try:
        FICHIER_NOTES.write_text(json.dumps(notes, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass   # en ligne, le disque peut être en lecture seule : la note reste dans la session


if not (DOSSIER_DONNEES / "indicateurs_cles.csv").exists() and not (DOSSIER_BASE / "indicateurs_cles.csv").exists():
    st.error("Aucune donnée trouvée. Lance d'abord **aspiration.py**, puis relance cette application.")
    st.stop()

_meta = DOSSIER_DONNEES / "meta.json" if (DOSSIER_DONNEES / "meta.json").exists() else DOSSIER_BASE / "meta.json"
META = json.loads(_meta.read_text(encoding="utf-8")) if _meta.exists() else {}
EQUIPE = META.get("equipe_analysee", "Équipe")
# Libellés dérivés du nom de l'équipe : « d'Auxerre », « de Nice », « du Havre »… et sigle court
ARTICLES = {"Celta Vigo": "du Celta"}   # cas particuliers
if EQUIPE in ARTICLES:
    DE_EQ = ARTICLES[EQUIPE]
elif EQUIPE.startswith("Le "):
    DE_EQ = "du " + EQUIPE[3:]
elif EQUIPE[:1].upper() in "AEIOUYH":
    DE_EQ = "d'" + EQUIPE
else:
    DE_EQ = "de " + EQUIPE
SIGLES = {"Auxerre": "AJA", "Nice": "OGCN", "Marseille": "OM", "Paris Saint-Germain": "PSG", "Lyon": "OL",
          "Lens": "RCL", "Lille": "LOSC", "Monaco": "ASM", "Rennes": "SRFC", "Strasbourg": "RCSA",
          "Toulouse": "TFC", "Brest": "SB29", "Angers": "SCO", "Le Havre": "HAC", "Lorient": "FCL",
          "Paris FC": "PFC", "Le Mans": "LMFC", "Troyes": "ESTAC", "Celta Vigo": "CELTA"}
# Nom du championnat, lu dans meta.json (L1 par défaut)
NOMS_LIGUES = {"FRA-Ligue 1": ("Ligue 1", "L1"), "ESP-La Liga": ("Liga", "Liga"),
               "ENG-Premier League": ("Premier League", "PL"), "ITA-Serie A": ("Serie A", "Serie A"),
               "GER-Bundesliga": ("Bundesliga", "Bundesliga")}
LIGUE_NOM, LIGUE_COURT = NOMS_LIGUES.get(META.get("ligue", ""), ("Ligue 1", "L1"))
_ligues = META.get("ligues_comparees") or []
if len(_ligues) > 1:   # comparatif sur plusieurs championnats (ex. Liga + Ligue 1)
    LIGUE_NOM = " + ".join(NOMS_LIGUES.get(l, (l, l))[0] for l in _ligues)
    LIGUE_COURT = "+".join(NOMS_LIGUES.get(l, (l, l))[1] for l in _ligues)
SIGLE = SIGLES.get(EQUIPE, EQUIPE[:3].upper())
NB_MATCHS = max(int(META.get("nb_matchs", META.get("nb_matchs_whoscored", 1)) or 1), 1)
IND = charger("indicateurs_cles.csv").set_index("id")
CMP = charger("comparatif_ligue.csv")
if CMP is not None and "ppda" in CMP.columns:
    # Sécurité : une équipe mal reconnue dans les données (PPDA absurde) fausserait les moyennes
    CMP = CMP[CMP["ppda"].between(1, 60)].reset_index(drop=True)
NB_EQUIPES = len(CMP) if CMP is not None else 1
EV = charger("whoscored_evenements.csv")
EV["quals"] = EV["quals"].fillna("").astype(str)
NOUS = EV[EV["equipe_analysee"]]                       # nos actions (équipe analysée)
EUX = EV[~EV["equipe_analysee"]]                       # actions de leurs adversaires
TIRS = charger("tirs_whoscored.csv")
TIRS_POUR, TIRS_CONTRE = TIRS[TIRS["camp"] == "pour"], TIRS[TIRS["camp"] == "contre"]
J = charger("t10_joueurs.csv")
MINUTES = J.groupby("player")["minutes"].sum()


# =====================================================================================
# 3. PETITS OUTILS
# =====================================================================================

def fmt(n, d=1):
    if n is None or pd.isna(n):
        return "–"
    return f"{n:.{d}f}".replace(".", ",")


def nom_court(nom):
    """« Kévin Danois » → « K. Danois » (évite les chevauchements sur le terrain)."""
    morceaux = str(nom).split()
    return str(nom) if len(morceaux) < 2 else f"{morceaux[0][0]}. {' '.join(morceaux[1:])}"


def par_90(serie):
    """Ramène un total par joueur à 90 minutes ; on écarte les joueurs ayant trop peu joué."""
    m = MINUTES.reindex(serie.index)
    return (serie / m * 90)[m >= MINUTES_MIN]


def bande(y):
    """Bande du terrain vue par l'équipe qui attaque : G (y haut), Axe, D (y bas)."""
    y = np.asarray(y, dtype=float)
    return np.where(y >= 63.2, "G", np.where(y < 36.8, "D", "Axe"))


def a_qualif(df, nom):
    return df["quals"].str.contains(rf"(?:^|\|){nom}(?:\||$)", regex=True)


def distance_but(x, y):
    """Distance au but adverse en mètres (terrain 105 × 68)."""
    return np.sqrt(((100 - x) * 1.05) ** 2 + ((50 - y) * 0.68) ** 2)


FIABILITE = {"ok": ("#16A34A", "Fiable : compté directement dans les données Opta (WhoScored)"),
             "approx": ("#F59E0B", "Estimé : xG du modèle maison ou donnée déduite ; bonne idée, à vérifier en vidéo"),
             "doute": ("#DC2626", "À confirmer : donnée d'entrée incertaine")}


def point_fiab(niveau, taille=12):
    """Rond de couleur : vert = fiable, orange = approximatif, rouge = à confirmer (info-bulle au survol)."""
    if niveau not in FIABILITE:
        return ""
    c, t = FIABILITE[niveau]
    return (f'<span title="{t}" style="display:inline-block;width:{taille}px;height:{taille}px;border-radius:50%;'
            f'background:{c};margin-right:7px;vertical-align:middle;border:1.5px solid #fff;'
            f'box-shadow:0 0 0 1px {c}"></span>')


def titre(texte, sous_titre="", fiab=None):
    """Titre court au-dessus d'un graphique, précédé du rond de fiabilité (+ ligne d'explication facultative)."""
    ETAT["graphique"] = re.sub(r"<[^>]+>", "", str(texte))
    if ETAT.get("colonne") is not None:      # côte à côte : titre sur 1 ligne, sous-titre sur 2 lignes fixes
        st.markdown(f'<div class="titre" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis" '
                    f'title="{re.sub(r"<[^>]+>", "", str(texte))}">{point_fiab(fiab)}{texte}</div>'
                    f'<div class="sous" style="height:38px;overflow:hidden">{sous_titre}</div>', unsafe_allow_html=True)
        return
    st.markdown(f'<div class="titre">{point_fiab(fiab)}{texte}</div>'
                + (f'<div class="sous">{sous_titre}</div>' if sous_titre else ""), unsafe_allow_html=True)


COULEURS_SECTION = {"Profil": "#334155", "Avec ballon": "#4C3DB0", "Sans ballon": "#9D2257", "CPA": "#0E6675",
                    "Détail": "#92400E"}


COUL_BANDEAU = "#1E3A5F"     # tous les bandeaux sous le Résumé (doré) : même bleu nuit, sur toutes les pages


def section(texte, phase="Profil", sous=""):
    """Bandeau qui ouvre une partie de page (même couleur partout ; le Résumé, lui, est doré)."""
    c = COUL_BANDEAU if ETAT.get("page") is not None else COULEURS_SECTION.get(phase, phase)
    st.markdown(f'<div class="cote" style="background:{c}">{texte}'
                + (f'<span style="font-weight:400;font-size:13px;opacity:0.85"> · {sous}</span>' if sous else "")
                + '</div>', unsafe_allow_html=True)


def _format(v, f):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    if callable(f):
        return f(v)
    if f is None:
        return str(v) if not isinstance(v, (float, np.floating)) else fmt(v, 1)
    if "{" in f:
        return f.format(v).replace(".", ",")
    try:
        return (f % v).replace(".", ",")
    except TypeError:
        return str(v)


def table_html(df, formats=None, barre=None, degrade=None, couleur_barre=ORANGE, index=False, police=12.5):
    """
    Tableau HTML visible EN ENTIER (pas de défilement) : colonnes qui passent à la ligne si besoin.
    barre = colonne affichée en barre ; degrade = {colonne: (cmap, vmin, vmax)} pour colorer des cases.
    """
    d = df.reset_index() if index else df
    formats, degrade = formats or {}, degrade or {}
    vmax_barre = float(pd.to_numeric(d[barre], errors="coerce").max() or 1) if barre else 1
    tete = "".join(f'<th style="text-align:{"left" if k == 0 else "right"}">{c}</th>' for k, c in enumerate(d.columns))
    lignes = []
    for _, r in d.iterrows():
        cells = []
        for k, c in enumerate(d.columns):
            v = r[c]
            txt = _format(v, formats.get(c))
            style = f'text-align:{"left" if k == 0 else "right"}'
            if c == barre and pd.notna(v):
                w = max(0, float(v)) / vmax_barre * 100 if vmax_barre else 0
                txt = (f'<div style="display:flex;align-items:center;justify-content:flex-end;gap:6px">'
                       f'<div style="width:70px;background:#EEF0EA;border-radius:3px;height:9px">'
                       f'<div style="width:{w:.0f}%;background:{couleur_barre};height:9px;border-radius:3px"></div></div>'
                       f'<b>{txt}</b></div>')
            elif c in degrade and pd.notna(v) and isinstance(v, (int, float, np.number)):
                cmap, vmin, vmax = degrade[c]
                col = pd.to_numeric(d[c], errors="coerce")
                vmin = col.min() if vmin is None else vmin
                vmax = col.max() if vmax is None else vmax
                t_ = 0 if vmax == vmin else (float(v) - vmin) / (vmax - vmin)
                rgba = plt.get_cmap(cmap)(0.08 + 0.85 * min(max(t_, 0), 1))
                fond = "#%02x%02x%02x" % tuple(int(255 * x) for x in rgba[:3])
                lum = 0.299 * rgba[0] + 0.587 * rgba[1] + 0.114 * rgba[2]
                style += f";background:{fond};color:{'#fff' if lum < 0.55 else TEXTE}"
            cells.append(f'<td style="{style}">{txt}</td>')
        lignes.append("<tr>" + "".join(cells) + "</tr>")
    st.markdown(f'<table class="tabh" style="font-size:{police}px"><thead><tr>{tete}</tr></thead>'
                f'<tbody>{"".join(lignes)}</tbody></table>', unsafe_allow_html=True)


# Ton d'une information, du point de vue du staff : rouge = danger à neutraliser, vert = faille à exploiter,
# bleu = à savoir (style, habitude). Même code couleur dans le résumé, les « à retenir » et la synthèse.
TONS = {"menace": ("#B91C1C", "#FEF2F2", "À NEUTRALISER"), "faille": ("#15803D", "#F0FDF4", "À EXPLOITER"),
        "info": ("#1F3A5A", "#EFF4FA", "À SAVOIR")}
ETAT = {"graphique": "", "resume": [], "haut": None, "ids": None, "page": None, "differe": None, "colonne": None}


def en_gras(texte, couleur):
    """**texte** → gras de la couleur du ton ; décimales à la française (4.6 → 4,6)."""
    texte = re.sub(r"(\d)\.(\d)", r"\1,\2", str(texte))
    return re.sub(r"\*\*(.+?)\*\*", rf'<b style="color:{couleur}">\1</b>', str(texte))


COUL_RETENIR, FOND_RETENIR = "#0369A1", "#F0F9FF"   # « À retenir » d'un graphique : même couleur partout


def lecture(texte, ton="info", resume=None):
    """
    Ligne « À RETENIR » sous un graphique (**texte** = gras). Toujours la même couleur (bleu ciel foncé) :
    c'est une information de détail, différente du Résumé (cadre doré) en haut de page.
    """
    ETAT["resume"].append({"theme": resume, "texte": texte, "ton": ton, "graphique": ETAT["graphique"],
                           "prioritaire": resume is not None})
    if ETAT.get("differe") is not None:
        ETAT["differe"].append((texte,))
        return
    _lecture(texte)


def _lecture(texte):
    c, fond = COUL_RETENIR, FOND_RETENIR
    st.markdown(f'<div class="lecture" style="border-left-color:{c};background:{fond}">'
                f'<span class="ar" style="background:{c}">À RETENIR</span>{en_gras(texte, c)}</div>',
                unsafe_allow_html=True)


def retenir(titre_, items, couleur=None):
    """Encadré « À retenir » d'une sous-partie (ex. un côté) : 2-3 puces courtes, chacune avec son ton."""
    couleur = COUL_RETENIR      # même bleu que les « À retenir » des graphiques
    puces = "".join(f'<div style="margin:3px 0">• {en_gras(txt, couleur)}</div>' for ton, txt in items if txt)
    st.markdown(f'<div style="border:2px solid {couleur};border-radius:8px;padding:6px 12px;margin:0 0 10px 0;'
                f'background:{FOND_RETENIR};color:{TEXTE};font-size:14px"><div style="font-size:12px;font-weight:800;'
                f'color:{couleur};margin-bottom:2px">À RETENIR · {titre_}</div>{puces}</div>', unsafe_allow_html=True)


def bloc(titre_, fonction, sous_titre="", fiab="ok"):
    """Titre (avec rond de fiabilité) + visuel ; si les données manquent, un message remplace le visuel."""
    titre(titre_, sous_titre, fiab)
    try:
        fonction()
    except Exception as erreur:
        st.info(f"Visuel indisponible : {erreur}")


class Colonne:
    """Une colonne d'un groupe côte à côte : ses « À retenir » et son 1er graphique sont mis de côté."""
    def __init__(self, groupe, k, col):
        self.groupe, self.k, self.col = groupe, k, col

    def __enter__(self):
        self.col.__enter__()
        self.avant = (ETAT.get("differe"), ETAT.get("colonne"))
        ETAT["differe"], ETAT["colonne"] = self.groupe.lectures[self.k], self
        return self

    def __exit__(self, *exc):
        sortie = self.col.__exit__(*exc)
        ETAT["differe"], ETAT["colonne"] = self.avant
        self.groupe.fin(self.k)
        return sortie


class Groupe:
    """
    Colonnes côte à côte harmonisées : même largeur, 1er graphique de chaque colonne à la même hauteur
    (marges blanches ajoutées au plus haut), et « À retenir » réunis sur une même ligne en dessous.
    """
    def __init__(self, n, ratios=None):
        self.cols = [Colonne(self, k, c) for k, c in enumerate(st.columns(ratios or [1] * n, gap="medium"))]
        self.lectures = [[] for _ in range(n)]
        self.images = [None] * n
        self.ratios = ratios or [1] * n
        self.sorties = set()

    def __iter__(self):
        return iter(self.cols)

    def fin(self, k):
        self.sorties.add(k)
        if len(self.sorties) < len(self.cols):
            return
        imgs = [i for i in self.images if i is not None]
        if len(imgs) == 1:                     # un seul graphique dans la rangée : affiché tel quel
            ph, w, h, png, largeur = imgs[0]
            ph.image(png, width=largeur or "stretch")
        elif imgs:
            from PIL import Image
            # même hauteur à largeur égale : on prend le graphique le plus haut (plafonné à 0,85 × largeur) ;
            # les plus bas reçoivent une marge blanche, les plus hauts des marges sur les côtés
            rs = [i[2] / i[1] for i in imgs]
            cible = max(rs) if min(rs) >= 0.85 else min(0.85, max(rs))   # demi-terrains entre eux : pas réduits
            for k_, im in enumerate(self.images):
                if im is None:
                    continue
                ph, w, h, png, _ = im
                cible_k = cible * max(self.ratios) / self.ratios[k_]     # colonne plus étroite → un peu plus haute
                pil = Image.open(BytesIO(png)).convert("RGB")
                if h / w > cible_k:          # trop haut : marges blanches sur les côtés
                    W, H = int(round(h / cible_k)), h
                    fond = Image.new("RGB", (W, H), "white")
                    fond.paste(pil, ((W - w) // 2, 0))
                else:                        # trop bas : marge blanche en dessous
                    W, H = w, int(round(w * cible_k))
                    fond = Image.new("RGB", (W, H), "white")
                    fond.paste(pil, (0, (H - h) // 2))
                tampon = BytesIO()
                fond.save(tampon, format="PNG")
                ph.image(tampon.getvalue(), width="stretch")
        if any(self.lectures):
            for col, lst in zip(st.columns(self.ratios, gap="medium"), self.lectures):
                with col:
                    for args in lst:
                        _lecture(*args)


def colonnes(spec, ratios=None):
    """Remplace st.columns pour des graphiques côte à côte (spec = nombre ou liste de largeurs, ignorée :
    les colonnes ont la même largeur, sauf ratios imposés pour un tableau large)."""
    n = spec if isinstance(spec, int) else len(spec)
    return Groupe(n, ratios)


def afficher(fig, largeur=None):
    """Affiche un graphique ; largeur (pixels) = taille fixe, plus petite que la colonne."""
    col = ETAT.get("colonne")
    if col is not None and col.groupe.images[col.k] is None:
        # 1er graphique d'une colonne côte à côte : affiché à la fin, à la même hauteur que ses voisins
        tampon = BytesIO()
        fig.savefig(tampon, format="png", dpi=160, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        from PIL import Image
        w, h = Image.open(BytesIO(tampon.getvalue())).size
        col.groupe.images[col.k] = (st.empty(), w, h, tampon.getvalue(), largeur)
        return
    if largeur:
        tampon = BytesIO()
        fig.savefig(tampon, format="png", dpi=160, bbox_inches="tight", facecolor="white")
        st.image(tampon, width=largeur)
    else:
        st.pyplot(fig)
    plt.close(fig)


def terrain(demi=False, taille=None):
    """Terrain horizontal (repère Opta 0-100, attaque vers la droite)."""
    p = Pitch(pitch_type="opta", half=demi, pitch_color=FOND_TERRAIN, line_color=LIGNES_TERRAIN, linewidth=1,
              line_zorder=3, pad_bottom=6 if not demi else 2, pad_left=6 if not demi else 2)
    fig, ax = p.draw(figsize=taille or ((6, 5.6) if demi else (8, 5.4)))
    fig.set_facecolor("white")
    return p, fig, ax


def graphique(taille=(6, 3.6)):
    fig, ax = plt.subplots(figsize=taille)
    for c in ("top", "right"):
        ax.spines[c].set_visible(False)
    ax.tick_params(colors=GRIS, labelsize=9)
    return fig, ax


def texte_blanc(ax, x, y, s, **kw):
    ax.text(x, y, s, path_effects=[pe.withStroke(linewidth=3, foreground="white")], **kw)


def tableau(df, col_barre, format_barre="%.1f", autres=None, n=8):
    """
    Tableau de joueurs lisible : 1 colonne en barres (le classement) + colonnes qui expliquent
    POURQUOI le joueur est classé là. 'autres' = {colonne: format}.
    """
    d = df.sort_values(col_barre, ascending=False).head(n).reset_index(drop=True)
    # Ordre des colonnes : nom du joueur, puis la colonne en barres, puis les explications
    premiere = [c for c in d.columns if c != col_barre][:1]
    d = d[premiere + [col_barre] + [c for c in d.columns if c not in premiere + [col_barre]]]
    formats = {col_barre: format_barre}
    formats.update(autres or {})
    table_html(d, formats, barre=col_barre)


def barres_h(serie, couleur=NAVY, unite="", taille=(6, 2.6), n=6, d=0, largeur=None):
    """Barres horizontales triées, avec la valeur écrite au bout."""
    s = serie.dropna().sort_values(ascending=False).head(n)[::-1]
    fig, ax = graphique((taille[0], max(1.4, 0.45 * len(s) + 0.5)))
    ax.barh([str(i) for i in s.index], s.values, color=couleur)
    for i, v in enumerate(s.values):
        ax.text(v, i, f" {fmt(v, d)}{unite}", va="center", fontsize=10, fontweight="bold", color=TEXTE)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", labelsize=10)
    afficher(fig, largeur)


# =====================================================================================
# 4. CARTES DU TERRAIN SIMPLIFIÉES
# =====================================================================================

ZONES_TIERS = {"aja": ["leur tiers défensif", "le milieu de terrain", "le dernier tiers"],
               "adv": [f"le camp adverse (loin du but {DE_EQ})", "le milieu de terrain", f"le tiers défensif {DE_EQ}"]}
ZONES_BANDES = {"aja": {"G": "côté gauche", "Axe": "axe", "D": "côté droit"},
                "adv": {"G": f"côté droit {DE_EQ}", "Axe": "axe", "D": f"côté gauche {DE_EQ}"}}


def carte_9(x, y, poids=None, vue="aja", ligne_x=None, legende_ligne="", unite_poids=None, dessus=None):
    """
    Terrain découpé en 9 grandes zones (3 tiers × gauche / axe / droite).
    Chaque zone affiche sa part (%) en gros et le nombre (ou les xG) en petit ; vert = la plus forte.
    vue = "aja"  → l'équipe analysée attaque vers la droite ;
    vue = "adv"  → l'adversaire attaque vers la droite, vers le but de l'équipe analysée.
    Renvoie la description de la zone la plus forte et sa part, pour la ligne « → ».
    """
    x = pd.Series(np.asarray(x, dtype=float))
    y = pd.Series(np.asarray(y, dtype=float))
    w = pd.Series(np.ones(len(x)) if poids is None else np.asarray(poids, dtype=float))
    ok = x.notna() & y.notna()
    x, y, w = x[ok], y[ok], w[ok]
    total = w.sum()
    p, fig, ax = terrain(taille=(8, 5.2))
    cases = []
    for i in range(3):
        for j, b in enumerate(["D", "Axe", "G"]):
            x0, x1, y0, y1 = BORNES_X3[i], BORNES_X3[i + 1], BORNES_Y3[j], BORNES_Y3[j + 1]
            dedans = (x >= x0) & (x < x1 + (0.01 if i == 2 else 0)) & (y >= y0) & (y < y1 + (0.01 if j == 2 else 0))
            cases.append((i, b, x0, y0, x1 - x0, y1 - y0, w[dedans].sum()))
    vals = np.array([c[-1] for c in cases])
    norme = Normalize(vmin=vals.min() if len(vals) else 0, vmax=max(vals.max() if len(vals) else 1, 1e-9))
    for i, b, x0, y0, lw, lh, v in cases:
        ax.add_patch(Rectangle((x0, y0), lw, lh, facecolor=CMAP_ZONES(norme(v)), alpha=0.72, edgecolor="white",
                               lw=2.5, zorder=1))
        pct = v / total * 100 if total else 0
        texte_blanc(ax, x0 + lw / 2, y0 + lh / 2 + 4, f"{pct:.0f} %", ha="center", va="center", fontsize=17,
                    fontweight="bold", color=TEXTE, zorder=4)
        petit = f"xG {fmt(v, 1)}" if unite_poids == "xG" else f"({int(round(v))})"
        texte_blanc(ax, x0 + lw / 2, y0 + lh / 2 - 6, petit, ha="center", va="center", fontsize=11, color=TEXTE,
                    zorder=4)
    # Repères : tiers en bas, bandes à gauche, buts aux extrémités
    for i, nom in enumerate(["1er tiers", "2e tiers", "Dernier tiers"]):
        ax.text((BORNES_X3[i] + BORNES_X3[i + 1]) / 2, -3, nom, ha="center", va="top", fontsize=9, color=GRIS)
    noms_bandes = ({"G": "Gauche", "Axe": "Axe", "D": "Droite"} if vue == "aja"
                   else {"G": f"Droite {SIGLE}", "Axe": "Axe", "D": f"Gauche {SIGLE}"})
    for j, b in enumerate(["D", "Axe", "G"]):
        ax.text(-2, (BORNES_Y3[j] + BORNES_Y3[j + 1]) / 2, noms_bandes[b], ha="right", va="center", fontsize=9,
                color=GRIS, rotation=90)
    gauche, droite = (f"But {DE_EQ}", "But adverse →") if vue == "aja" else ("Camp adverse", f"But {DE_EQ} →")
    ax.text(0, 101.5, gauche, ha="left", va="bottom", fontsize=9, color=GRIS)
    ax.text(100, 101.5, droite, ha="right", va="bottom", fontsize=9, fontweight="bold", color=TEXTE)
    if ligne_x is not None and pd.notna(ligne_x):
        ax.axvline(ligne_x, color=TEXTE, lw=2, ls="--", zorder=5)
        texte_blanc(ax, ligne_x + 1, 3, legende_ligne, fontsize=9, va="bottom", color=TEXTE, zorder=5)
    if dessus is not None:
        dessus(ax)
    afficher(fig)
    if not total:
        return "aucune donnée", 0
    i, b, *_, v = max(cases, key=lambda c: c[-1])
    return f"{ZONES_TIERS[vue][i]}, {ZONES_BANDES[vue][b]}", v / total * 100


def parts_bandes(y, poids=None):
    """Part (%) de gauche / axe / droite."""
    s = pd.Series(np.ones(len(y)) if poids is None else np.asarray(poids, dtype=float), index=range(len(y)))
    b = pd.Series(bande(y))
    r = s.groupby(b).sum()
    return (r / r.sum() * 100).reindex(["G", "Axe", "D"]).fillna(0)


def phrase_bandes(parts, quoi):
    """Phrase du type « 38 % côté gauche, 28 % dans l'axe, 34 % côté droit »."""
    top = parts.idxmax()
    nom = {"G": "côté gauche", "Axe": "dans l'axe", "D": "côté droit"}
    return (f"{quoi} : {parts['G']:.0f} % côté gauche · {parts['Axe']:.0f} % dans l'axe · {parts['D']:.0f} % côté droit "
            f"— dominante **{nom[top]}**.")


def carte_couloirs(pct, moyennes=None, etiquettes=None):
    """Les 5 couloirs colorés rouge → vert selon leur part (%), avec la moyenne de la ligue si disponible."""
    p, fig, ax = terrain(taille=(8, 5))
    vals = [pct.get(c, 0) for c in ORDRE_COULOIRS[::-1]]
    norme = Normalize(vmin=min(vals), vmax=max(max(vals), 1e-9))
    for (y0, y1), nom, v in zip(zip(BORNES_Y5[:-1], BORNES_Y5[1:]), ORDRE_COULOIRS[::-1], vals):
        ax.add_patch(Rectangle((0, y0), 100, y1 - y0, facecolor=CMAP_ZONES(norme(v)), alpha=0.75, edgecolor="white",
                               lw=2, zorder=1))
        lib = (etiquettes or {}).get(nom, nom)
        txt = f"{lib} : {v:.0f} %" + (f"   ({LIGUE_COURT} : {moyennes[nom]:.0f} %)" if moyennes and nom in moyennes else "")
        texte_blanc(ax, 50, (y0 + y1) / 2, txt, ha="center", va="center", fontsize=12, fontweight="bold",
                    color=TEXTE, zorder=4)
    afficher(fig)


def ecarter(points, largeur=18.0, hauteur=11.0, iterations=400, y_min=10.0, x_min=3.0, x_max=97.0):
    """
    Écarte des points trop proches pour que les noms et les stats ne se chevauchent pas.
    Chaque joueur occupe une « étiquette » d'environ largeur × hauteur mètres ; tant que deux
    étiquettes se recouvrent, on les pousse dans la direction où le recouvrement est le plus faible.
    Renvoie les nouvelles positions (repère 0-100) ; un trait relie ensuite au vrai point.
    """
    pts = np.array(points, dtype=float).reshape(-1, 2)
    if len(pts) < 2:
        return pts
    echelle = np.array([1.05, 0.68])
    q = pts * echelle
    for _ in range(iterations):
        bouge = False
        for i in range(len(q)):
            for j in range(i + 1, len(q)):
                dx, dy = q[j] - q[i]
                rx, ry = largeur - abs(dx), hauteur - abs(dy)
                if rx > 0 and ry > 0:
                    if rx / largeur < ry / hauteur:
                        s_ = np.sign(dx) or 1.0
                        q[i, 0] -= s_ * rx / 2 * 1.02
                        q[j, 0] += s_ * rx / 2 * 1.02
                    else:
                        s_ = np.sign(dy) or 1.0
                        q[i, 1] -= s_ * ry / 2 * 1.02
                        q[j, 1] += s_ * ry / 2 * 1.02
                    bouge = True
        q[:, 0] = q[:, 0].clip(x_min * 1.05, x_max * 1.05)
        q[:, 1] = q[:, 1].clip(y_min * 0.68, 96 * 0.68)
        if not bouge:
            break
    return q / echelle


def joueurs_sur_terrain(ax, df, x, y, taille, etiquette, n_top=3, couleurs_top=None, couleur_autres="#9CA3AF",
                        largeur=18.0, hauteur=11.0, centre=None, police=9):
    """
    Place chaque joueur sur le terrain (position moyenne), rond proportionnel à « taille », avec son
    nom et sa stat. Les n_top premiers (dans l'ordre du tableau) sont colorés et en gras.
    centre=(x, y) : trace une flèche depuis ce point (ex. le gardien) vers chaque joueur.
    """
    couleurs_top = couleurs_top or [ORANGE, "#EA580C", "#F59E0B"]
    vrais = df[[x, y]].to_numpy(dtype=float)
    places = ecarter(vrais, largeur, hauteur)
    tmax = max(df[taille].max(), 1e-9)
    for k, ((nom, r), (px, py), (vx, vy)) in enumerate(zip(df.iterrows(), places, vrais)):
        top = k < n_top
        coul = couleurs_top[min(k, len(couleurs_top) - 1)] if top else couleur_autres
        if centre is not None:
            ax.annotate("", xy=(px, py), xytext=centre, zorder=3,
                        arrowprops=dict(arrowstyle="-|>", color=coul, lw=0.8 + 3.5 * r[taille] / tmax,
                                        alpha=0.6 if top else 0.3, shrinkA=10, shrinkB=13))
        elif abs(px - vx) + abs(py - vy) > 1:
            ax.plot([vx, px], [vy, py], color=coul, lw=0.8, alpha=0.6, zorder=3)
            ax.scatter([vx], [vy], s=12, color=coul, zorder=3)
        ax.scatter(px, py, s=180 + 900 * r[taille] / tmax, color=coul, edgecolors="white", lw=2, zorder=5,
                   alpha=1 if top else 0.85)
        texte_blanc(ax, px, py - 5.5, nom_court(nom), ha="center", va="top", fontsize=police + (1 if top else 0),
                    fontweight="bold" if top else "normal", color=TEXTE, zorder=6)
        texte_blanc(ax, px, py - 10, etiquette(r), ha="center", va="top", fontsize=police - 1,
                    color=coul if top else GRIS, fontweight="bold" if top else "normal", zorder=6)
    return places


VIOLET_ENTRANT = "#7C3AED"
COULEURS_ROLE = {"Gardien": "#64748B", "Défense": "#1F3A5A", "Milieu": "#0E7C70", "Attaque": "#C2410C",
                 "Entrant": VIOLET_ENTRANT, "Autre": "#9CA3AF"}
PASTEL_ROLE = {"Gardien": "#CBD5E1", "Défense": "#BFD0E3", "Milieu": "#B7E0DA", "Attaque": "#F6C9AE",
               "Entrant": "#DDD0FB", "Autre": "#E5E7EB"}


def lignes_systeme(systeme):
    """« 3-4-2-1 » → [3, 4, 2, 1] (nombre de joueurs par ligne, hors gardien)."""
    try:
        return [int(n) for n in str(systeme).split("-")]
    except ValueError:
        return [4, 4, 2]


def entrees_en_jeu():
    """
    Une ligne par entrée en jeu de l'équipe, avec le joueur qu'il remplace : Opta relie l'entrée à la sortie
    (RelatedEventId) ; à défaut, on prend la sortie notée juste avant.
    """
    e = NOUS.sort_values(["game_id", "ordre"])
    on = e[e["type"] == "SubstitutionOn"].copy()
    off = e[e["type"] == "SubstitutionOff"]
    if {"event_id", "related_event_id"} <= set(NOUS.columns):
        lien = off[["game_id", "event_id", "player"]].rename(columns={"event_id": "related_event_id", "player": "sortant"})
        on = on.merge(lien.dropna(subset=["related_event_id"]), on=["game_id", "related_event_id"], how="left")
    else:                       # ancien fichier sans identifiants Opta : on se contente de l'ordre des événements
        on["sortant"] = np.nan
    ordre = off[["game_id", "ordre", "player"]].rename(columns={"player": "sortant_ordre"})
    ordre["ordre"] = ordre["ordre"] + 1
    on = on.merge(ordre, on=["game_id", "ordre"], how="left")
    on["sortant"] = on["sortant"].fillna(on["sortant_ordre"])
    return on.drop(columns="sortant_ordre")


def case_vers_terrain(profondeur, largeur):
    """Case du schéma Opta (profondeur 0-10, largeur 0-10, 10 = côté gauche) → repère du terrain 0-100."""
    return 7 + float(profondeur) * 9.3, 12 + float(largeur) * 8.0


def ligne_de(profondeur):
    p_ = float(profondeur)
    return "Gardien" if p_ < 1 else ("Défense" if p_ < 4 else ("Milieu" if p_ < 7 else "Attaque"))


def postes_officiels(principal, onze, tit):
    """
    Postes OFFICIELS Opta (t1_postes.csv) : chaque titulaire du XI type à la case du schéma qu'il occupe le plus
    (en minutes) dans le système principal ; chaque autre joueur à SA case la plus jouée, reliée au joueur
    du XI qui tient cette case. None si le fichier n'existe pas (ancienne extraction).
    """
    postes = charger("t1_postes.csv")
    if postes is None or postes.empty:
        return None
    pp = postes.dropna(subset=["player", "profondeur", "largeur"]).copy()
    pp["case"] = list(zip(pp["profondeur"].astype(float), pp["largeur"].astype(float)))
    base_ = pp[pp["systeme"] == principal] if (pp["systeme"] == principal).any() else pp
    temps = base_.groupby(["player", "case"])["minutes"].sum()
    temps_tout = pp.groupby(["player", "case"])["minutes"].sum()
    # XI type = pour chacune des 11 cases du système, le joueur le plus souvent TITULAIRE à cette case
    #           (+ un bonus pour le nombre total de titularisations ; à égalité : le plus de minutes)
    tit_ = base_[base_["titulaire"].astype(str).str.lower().eq("true")].groupby(["game_id", "player"]).head(1)
    departs = tit_.groupby(["case", "player"]).size().rename("departs")
    minutes_ = base_.groupby(["case", "player"])["minutes"].sum().rename("minutes")
    par_case = pd.concat([departs, minutes_], axis=1).fillna(0)
    total = tit_.groupby("player").size()
    # un titulaire régulier qui change de côté (ex. ailier gauche OU droit) garde sa place dans le XI
    par_case["score"] = par_case["departs"] + 0.5 * total.reindex(par_case.index.get_level_values(1)).fillna(0).values
    par_case = par_case.sort_values(["score", "minutes"], ascending=False)
    cases_sys = tit_["case"].value_counts().index[:11]
    cases_xi, pris = {}, set()
    for (case, nom) in par_case.index:
        if case in cases_sys and case not in cases_xi.values() and nom not in pris:
            cases_xi[nom] = case
            pris.add(nom)
    if len(cases_xi) < 11:
        return None
    profs = sorted({c[0] for n_, c in cases_xi.items() if c[0] >= 1})
    rows = []
    for nom, (pr, la) in cases_xi.items():
        x, y = case_vers_terrain(pr, la)
        rows.append({"player": nom, "x": x, "y": y, "ligne": -1 if pr < 1 else profs.index(pr), "role": ligne_de(pr)})
    xi = pd.DataFrame(rows).set_index("player")
    autres = {}
    for nom in temps_tout.index.get_level_values(0).unique():
        if nom in cases_xi:
            continue
        t_ = (temps.loc[nom] if nom in temps.index.get_level_values(0) else temps_tout.loc[nom]).sort_values(ascending=False)
        pr, la = t_.index[0]
        titulaire_case = [n_ for n_, c in cases_xi.items() if c == (pr, la)]
        if titulaire_case:
            occupant = titulaire_case[0]
        else:
            occupant = min(cases_xi, key=lambda n_: (cases_xi[n_][0] - pr) ** 2 + ((cases_xi[n_][1] - la) * 0.7) ** 2)
        x, y = case_vers_terrain(pr, la)
        autres[nom] = (x, y, ligne_de(pr), occupant)
    return xi, autres


@st.cache_data
def schema_xi(cle_donnees):
    """
    Position de chaque joueur sur un schéma fixe, LE MÊME sur toutes les cartes du rapport :
      - le XI type du système principal, rangé par lignes (comme dans l'onglet Identité) ;
      - les entrants habituels (≥ 3 entrées, plus souvent remplaçants que titulaires) à la place
        du joueur qu'ils remplacent le plus souvent ;
      - les autres joueurs à leur position moyenne.
    """
    f = charger("t1_formations.csv")
    tit = charger("t1_titulaires.csv")
    dep = f[f["type"] == "FormationSet"].drop_duplicates("game_id")
    principal = dep["systeme"].value_counts().index[0]
    matchs = dep[dep["systeme"] == principal]["game_id"]
    onze = tit[tit["game_id"].isin(matchs)]["player"].value_counts().head(11).index
    touches = NOUS[NOUS["is_touch"] & NOUS["player"].notna()]
    pos = touches[touches["game_id"].isin(matchs) & touches["player"].isin(onze)].groupby("player")[["x", "y"]] \
        .mean().reindex(onze).dropna()
    gardien = pos["x"].idxmin()
    champ = pos.drop(gardien).sort_values("x")
    lignes = lignes_systeme(principal)
    xs = np.linspace(28, 86, len(lignes))
    rows = [{"player": gardien, "x": 7.0, "y": 50.0, "ligne": -1}]
    debut = 0
    for k, n in enumerate(lignes):
        groupe = champ.iloc[debut:debut + n].sort_values("y", ascending=False)
        debut += n
        ys = [52.0] if len(groupe) == 1 else np.linspace(88, 22, len(groupe))
        rows += [{"player": nom, "x": xs[k], "y": yy, "ligne": k} for nom, yy in zip(groupe.index, ys)]
    xi = pd.DataFrame(rows).set_index("player")
    nl = len(lignes)
    xi["role"] = ["Gardien" if l == -1 else "Défense" if l == 0 else "Attaque" if l == nl - 1 else "Milieu"
                  for l in xi["ligne"]]
    xi["dans_xi"] = True
    officiel = postes_officiels(principal, list(onze), tit)
    if officiel is not None:                 # postes Opta (match par match) : prioritaires sur les positions moyennes
        xi, cases_autres = officiel
        xi["dans_xi"] = True
        gardien = xi.index[xi["role"] == "Gardien"][0] if (xi["role"] == "Gardien").any() else None
    else:
        cases_autres = {}

    on = entrees_en_jeu()
    entrees = on["player"].value_counts()
    nb_tit = tit["player"].value_counts()
    moy = touches.groupby("player")[["x", "y"]].mean()
    xi_moy = moy.reindex(xi.index)

    def ecart(a, b):
        """Distance entre deux positions moyennes (la largeur compte un peu moins que la profondeur)."""
        return float(np.hypot(a[0] - b[0], (a[1] - b[1]) * 0.65))

    def poste_du_remplacant(nom):
        """
        Le poste du XI qu'il occupe le plus souvent : joueurs qu'il remplace en cours de match (lien Opta)
        + joueurs du XI absents quand il est titulaire. On garde le poste compatible avec SA position moyenne
        (un attaquant entré à la place d'un défenseur reste placé devant) ; sinon, le poste le plus proche.
        """
        compte = {}
        for s_ in on.loc[on["player"] == nom, "sortant"].dropna():
            if s_ in xi.index:
                compte[s_] = compte.get(s_, 0) + 1
        p_moy = tuple(moy.loc[nom]) if nom in moy.index else None
        for gid in tit.loc[tit["player"] == nom, "game_id"]:
            absents = [a for a in xi.index if a not in set(tit.loc[tit["game_id"] == gid, "player"])]
            if absents and p_moy is not None:
                a = min(absents, key=lambda a_: ecart(p_moy, tuple(xi_moy.loc[a_])) if a_ in xi_moy.dropna().index else 999)
                compte[a] = compte.get(a, 0) + 1
            elif len(absents) == 1:
                compte[absents[0]] = compte.get(absents[0], 0) + 1
        if p_moy is None:
            return max(compte, key=compte.get) if compte else None
        proches = {a: n for a, n in compte.items() if a in xi_moy.dropna().index and ecart(p_moy, tuple(xi_moy.loc[a])) < 28}
        if proches:
            return max(proches, key=lambda a: (proches[a], -ecart(p_moy, tuple(xi_moy.loc[a]))))
        candidats = [a for a in xi_moy.dropna().index if a != gardien or p_moy[0] < 15]
        return min(candidats, key=lambda a: ecart(p_moy, tuple(xi_moy.loc[a]))) if candidats else None

    autres = []
    for nom in MINUTES.index:
        if nom in xi.index:
            continue
        ent, tt = int(entrees.get(nom, 0)), int(nb_tit.get(nom, 0))
        if nom in cases_autres:              # poste officiel le plus joué (case du schéma Opta)
            x, y, role_r, r = cases_autres[nom]
            habituel = ent >= 3 and ent > tt
            autres.append({"player": nom, "x": x, "y": y, "ligne": np.nan, "role": "Entrant" if habituel else role_r,
                           "dans_xi": False, "remplace": r, "ligne_poste": role_r})
            continue
        r = poste_du_remplacant(nom)
        if r in xi.index:
            x, y, role_r = xi.loc[r, "x"], xi.loc[r, "y"], xi.loc[r, "role"]
        elif nom in moy.index:
            x, y = moy.loc[nom, "x"], moy.loc[nom, "y"]
            role_r = "Défense" if x < 35 else ("Milieu" if x < 60 else "Attaque")
        else:
            continue
        habituel = ent >= 3 and ent > tt
        autres.append({"player": nom, "x": x, "y": y, "ligne": np.nan, "role": "Entrant" if habituel else role_r,
                       "dans_xi": False, "remplace": r, "ligne_poste": role_r})
    xi["ligne_poste"] = xi["role"]
    tout = pd.concat([xi, pd.DataFrame(autres).set_index("player")]) if autres else xi
    tout["entrant"] = tout["role"] == "Entrant"
    tout["poste"] = [r if r != "Entrant" else "Entrant" for r in tout["role"]]
    tout["entrees"] = entrees.reindex(tout.index).fillna(0).astype(int)
    tout["titularisations"] = nb_tit.reindex(tout.index).fillna(0).astype(int)
    tout["minutes"] = MINUTES.reindex(tout.index).fillna(0)
    minutes_possibles = EV.groupby("game_id")["minute"].max().clip(lower=90).sum()
    tout["pct_minutes"] = (tout["minutes"] / minutes_possibles * 100).clip(upper=100)
    if "remplace" not in tout.columns:
        tout["remplace"] = None
    # Statut lisible pour le staff qui ne connaît pas l'adversaire
    tout["statut"] = np.select([tout["dans_xi"], tout["entrant"], tout["titularisations"] >= 3],
                               ["titulaire", "entrant habituel", "rotation"], default="remplaçant")
    return tout, principal


NOMS_POSTE = {"Gardien": "gardien", "Défense": "défenseur", "Milieu": "milieu", "Attaque": "attaquant"}


def poste_de(nom):
    """(ligne du poste, statut) d'un joueur de l'équipe analysée, ex. ("Milieu", "titulaire")."""
    pos, _ = schema_xi(cle_donnees())
    if nom not in pos.index:
        return ("Autre", "")
    return (pos.loc[nom, "ligne_poste"], pos.loc[nom, "statut"])


def qui(nom, court=False):
    """« **Iago Aspas** (attaquant, titulaire) » : on sait toujours de qui on parle."""
    ligne, statut = poste_de(nom)
    n = nom_court(nom) if court else nom
    detail = ", ".join(x for x in (NOMS_POSTE.get(ligne, ""), statut) if x)
    return f"**{n}** ({detail})" if detail else f"**{n}**"


def libelle_joueur(nom):
    """Pour les menus déroulants : « Iago Aspas · attaquant, titulaire »."""
    ligne, statut = poste_de(nom)
    detail = ", ".join(x for x in (NOMS_POSTE.get(ligne, ""), statut) if x)
    return f"{nom} · {detail}" if detail else str(nom)


def cle_donnees():
    return (str(DOSSIER_DONNEES), len(EV), META.get("extrait_le", ""))


def dims_etiquette(nom, lignes, police=10, ax=None):
    """Taille approximative (repère 0-100 du terrain) du cartouche d'un joueur : largeur, hauteur."""
    if ax is not None:       # mesure réelle du texte dessiné (évite les textes qui débordent du cartouche)
        try:
            rendu = ax.figure.canvas.get_renderer()
            inv = ax.transData.inverted()
            larg, haut_l = 0.0, 0.0
            for k, t in enumerate([nom] + list(lignes)):
                tt = ax.text(0, 0, t, fontsize=police if k == 0 else police - 1, fontweight="bold")
                bb = tt.get_window_extent(rendu)
                tt.remove()
                (x0, y0), (x1, y1) = inv.transform([[bb.x0, bb.y0], [bb.x1, bb.y1]])
                larg, haut_l = max(larg, abs(x1 - x0)), max(haut_l, abs(y1 - y0))
            return larg + 2.5, haut_l * 1.3 * (1 + len(lignes)) + 1.5
        except Exception:
            pass
    n_car = max([len(nom)] + [len(l) for l in lignes])
    return 1.08 * n_car * police / 10 + 3, 4.6 * (1 + len(lignes)) * police / 10 + 2


COULEURS_STATS = ["#0F766E", "#1D4ED8", "#A16207"]   # 1re stat sarcelle, 2e bleu, 3e ocre : même ordre partout


def etiquette_joueur(ax, x, y, nom, lignes, couleur, gras=True, police=10, couleur_1re=None):
    """Cartouche blanc bordé de couleur sous le rond du joueur : nom en gras, puis ses stats."""
    from matplotlib.patches import FancyBboxPatch
    larg, haut = dims_etiquette(nom, lignes, police, ax)
    haut_y = y - 5.2
    ax.add_patch(FancyBboxPatch((x - larg / 2, haut_y - haut), larg, haut, boxstyle="round,pad=0.4,rounding_size=1.5",
                                facecolor="white", edgecolor=couleur, lw=1.6 if gras else 0.9, alpha=0.96, zorder=6))
    pas = haut / (1 + len(lignes))
    ax.text(x, haut_y - pas * 0.55, nom, ha="center", va="center", fontsize=police, fontweight="bold",
            color=couleur if gras else TEXTE, zorder=7)
    for j, l in enumerate(lignes):
        ax.text(x, haut_y - pas * (1.5 + j), l, ha="center", va="center", fontsize=police - 1,
                fontweight="bold", color=COULEURS_STATS[j % len(COULEURS_STATS)], zorder=7)


def placer_etiquettes(ax, pts, noms, lignes_par_joueur, police=10, cercle=4.0):
    """Écarte les joueurs pour que leurs cartouches (et le rond au-dessus) ne se chevauchent pas."""
    dims = [dims_etiquette(n, l, police, ax) for n, l in zip(noms, lignes_par_joueur)]
    larg = max(d[0] for d in dims) * 1.08 + 3
    haut = (max(d[1] for d in dims) + 6 + cercle) * 0.68 + 1
    y_min = max(d[1] for d in dims) + 7
    demi = max(d[0] for d in dims) / 2 + 1.5          # le cartouche ne doit pas sortir du terrain
    return ecarter(np.asarray(pts, dtype=float), larg, haut, y_min=y_min, x_min=demi, x_max=100 - demi)


def carte_joueurs(stats, col, lignes_txt, n=9, n_top=3, taille=(7.4, 5.0), largeur=None, legende=True,
                  min_val=0.0, zoom_x=None, police=9.5):
    """
    Les n premiers joueurs (classés par « col ») placés à LEUR POSTE du XI type, chacun avec un cartouche
    lisible (nom + 1 à 3 lignes de stats). MÊME CODE PARTOUT : couleur = ligne du poste (bleu défense,
    vert milieu, orange attaque, gris gardien) ; cercle noir autour = les n_top premiers ;
    « (entrant) » / « (rotation) » après le nom = pas dans le XI type.
    """
    pos, _ = schema_xi(cle_donnees())
    d = stats[stats[col] > min_val].sort_values(col, ascending=False).head(n)
    d = d.join(pos[["x", "y", "ligne_poste", "statut"]], how="left")
    manque = d["x"].isna()
    if manque.any():
        moy = NOUS[NOUS["is_touch"]].groupby("player")[["x", "y"]].mean()
        d.loc[manque, "x"] = moy["x"].reindex(d.index[manque]).fillna(50).values
        d.loc[manque, "y"] = moy["y"].reindex(d.index[manque]).fillna(50).values
    d["ligne_poste"] = d["ligne_poste"].fillna("Autre")
    d["statut"] = d["statut"].fillna("")
    suffixe = {"entrant habituel": " (entrant)", "rotation": " (rotation)", "remplaçant": " (remplaçant)"}
    p_, fig, ax = terrain(taille=taille)
    noms = [nom_court(n_) + suffixe.get(st_, "") for n_, st_ in zip(d.index, d["statut"])]
    lignes = [[re.sub(r"(\d)\.(\d)", r"\1,\2", l) for l in lignes_txt(r)] for _, r in d.iterrows()]
    # Plusieurs joueurs au même poste (titulaire + remplaçants) : on décale les suivants vers le centre du
    # terrain avant d'écarter les cartouches ; un pointillé les relie à leur poste.
    depart = d[["x", "y"]].to_numpy(dtype=float).copy()
    vus = {}
    for i_, (x_, y_) in enumerate(depart):
        cle_ = (round(x_), round(y_))
        k_ = vus.get(cle_, 0)
        vus[cle_] = k_ + 1
        if k_:
            depart[i_, 0] += (-1 if x_ > 50 else 1) * 17 * k_
    places = placer_etiquettes(ax, depart, noms, lignes, police, cercle=2)
    vmax = max(d[col].max(), 1e-9)
    for k, ((nom, r), (px, py), nom_aff, li) in enumerate(zip(d.iterrows(), places, noms, lignes)):
        top = k < n_top
        couleur = COULEURS_ROLE.get(r["ligne_poste"], "#8B939C")
        if abs(px - r["x"]) + abs(py - r["y"]) > 2:
            ax.plot([r["x"], px], [r["y"], py], color=couleur, lw=0.8, ls=":", zorder=4)
            ax.scatter([r["x"]], [r["y"]], s=10, color=couleur, zorder=4)
        taille_pt = 120 + 600 * r[col] / vmax
        if top:      # cercle noir autour du rond de couleur
            ax.scatter(px, py, s=taille_pt * 1.9 + 160, facecolors="none", edgecolors="black", lw=2.6, zorder=5)
        ax.scatter(px, py, s=taille_pt, color=couleur, zorder=5, edgecolors="white", lw=1.5)
        etiquette_joueur(ax, px, py - (1.2 if top else 0), nom_aff, li, couleur, gras=True, police=police)
    if zoom_x:
        ax.set_xlim(*zoom_x)
    if legende:
        legende_postes(ax, n_top)
    afficher(fig, largeur)
    return d


def legende_postes(ax, n_top=3):
    """Légende commune à toutes les cartes de joueurs."""
    for lib in ("Défense", "Milieu", "Attaque"):
        ax.scatter([], [], color=COULEURS_ROLE[lib], s=60, label=lib)
    if n_top:
        ax.scatter([], [], facecolors="none", edgecolors="black", lw=2, s=90, label=f"cercle noir = {n_top} premiers")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=4, fontsize=8.5, frameon=False)


def nom_zone9(x, y):
    """Nom d'une des 9 zones (vue de l'équipe analysée qui attaque vers la droite)."""
    i = 0 if x < BORNES_X3[1] else (1 if x < BORNES_X3[2] else 2)
    return f"{ZONES_TIERS['aja'][i]}, {ZONES_BANDES['aja'][str(bande([y])[0])]}"


def zones_tir_rects():
    return {
        "Surface de but": [(94.2, 36.8, 5.8, 26.4)],
        "Axe de la surface": [(83, 36.8, 11.2, 26.4)],
        "Surface côté G": [(83, 63.2, 17, 15.7)],
        "Surface côté D": [(83, 21.1, 17, 15.7)],
        "Entrée de surface": [(70, 21.1, 13, 57.8)],
        "Loin / excentré": [(50, 0, 20, 100), (70, 0, 30, 21.1), (70, 78.9, 30, 21.1)],
    }


def colorier(ax, rects, valeurs, total, police=11):
    """Colore des groupes de rectangles rouge (peu) → vert (beaucoup) et écrit « % / nombre »."""
    valeurs = np.asarray(valeurs, dtype=float)
    norme = Normalize(vmin=valeurs.min() if len(valeurs) else 0, vmax=max(valeurs.max() if len(valeurs) else 1, 1e-9))
    for liste, v in zip(rects, valeurs):
        for (x0, y0, w, h) in liste:
            ax.add_patch(Rectangle((x0, y0), w, h, facecolor=CMAP_ZONES(norme(v)), alpha=0.72, edgecolor="white",
                                   lw=1.5, zorder=1))
        x0, y0, w, h = liste[0]
        pct = v / total * 100 if total else 0
        if v > 0:
            texte_blanc(ax, x0 + w / 2, y0 + h / 2, f"{pct:.0f} %\n({int(v)})", ha="center", va="center",
                        fontsize=police, fontweight="bold", color=TEXTE, zorder=4)


def carte_zones_tir(tirs, couleurs_points=None, largeur=None):
    """Demi-terrain découpé en zones de tir, coloré selon le nombre de tirs ; points = buts (ou situations)."""
    p, fig, ax = terrain(demi=True)
    zr = zones_tir_rects()
    colorier(ax, list(zr.values()), [(tirs["zone"] == z).sum() for z in zr], len(tirs))
    if couleurs_points:
        for sit, (coul, lib) in couleurs_points.items():
            s = tirs[tirs["situation"] == sit]
            if len(s):
                ax.scatter(s["x"], s["y"], s=np.where(s["but"], 120, 40), color=coul, edgecolors="white", zorder=6,
                           label=f"{lib} ({len(s)})", marker="o")
        ax.legend(loc="lower left", fontsize=8, frameon=True)
    else:
        buts = tirs[tirs["but"]]
        ax.scatter(buts["x"], buts["y"], s=70, color=ORANGE, edgecolors="white", zorder=6, label=f"But ({len(buts)})")
        ax.legend(loc="lower left", fontsize=8, frameon=False)
    afficher(fig, largeur)
    z = tirs["zone"].value_counts(normalize=True) * 100
    return (z.idxmax(), z.max()) if len(z) else ("–", 0)


def nuage(df, x, y, lib_x, lib_y, taille=None, lib_taille="", top=None, n_top=3, inverser_x=False,
          surbrillance=None, quadrant="Zone de danger", roles=None):
    """
    Nuage de points : chaque point = un joueur (ou un club). Lignes pointillées = médianes.
    Le coin en haut à droite (« zone de danger ») regroupe ceux qui cumulent les deux critères.
    """
    d = df.dropna(subset=[x, y]).copy()
    fig, ax = graphique((7, 4.8))
    tailles = 120 if taille is None else 60 + 500 * (d[taille] / max(d[taille].max(), 1e-9))
    meilleurs = set(d.nlargest(n_top, top)["nom"]) if top else set()
    if roles:
        # couleur = poste ; pastel pour les joueurs à ne pas mettre en avant, couleur pleine + contour noir pour les 3
        couleurs = [COULEURS_ROLE.get(roles.get(n, "Autre"), GRIS) if n in meilleurs
                    else PASTEL_ROLE.get(roles.get(n, "Autre"), "#E5E7EB") for n in d["nom"]]
        ax.scatter(d[x], d[y], s=tailles, c=couleurs, alpha=0.95, edgecolors="white", linewidths=1, zorder=3)
        m_ = d["nom"].isin(meilleurs)
        ax.scatter(d.loc[m_, x], d.loc[m_, y], s=np.asarray(tailles if np.ndim(tailles) else [tailles] * len(d))[m_.values] * 1.6 + 120,
                   facecolors="none", edgecolors="black", linewidths=2.4, zorder=4)
        for lib in ("Défense", "Milieu", "Attaque"):
            ax.scatter([], [], color=COULEURS_ROLE[lib], s=50, label=lib)
        ax.scatter([], [], facecolors="none", edgecolors="black", lw=2, s=70, label=f"cercle noir = {n_top} à cibler")
        ax.legend(fontsize=8, frameon=False, loc="lower right")
    else:
        couleurs = [ORANGE if n in meilleurs else (surbrillance or {}).get(n, "#9CA3AF") for n in d["nom"]]
        ax.scatter(d[x], d[y], s=tailles, c=couleurs, alpha=0.85, edgecolors="white", zorder=3)
    for _, r in d.iterrows():
        gras = r["nom"] in meilleurs or r["nom"] in (surbrillance or {})
        ax.annotate(r["nom"], (r[x], r[y]), xytext=(6, 4), textcoords="offset points", fontsize=9 if gras else 7.5,
                    fontweight="bold" if gras else "normal", color=TEXTE if gras else GRIS)
    ax.margins(x=0.12, y=0.14)   # de la place pour les noms en bordure
    ax.axvline(d[x].median(), color=GRIS, ls=":", lw=1)
    ax.axhline(d[y].median(), color=GRIS, ls=":", lw=1)
    ax.set_xlabel(lib_x, fontsize=10)
    ax.set_ylabel(lib_y, fontsize=10)
    if inverser_x:
        ax.invert_xaxis()
    ax.text(1.0, 1.02, f"↗ {quadrant}", transform=ax.transAxes, ha="right", va="bottom", fontsize=10,
            fontweight="bold", color=ROUGE, bbox=dict(facecolor="#FEE2E2", edgecolor="none", pad=3))
    afficher(fig)
    if taille:
        st.caption(f"Taille du point = {lib_taille}. "
                   + (f"Couleur = poste (pastel = moins important) ; cercle noir et nom en gras : les {n_top} à cibler."
                      if roles else f"En orange : les {n_top} premiers du classement combiné."))


# =====================================================================================
# 5. STATISTIQUES CALCULÉES À PARTIR DES ÉVÉNEMENTS
# =====================================================================================

@st.cache_data
def stats_joueurs(cle_donnees):
    """
    Une ligne par joueur de l'équipe analysée, ramenée à 90 minutes :
    ballons touchés, mètres gagnés par la passe, implication en transition, passes décisives…
    """
    nous = NOUS
    passes_ok = nous[(nous["type"] == "Pass") & (nous["outcome_type"] == "Successful") & nous["end_x"].notna()]
    gain = (distance_but(passes_ok["x"], passes_ok["y"]) - distance_but(passes_ok["end_x"], passes_ok["end_y"])).clip(lower=0)
    trans = charger("t5_transitions.csv")
    impl = trans["joueurs"].dropna().astype(str).str.split("|").explode().value_counts() if trans is not None else pd.Series(dtype=float)
    perdus = charger("t5_contres_subis.csv")
    s = pd.DataFrame({
        "ballons_touches": nous[nous["is_touch"]].groupby("player").size(),
        "metres_gagnes": gain.groupby(passes_ok["player"]).sum(),
        "transitions": impl,
        "pertes_contre": perdus["perdu_par"].value_counts() if perdus is not None else pd.Series(dtype=float),
        "passes_dec": nous[(nous["type"] == "Pass") & a_qualif(nous, "IntentionalGoalAssist")].groupby("player").size(),
    }).fillna(0)
    # Un nom = une ligne (sécurité si deux identifiants portent le même nom)
    base = J.sort_values("minutes", ascending=False).drop_duplicates("player").set_index("player")
    # La nouvelle extraction contient déjà certaines de ces colonnes : on garde celles recalculées ici
    base = base.drop(columns=[c for c in base.columns if c in s.columns or c in [f"{k}_90" for k in s.columns]])
    j = base.join(s, how="left").fillna(0)
    for col in ["ballons_touches", "metres_gagnes", "transitions", "pertes_contre", "passes_dec"]:
        j[f"{col}_90"] = j[col] / j["minutes"].replace(0, np.nan) * 90
    j = j[j["minutes"] >= MINUTES_MIN].copy()
    j["nom"] = [nom_court(n) for n in j.index]
    return j


def cpa(analysee, genre):
    """
    Corners ou coups francs offensifs (ballon joué vers la surface) d'une équipe.
    Côté G = côté gauche de l'équipe qui tire. Zone visée calculée comme si le tir venait de la gauche.
    """
    e = EV[(EV["equipe_analysee"] == analysee) & (EV["type"] == "Pass")]
    if genre == "corner":
        m = a_qualif(e, "CornerTaken")
    else:
        m = (a_qualif(e, "FreekickTaken") | a_qualif(e, "IndirectFreekickTaken")) & (e["x"] >= 55) & (e["end_x"] >= 70) \
            & ~a_qualif(e, "CornerTaken")
    c = e[m].copy()
    c["cote"] = np.where(c["y"] >= 50, "Gauche", "Droit")
    c["pied"] = np.select([a_qualif(c, "LeftFoot"), a_qualif(c, "RightFoot")], ["Gauche", "Droit"], default="?")
    rentrant = ((c["cote"] == "Gauche") & (c["pied"] == "Droit")) | ((c["cote"] == "Droit") & (c["pied"] == "Gauche"))
    c["trajectoire"] = np.where(c["pied"] == "?", "?", np.where(rentrant, "Rentrant", "Sortant"))
    ey = np.where(c["cote"] == "Gauche", c["end_y"], 100 - c["end_y"])
    c["zone"] = [zone_cpa(a, b) for a, b in zip(c["end_x"], ey)]
    return c


def zone_cpa(ex, ey):
    """Zone visée (repère « tir depuis la gauche », y = 100 côté tireur)."""
    if pd.isna(ex):
        return "Court / en retrait"
    if ex < 70:
        return "Court / en retrait"
    if ex < 83:
        return "Entrée de surface"
    if ey > 63.2:
        return "Côté proche"
    if ey < 36.8:
        return "Côté opposé"
    if ex >= 94.2:
        return "Premier poteau" if ey >= 50 else "Second poteau"
    return "Point de penalty"


ZONES_CPA = {"Premier poteau": (94.2, 50, 5.8, 13.2), "Second poteau": (94.2, 36.8, 5.8, 13.2),
             "Point de penalty": (83, 36.8, 11.2, 26.4), "Côté proche": (83, 63.2, 17, 15.7),
             "Côté opposé": (83, 21.1, 17, 15.7), "Entrée de surface": (70, 21.1, 13, 57.8)}


def carte_cpa(c, cote, couleur, largeur=None):
    """Demi-terrain : zones visées par les corners / coups francs d'un côté (vert = la plus visée)."""
    p, fig, ax = terrain(demi=True)
    haut = cote == "Gauche"
    rects = [[r if haut else (r[0], 100 - r[1] - r[3], r[2], r[3])] for r in ZONES_CPA.values()]
    colorier(ax, rects, [(c["zone"] == z).sum() for z in ZONES_CPA], len(c), police=10)
    ax.scatter(c["x"], c["y"], s=60, marker="*", color=couleur, zorder=7, edgecolors="white")
    afficher(fig, largeur)
    courts = (c["zone"] == "Court / en retrait").sum()
    z = c[c["zone"] != "Court / en retrait"]["zone"].value_counts(normalize=True) * 100
    return z, courts


# =====================================================================================
# 6. CARTES INDICATEURS ★
# =====================================================================================

def mini_frise(cle, sens, statut_):
    """Petite frise : chaque point = un club de la ligue, l'équipe analysée en gros, trait = moyenne de la ligue."""
    if CMP is None or cle not in CMP.columns or len(CMP) < 6:
        return
    s = CMP.set_index("equipe")[cle].dropna()
    if EQUIPE not in s.index:
        return
    fig, ax = plt.subplots(figsize=(3.6, 0.55))
    ax.scatter(s.values, np.zeros(len(s)), s=22, color="#C9CFC4", zorder=2)
    couleur = {"Point fort": VERT, "Point faible": ROUGE}.get(statut_, NAVY)
    ax.scatter([s[EQUIPE]], [0], s=110, color=couleur, edgecolors="white", zorder=3)
    ax.axvline(s.median(), color=TEXTE, lw=0.8, ls=":", zorder=1)
    ax.set_yticks([])
    for c in ("top", "right", "left"):
        ax.spines[c].set_visible(False)
    ax.tick_params(labelsize=7, colors=GRIS, length=2)
    if sens < 0:
        ax.invert_xaxis()
    fig.subplots_adjust(left=0.03, right=0.97, top=0.95, bottom=0.45)
    afficher(fig)


# Fiabilité des indicateurs ★ (en plus du drapeau « approx » calculé par aspiration.py)
FIAB_IND = {"2.1": "approx", "3.2": "approx", "5.2": "approx", "5.3": "approx", "6.3": "approx", "7.3": "approx",
            "8.2": "approx", "9.3": "approx", "10.2": "approx", "10.3": "approx"}   # 10.1 : comptages Opta


def carte_kpi(id_):
    if id_ not in IND.index:
        st.markdown(f'<div class="carte"><div class="kl">★ {id_}</div><div class="kv">–</div></div>', unsafe_allow_html=True)
        return
    r = IND.loc[id_]
    statut_ = r["statut"] if isinstance(r["statut"], str) else ""
    fond, texte = STATUTS.get(statut_, ("#EEF1F5", "#334155"))
    couleur_valeur = {"Point fort": VERT, "Point faible": ROUGE}.get(statut_, TEXTE)
    pastilles = f'<span class="pill" style="background:{fond};color:{texte}">{statut_}</span>' if statut_ else ""
    if isinstance(r["rang"], str) and r["rang"]:
        pastilles += f'<span class="pill">{r["rang"]} en {LIGUE_COURT}</span>'
    if bool(r.get("approx", False)):
        pastilles += '<span class="pill" style="background:#FFF4E0;color:#92400E">≈ approximation</span>'
    detail = r["detail"] if isinstance(r["detail"], str) else ""
    valeur = r["valeur"]
    role_10 = {"10.1": "menace", "10.2": "createur", "10.3": "faible"}.get(id_)
    if role_10:                     # mêmes joueurs que la Synthèse et le Résumé (un seul calcul : joueurs_cles)
        try:
            cles_, js_ = joueurs_cles()
            valeur = cles_[role_10]
            detail = detail_joueur(valeur, role_10, js_)
        except Exception:
            pass
    bord = couleur_valeur if statut_ in ("Point fort", "Point faible") else "#E1E4DC"
    xg_estime = "xG" in str(r["source"]) and "Understat" not in str(r["source"])
    fiab_k = "approx" if bool(r.get("approx", False)) or xg_estime else FIAB_IND.get(id_, "ok")
    if xg_estime and not bool(r.get("approx", False)):
        pastilles += '<span class="pill" style="background:#FFF4E0;color:#92400E">xG estimé</span>'
    source_txt = re.sub(r"WhoScored(?! \()", "WhoScored (Opta)",
                        str(r["source"]).replace("xG maison", "xG estimé (modèle maison)"))
    st.markdown(f'<div class="carte" style="border-top:4px solid {bord}">'
                f'<div class="kl">{point_fiab(fiab_k, 10)}★ {id_} · {r["libelle"]}</div>'
                f'<div class="kv" style="color:{couleur_valeur}">{valeur}</div>'
                f'<div class="kl">{detail}</div>{pastilles}'
                f'<div class="kl" style="margin-top:4px;font-size:11px">Source : {source_txt}</div></div>',
                unsafe_allow_html=True)
    if isinstance(r["cle"], str) and r["cle"]:
        mini_frise(r["cle"], int(r["sens"]) if pd.notna(r["sens"]) else 0, statut_)


def rangee(ids):
    for col, i in zip(st.columns(len(ids)), ids):
        with col:
            carte_kpi(i)


def entete(i):
    titre_, phase, question = PAGES[i]
    fond, texte = COULEURS_PHASE[phase]
    c1, c2 = st.columns([3, 1])
    with c1:
        st.markdown(f'<div style="font-size:28px;font-weight:700;color:{TEXTE}">{titre_} '
                    f'<span class="pill" style="background:{fond};color:{texte};vertical-align:middle">{phase}</span></div>'
                    f'<div class="question">Question du staff : {question}</div>', unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div style="text-align:right;font-size:12px;color:{GRIS};padding-top:8px">{EQUIPE} · avant '
                    f'{META.get("adversaire_du_match", "")} · <b>{PERIMETRE_LIB}</b> · {NB_MATCHS} matchs<br>'
                    f'xG : {"estimé (modèle maison)" if META.get("xg_source") == "maison" else META.get("xg_source", "?")} · '
                    f'{NB_EQUIPES} clubs comparés<br>'
                    f'Extrait le {META.get("extrait_le", "")[:10]}</div>', unsafe_allow_html=True)


PHASE_SECTION = {"Profil": "Profil", "Avec ballon": "Avec ballon", "Sans ballon": "Sans ballon",
                 "Coups de pied arrêtés": "CPA", "Niveau 3": "Détail"}


def debut_page(i, ids):
    """En-tête + emplacement du Résumé (rempli à la fin, quand les « à retenir » de la page sont connus)."""
    entete(i)
    ETAT.update(resume=[], haut=st.container(), ids=ids, page=i, graphique="")
    section("Pour aller plus loin : le détail en graphiques", PHASE_SECTION[PAGES[i][1]],
            "sous chaque graphique, la ligne bleue « À retenir »")


OR_RESUME, FOND_RESUME = "#B7791F", "#FFFBEB"     # couleur propre au Résumé (cadre doré), sur toutes les pages
# 4 familles, du point de vue de l'OM :
#   MENACE    = menace offensive : ils sont bons et peuvent nous MARQUER        → rouge
#   FORCE     = force de l'équipe : ils dominent et peuvent nous BLOQUER        → bleu
#   FAILLE    = faille défensive : nettement moins bons, on peut MARQUER là     → vert foncé
#   FAIBLESSE = faiblesse de l'équipe : moins bons, sans consigne de but directe → orange
TON_RESUME = {"menace": ("#B91C1C", "#FEE2E2", "MENACE"), "force": ("#1E3A8A", "#DBEAFE", "FORCE"),
              "faille": ("#14532D", "#DCFCE7", "FAILLE"), "faiblesse": ("#B45309", "#FEF3C7", "FAIBLESSE"),
              "style": ("#1F3A5A", "#EFF4FA", "STYLE"), "norme": ("#64748B", "#F1F5F9", "DANS LA NORME")}
# Domaine de chaque indicateur : « att » = leur attaque (danger pour nous), « def » = leur défense (où l'on peut
# marquer), « ctrl » = leur maîtrise du jeu sans lien direct avec nos buts (pressing, territoire, duels).
DOMAINE = {**{k: "att" for k in (
    "xg_match", "buts_pour_match", "buts_moins_xg", "tirs_match", "xg_par_tir", "pct_tirs_surface", "xg_tete_match",
    "xg_axe_match", "entrees_surface_match", "entrees_suivies_tir_pct", "centres_reussis_pct", "passes_surface_match",
    "xg_centre_match", "xg_par_centre", "contres_tir_match", "recup_tir_match", "xg_recup15_match", "xg_cpa_match",
    "pct_aeriens_off_gagnes", "xg_pour_6", "pct_xg_cree_dernier_quart", "xg_pour_1", "passes_prog_match")},
    **{k: "def" for k in (
    "xg_concede_match", "buts_contre_match", "tirs_concedes_match", "xg_par_tir_concede", "passes_surface_concedees_match",
    "xg_centre_concede_match", "xg_tete_concede_match", "pct_aeriens_surface_gagnes", "aeriens_surface_perdus_match",
    "pct_xg_axe_concede", "xg_perte15_concede_match", "tirs_concedes_contre_match", "pertes_tiers_def_match",
    "xg_cpa_concede_match", "premier_ballon_pct", "pct_buts_encaisses_cpa", "pct_xg_concede_dernier_quart",
    "pct_xg_concede_2e_mt", "xg_contre_6", "xg_contre_1", "pct_arrets")},
    **{k: "ctrl" for k in ("ppda", "recup_hautes_match", "field_tilt", "pct_aeriens_gagnes", "points_5")}}


def famille_indicateur(cle, pos):
    """MENACE / FORCE / FAILLE / FAIBLESSE / STYLE / NORME selon le rang, l'écart à la médiane et le domaine."""
    sens = sens_de(cle)
    if abs(pos["q"] - 0.5) < 0.22:
        return "norme"
    if sens == 0:
        return "style"
    dom = DOMAINE.get(cle, "def")
    if pos["q"] >= 0.5:
        return "menace" if dom == "att" else "force"
    if dom != "def":
        return "faiblesse"
    med = pos["med"]
    ecart = abs(pos["v"] - med) / abs(med) if med else 1
    return "faille" if (pos["q"] <= 0.2 and ecart >= 0.12) else "faiblesse"


def frise_html(pos, sens, couleur):
    """Mini-jauge en HTML (pas d'image) : points gris = clubs, gros point = l'équipe, trait = médiane, droite = mieux."""
    s_ = pos["serie"]
    lo, hi = float(s_.min()), float(s_.max())
    def x(v):
        t_ = 0.5 if hi == lo else (float(v) - lo) / (hi - lo)
        return 3 + 94 * (1 - t_ if sens < 0 else t_)
    pts = "".join(f'<span style="position:absolute;left:{x(v):.1f}%;top:7px;width:6px;height:6px;margin-left:-3px;'
                  f'border-radius:50%;background:#CBD0C6"></span>' for v in s_.values)
    med = f'<span style="position:absolute;left:{x(s_.median()):.1f}%;top:2px;width:1px;height:16px;background:#6B7280"></span>'
    eq = (f'<span style="position:absolute;left:{x(pos["v"]):.1f}%;top:3px;width:14px;height:14px;margin-left:-7px;'
          f'border-radius:50%;background:{couleur};border:2px solid #fff;box-shadow:0 0 0 1px {couleur}"></span>')
    gauche, droite = ("plus bas", "plus haut") if sens == 0 else ("moins bien", "mieux")
    return (f'<div style="position:relative;height:20px;margin:4px 0 0 0;border-bottom:1px solid #E5E7EB">{pts}{med}{eq}'
            f'</div><div style="display:flex;justify-content:space-between;font-size:10px;color:#9CA3AF">'
            f'<span>{gauche}</span><span>médiane ┆</span><span>{droite}</span></div>')


def carte_resume(ton, valeur, rang, indicateur, conclusion, consigne, fiab="ok", frise="", haut_ind=46):
    """
    Une colonne du Résumé : indicateur (valeur + rang) → conclusion → consigne. Chaque étage a une hauteur
    FIXE : les 3 cartes ont la même taille et la valeur, la conclusion et la consigne sont à la même hauteur.
    """
    c, fond, lib = TON_RESUME[ton]
    ligne = "display:flex;align-items:center;overflow:hidden"
    t_val = 27 if len(str(valeur)) <= 7 else (22 if len(str(valeur)) <= 11 else 18)
    t_rang = 12 if len(str(rang)) <= 16 else 10.5
    t_concl = 15.5 if len(conclusion) <= 26 else (14 if len(conclusion) <= 36 else 12.5)
    t_cons = 14.5 if len(consigne) <= 30 else (13 if len(consigne) <= 44 else 12)
    t_ind = 12 if len(indicateur) <= 60 else (11 if len(indicateur) <= 95 else 10)
    return (f'<div style="background:#fff;border:2px solid {c};border-radius:10px;overflow:hidden;height:100%">'
            f'<div style="background:{c};color:#fff;font-weight:800;font-size:12.5px;padding:3px 10px;letter-spacing:0.4px;'
            f'height:24px;box-sizing:border-box">{lib}</div><div style="padding:6px 10px 8px 10px">'
            f'<div style="{ligne};gap:8px;height:40px;white-space:nowrap">'
            f'<span style="font-size:{t_val}px;font-weight:800;color:{c};line-height:1">{valeur}</span>'
            f'<span style="font-size:{t_rang}px;font-weight:700;background:{fond};color:{c};padding:1px 7px;border-radius:999px">'
            f'{rang}</span></div>'
            f'<div style="font-size:{t_ind}px;line-height:15px;color:#5B6573;height:{haut_ind}px;overflow:hidden">'
            f'{point_fiab(fiab, 9)}{indicateur}</div>'
            + (f'<div style="height:36px">{frise}</div>' if frise else "") +
            f'<div style="{ligne};font-size:{t_concl}px;line-height:1.2;font-weight:800;color:{TEXTE};height:42px">{conclusion}</div>'
            f'<div style="{ligne};font-size:{t_cons}px;line-height:1.2;font-weight:700;color:{c};background:{fond};'
            f'border-radius:6px;padding:0 8px;height:46px;margin-top:2px">→ {consigne}</div></div></div>')


# Textes CLAIRS de chaque indicateur : (ce qui est compté, (conclusion, consigne) si le Celta est BON,
# (conclusion, consigne) s'il est MOINS BON). On précise toujours attaque / défense ; les consignes sur leurs
# forces restent nuancées (« possible, mais… ») et les pistes sur leurs faiblesses aussi (« peut être une option »).
CLAIRS = {
    "points_5": ("points pris sur leurs 5 derniers matchs (sur 15 possibles)",
                 ("En confiance : bonne série", "Les prendre au sérieux dès l'entrée"),
                 ("Série négative : équipe qui doute", "Mettre de l'intensité tôt : un but peut les faire douter")),
    "buts_moins_xg": ("buts marqués moins buts attendus (xG) sur la saison",
                      ("Efficaces devant le but", "Limiter leurs tirs : ils transforment bien"),
                      ("Maladroits devant le but", "Piste : ils gâchent, mais ne leur laisser aucune occasion franche")),
    "xg_match": ("xG créés par match (quantité et qualité de leurs occasions)",
                 ("Attaque qui se crée beaucoup d'occasions", "Rester compacts, ne pas se découvrir"),
                 ("Attaque qui se crée peu d'occasions", "Piste : on peut défendre plus haut, avec des risques mesurés")),
    "xg_concede_match": ("xG concédés par match (occasions laissées à l'adversaire)",
                         ("Défense qui laisse peu d'occasions", "Être patients : les occasions seront rares"),
                         ("Défense qui laisse beaucoup d'occasions", "Les attaquer d'entrée, multiplier les situations")),
    "buts_pour_match": ("buts marqués par match",
                        ("Marquent beaucoup", "Rester concentrés sur chaque action"),
                        ("Marquent peu", "Piste : un but d'avance pèse lourd contre eux")),
    "buts_contre_match": ("buts encaissés par match",
                          ("Défense qui encaisse peu", "Être patients, user leur bloc"),
                          ("Défense qui encaisse beaucoup", "Les attaquer d'entrée")),
    "field_tilt": ("part des passes jouées dans le dernier tiers (domination du terrain)",
                   ("Dominent le terrain", "Accepter de défendre, puis contre-attaquer vite"),
                   ("Jouent peu dans notre moitié", "Piste : les repousser dans leur camp")),
    "possession": ("possession du ballon (estimée par les passes)",
                   ("Aiment avoir le ballon", "Presser pour casser leur circulation"),
                   ("Laissent le ballon à l'adversaire", "Construire patiemment, sans précipitation")),
    "relances_courtes_pct": ("relances de leur gardien jouées court",
                             ("Relancent court depuis le gardien", "Presser la première passe"),
                             ("Leur gardien joue long", "Gagner le 1er duel et le 2e ballon")),
    "passes_prog_match": ("passes qui font avancer le ballon vers le but, par match",
                          ("Font vite avancer le ballon", "Couper les passes verticales vers leurs attaquants"),
                          ("Font peu avancer le ballon", "Piste : presser au milieu, ils jouent latéral")),
    "pertes_tiers_def_match": ("ballons perdus dans leur propre tiers (près de leur but), par match",
                               ("Relance propre : peu de pertes près de leur but",
                                "Le pressing haut reste utile, mais rapportera peu de ballons"),
                               ("Perdent des ballons près de leur but", "Presser haut leur relance")),
    "recup_hautes_match": ("ballons qu'ils récupèrent dans notre moitié (40 derniers mètres), par match",
                           ("Récupèrent beaucoup de ballons haut", "Relancer long ou par les côtés, éviter l'axe court"),
                           ("Récupèrent peu de ballons haut", "Piste : on peut construire court")),
    "pct_aeriens_gagnes": ("duels aériens gagnés sur tout le terrain",
                           ("Dominent dans les airs", "Éviter de jouer long sur eux"),
                           ("Perdent souvent dans les airs", "Piste : jeu long sur nos grands, bien suivre le 2e ballon")),
    "pct_Axe": ("actions de leur dernier tiers jouées dans l'axe",
                ("Attaquent beaucoup par l'axe", "Milieu compact, fermer l'intérieur"),
                ("Attaquent surtout par les côtés", "Défendre les côtés en priorité")),
    "entrees_surface_match": ("entrées dans notre surface (passe, centre ou conduite), par match",
                              ("Entrent souvent dans la surface", "Défendre la surface en nombre"),
                              ("Entrent peu dans la surface", "Piste : bloc compact, ils frapperont de loin")),
    "entrees_suivies_tir_pct": ("entrées dans notre surface suivies d'un tir (en 10 s)",
                                ("Entrent et frappent vite", "Fermer le tireur dès l'entrée"),
                                ("Entrent dans la surface sans frapper", "Piste : défendre debout, sans plonger")),
    "centres_match": ("centres en jeu par match",
                      ("Équipe qui centre beaucoup", "Fermer les côtés, doubler au 2e poteau"),
                      ("Centrent peu", "Serrer l'axe")),
    "centres_reussis_pct": ("centres qui trouvent un partenaire",
                            ("Centres précis", "Empêcher le centre à la source"),
                            ("Centres imprécis", "Piste : laisser centrer, gagner le duel")),
    "passes_surface_match": ("passes réussies reçues dans notre surface (hors CPA), par match",
                             ("Trouvent souvent des joueurs dans la surface", "Milieux qui redescendent dans la surface"),
                             ("Trouvent peu de joueurs dans la surface", "Piste : bloc bas compact, ils devront frapper de loin")),
    "xg_centre_match": ("xG de leurs tirs qui suivent un de leurs centres (dans les 6 s, 2e ballon compris)",
                        ("Dangereux sur leurs centres", "Fermer le centreur, doubler au 2e poteau"),
                        ("Leurs centres créent peu de danger", "Piste : protéger l'axe plutôt que sortir sur le centreur")),
    "xg_par_centre": ("xG moyen créé par chacun de leurs centres",
                      ("Chaque centre est dangereux", "Fermer le centreur en priorité"),
                      ("Leurs centres créent peu de danger", "Piste : protéger l'axe")),
    "tirs_match": ("tirs par match",
                   ("Tirent beaucoup", "Rester devant le tireur, bloquer les frappes"),
                   ("Tirent peu", "Piste : peu de tirs, mais vigilance sur chacun")),
    "xg_par_tir": ("xG moyen par tir (qualité de leurs occasions)",
                   ("Se créent des tirs de qualité", "Fermer les zones de frappe proches du but"),
                   ("Tirent surtout de loin ou mal placés", "Piste : les laisser frapper de loin plutôt que plonger")),
    "pct_tirs_surface": ("tirs pris dans la surface",
                         ("Frappent surtout dans la surface", "Protéger la surface"),
                         ("Frappent souvent de loin", "Piste : ne pas plonger, contrer la frappe")),
    "xg_tete_match": ("xG de leurs tirs de la tête, par match",
                      ("Dangereux de la tête", "Nos meilleurs joueurs de tête sur leurs cibles"),
                      ("Peu dangereux de la tête", "Piste : pas besoin de sur-marquer dans les airs")),
    "xg_axe_match": ("xG de leurs tirs pris dans l'axe du but (largeur des 6 m)",
                     ("Dangereux dans l'axe du but", "Centraux qui restent dans l'axe"),
                     ("Peu de danger dans l'axe du but", "Piste : serrer l'intérieur, les pousser sur les côtés")),
    "pct_xg_cpa": ("part de leurs xG qui vient des coups de pied arrêtés",
                   ("Comptent beaucoup sur les CPA", "Éviter les fautes et corners inutiles"),
                   ("Créent peu sur coups de pied arrêtés", "Défendre les CPA sans sur-marquage")),
    "contres_tir_match": ("contre-attaques menées jusqu'au tir, par match",
                          ("Contre-attaquent souvent", "Garder 2 joueurs derrière le ballon"),
                          ("Contre-attaquent peu", "Piste : on peut monter en nombre, avec un joueur de couverture")),
    "recup_tir_match": ("récupérations suivies d'un tir en moins de 15 s, par match",
                        ("Rapides après la récupération", "Sécuriser nos pertes de balle"),
                        ("Lents après la récupération", "Piste : le contre-pressing peut être une bonne option")),
    "xg_recup15_match": ("xG de leurs tirs dans les 15 s après une récupération, par match",
                         ("Dangereux en transition", "2 joueurs derrière le ballon à la perte"),
                         ("Peu dangereux en transition", "Piste : attaquer en nombre est possible, sans oublier la couverture")),
    "tirs_concedes_contre_match": ("tirs qu'ils concèdent en contre-attaque, par match",
                                   ("Bien protégés contre les contres", "Attaquer placé, avec patience"),
                                   ("Exposés aux contre-attaques", "Chercher la contre-attaque dès la récupération")),
    "xg_perte15_concede_match": ("xG qu'ils concèdent dans les 15 s après une de leurs pertes, par match",
                                 ("Bien replacés après la perte", "La transition reste possible, mais sera moins payante"),
                                 ("Lents à se replacer après la perte", "À la récupération : 1re passe vers l'avant")),
    "ppda": ("passes laissées à l'adversaire avant une action défensive (PPDA ; bas = pressing intense)",
             ("Pressing intense", "Si ça presse : relancer long ou par les côtés"),
             ("Pressing peu intense", "Piste : on aura du temps pour construire court")),
    "hauteur_def_m": ("hauteur moyenne de leurs actions défensives",
                      ("Défendent haut", "Jouer dans leur dos"),
                      ("Défendent bas", "Patience, jeu entre les lignes")),
    "pct_arrets": ("tirs cadrés arrêtés par leur gardien (hors penalty)",
                   ("Gardien décisif", "Frapper fort et placé plutôt que de loin"),
                   ("Gardien qui arrête peu", "Cadrer souvent, frapper vite")),
    "tirs_concedes_match": ("tirs qu'ils laissent à l'adversaire, par match",
                            ("Laissent peu tirer", "Chaque occasion compte : être efficaces"),
                            ("Laissent beaucoup tirer", "Multiplier les frappes")),
    "xg_par_tir_concede": ("xG moyen des tirs qu'ils concèdent (qualité des occasions laissées)",
                           ("Ne laissent que des tirs difficiles", "Chercher le tir dans la surface plutôt que de loin"),
                           ("Laissent des tirs faciles", "Attaquer la surface, viser les tirs proches")),
    "passes_surface_concedees_match": ("passes adverses réussies dans leur surface, par match",
                                       ("Surface bien protégée", "Jouer en retrait et sur les 2es ballons"),
                                       ("Surface ouverte aux passes", "Combiner court, appels dans la surface")),
    "xg_centre_concede_match": ("xG qu'ils concèdent sur les tirs qui suivent un centre adverse "
                                "(dans les 6 s, 2e ballon compris)",
                                ("Défense solide sur les centres", "Centrer reste possible, mais privilégier le jeu au sol"),
                                ("Défense qui laisse des occasions sur les centres", "Attaquer les côtés et centrer")),
    "xg_tete_concede_match": ("xG qu'ils concèdent sur les tirs de la tête adverses, par match",
                              ("Défense solide de la tête", "Centres aériens possibles, mais pas en priorité"),
                              ("Défense qui laisse des têtes", "Centres aériens sur notre meilleur joueur de tête")),
    "pct_xg_axe_concede": ("part des xG qu'ils concèdent dans l'axe du but",
                           ("Protègent bien l'axe du but", "Passer par les côtés puis revenir dans l'axe"),
                           ("Concèdent surtout dans l'axe du but", "Attaquer l'axe, frapper dans la surface")),
    "pct_aeriens_surface_gagnes": ("duels aériens gagnés dans leur propre surface (en défense)",
                                   ("Défense qui domine dans les airs", "Centres au sol ou en retrait plutôt qu'aériens"),
                                   ("Défense qui perd les duels aériens dans sa surface",
                                    "Centres aériens : on peut gagner les duels")),
    "aeriens_surface_perdus_match": ("duels aériens perdus dans leur propre surface, par match",
                                     ("Défense qui perd peu de duels aériens", "Centres au sol plutôt qu'aériens"),
                                     ("Défense qui perd des duels aériens dans sa surface", "Centres aériens dans la surface")),
    "xg_cpa_match": ("xG de leurs tirs sur coups de pied arrêtés offensifs, par match",
                     ("Dangereux sur leurs CPA offensifs", "Éviter les fautes près de notre surface, marquer leurs cibles"),
                     ("Peu dangereux sur leurs CPA offensifs", "Piste : défense de CPA simple, 2 joueurs prêts à contrer")),
    "corners_match": ("corners qu'ils obtiennent par match",
                      ("Obtiennent beaucoup de corners", "Éviter de concéder des corners inutiles"),
                      ("Obtiennent peu de corners", "Peu de CPA à défendre")),
    "pct_buts_cpa": ("part de leurs buts marqués sur coups de pied arrêtés",
                     ("Marquent beaucoup sur CPA", "Zéro faute évitable près de notre surface"),
                     ("Marquent peu sur CPA", "Défendre les CPA simplement")),
    "pct_aeriens_off_gagnes": ("duels aériens gagnés dans notre dernier tiers (en attaque)",
                               ("Gagnent les duels aériens en attaque", "Nos meilleurs de tête au marquage"),
                               ("Perdent les duels aériens en attaque", "Piste : pas besoin de sur-marquer dans les airs")),
    "xg_cpa_concede_match": ("xG qu'ils concèdent sur les coups de pied arrêtés adverses (leur défense de CPA)",
                             ("Défense de CPA solide", "Nos CPA restent une arme, mais il faudra les varier"),
                             ("Défense de CPA fragile", "Provoquer corners et fautes près de leur surface")),
    "premier_ballon_pct": ("premiers ballons qu'ils gagnent sur les corners adverses (en défense)",
                           ("Gagnent le 1er ballon sur les corners adverses", "Viser le 2e ballon et le retrait"),
                           ("Perdent souvent le 1er ballon sur les corners adverses", "Corners aériens au premier poteau")),
    "pct_buts_encaisses_cpa": ("part de leurs buts encaissés sur coups de pied arrêtés",
                               ("Encaissent peu sur CPA", "Nos CPA restent une arme, mais il faudra les varier"),
                               ("Encaissent beaucoup sur CPA", "Provoquer corners et fautes")),
    "pct_xg_concede_dernier_quart": ("part des xG qu'ils concèdent après la 75e minute",
                                     ("Défense qui tient en fin de match", "Faire la différence avant la fin"),
                                     ("Défense qui craque en fin de match",
                                      "Garder de l'énergie et des entrants offensifs pour le dernier quart d'heure")),
    "pct_xg_cree_dernier_quart": ("part de leurs xG créés après la 75e minute",
                                  ("Poussent en fin de match", "Rester concentrés jusqu'au bout, bien gérer les changements"),
                                  ("S'éteignent en fin de match", "Piste : finir fort")),
    "pct_xg_concede_2e_mt": ("part des xG qu'ils concèdent en 2e mi-temps",
                             ("Défense plus solide en 2e mi-temps", "Chercher à marquer avant la pause"),
                             ("Défense plus fragile en 2e mi-temps", "Accélérer après la pause")),
    "xg_pour_6": ("xG qu'ils créent après la 75e minute, par match",
                  ("Dangereux en fin de match", "Fermer le match, attention aux CPA"),
                  ("Peu dangereux en fin de match", "Piste : on peut prendre plus de risques en fin de match")),
    "xg_contre_6": ("xG qu'ils concèdent après la 75e minute, par match",
                    ("Défense qui tient en fin de match", "Ne pas attendre la fin pour accélérer"),
                    ("Défense qui craque après la 75e", "Garder du jus pour la fin")),
    "xg_pour_1": ("xG qu'ils créent dans le premier quart d'heure, par match",
                  ("Démarrent fort en attaque", "Être prêts dès le coup d'envoi"),
                  ("Démarrent lentement en attaque", "Frapper fort d'entrée")),
    "xg_contre_1": ("xG qu'ils concèdent dans le premier quart d'heure, par match",
                    ("Défense solide en début de match", "Pas de panique si ça bloque au début"),
                    ("Défense fragile en début de match", "Mettre l'intensité d'entrée")),
    "sorties_aeriennes_match": ("sorties aériennes de leur gardien (ballons captés ou boxés), par match",
                                ("Gardien qui sort beaucoup", "Centres tendus, entre lui et ses défenseurs"),
                                ("Gardien qui reste sur sa ligne", "Centres au point de penalty, on attaque le ballon")),
    "balayeur_match": ("sorties de leur gardien hors de sa surface, par match",
                       ("Gardien qui sort loin de son but", "Frapper de loin quand il est avancé"),
                       ("Gardien qui reste dans son but", "Profondeur dans le dos des centraux")),
}


def items_page(page, n=3):
    """
    Les n indicateurs les plus atypiques d'une page parmi les clubs comparés : dicts avec la famille (menace,
    force, faille, faiblesse, style, norme), la valeur, le rang, la conclusion et la consigne.
    """
    choix = []
    for cle in CANDIDATS_PAGES.get(page, []):
        pos = position(cle, EQUIPE)
        if pos is None or (cle not in LECTURES and cle not in TEXTES_RESUME):
            continue
        choix.append((abs(pos["q"] - 0.5), cle, pos))
    # Pas deux fois la même idée (ex. « xG sur centres » et « xG par centre ») : une famille = une carte
    famille = {"xg_centre_match": "centres", "xg_par_centre": "centres", "centres_reussis_pct": "centres",
               "xg_tete_match": "tete", "pct_aeriens_off_gagnes": "tete", "xg_tete_concede_match": "tete_c",
               "pct_aeriens_surface_gagnes": "tete_c", "aeriens_surface_perdus_match": "tete_c",
               "xg_cpa_match": "cpa", "pct_xg_cpa": "cpa", "pct_buts_cpa": "cpa",
               "xg_cpa_concede_match": "cpa_c", "pct_buts_encaisses_cpa": "cpa_c",
               "pct_xg_concede_dernier_quart": "fin_c", "xg_contre_6": "fin_c",
               "recup_tir_match": "recup", "xg_recup15_match": "recup", "contres_tir_match": "recup",
               "xg_perte15_concede_match": "perte", "tirs_concedes_contre_match": "perte",

               "pct_xg_cree_dernier_quart": "fin_p", "xg_pour_6": "fin_p",
               "xg_match": "volume", "tirs_match": "volume", "buts_pour_match": "volume",
               "xg_concede_match": "volume_c", "tirs_concedes_match": "volume_c", "buts_contre_match": "volume_c"}
    retenus, vus = [], set()
    for t_ in sorted(choix, key=lambda t_: -t_[0]):
        f_ = famille.get(t_[1], t_[1])
        if f_ not in vus:
            vus.add(f_)
            retenus.append(t_)
    items = []
    for ecart_, cle, pos in retenus[:n]:
        lib, unite, d, sens = info_cle(cle)
        fort, faible = (LECTURES[cle][4:6] if cle in LECTURES else TEXTES_RESUME[cle][4:6])
        if cle in CLAIRS:                     # texte clair : ce qui est compté + attaque / défense précisée
            lib, fort, faible = CLAIRS[cle]
        n, s_ = pos["n"], pos["serie"]
        fam = famille_indicateur(cle, pos)
        if fam == "norme":                    # ni force ni faille : on le dit plutôt que d'en faire une conclusion
            rang = (f"{int((s_ > pos['v']).sum() + 1)}e / {n}" if sens == 0 else pos["rang"].replace(" sur ", " des "))
            ton, concl, cons = "norme", f"Dans la moyenne des {n} clubs", "Pas un levier prioritaire"
        elif sens == 0:
            r_haut = int((s_ > pos["v"]).sum() + 1)
            haut = pos["q"] >= 0.5
            rang = f"{r_haut}e plus haut / {n}" if haut else f"{n - r_haut + 1}e plus bas / {n}"
            ton, (concl, cons) = "style", (fort if haut else faible)
        else:
            bon = pos["q"] >= 0.5
            rang = pos["rang"].replace(" sur ", " des ").replace("le meilleur des", "1er des").replace("le pire des", "dernier des")
            ton, (concl, cons) = fam, (fort if bon else faible)
            if fam == "faiblesse" and not cons.startswith("Piste"):
                cons = f"Piste : {cons[0].lower()}{cons[1:]}"
        items.append({"cle": cle, "ton": ton, "valeur": val_txt(cle, pos["v"]), "rang": rang, "lib": lib,
                      "concl": concl, "cons": cons, "fiab": fiab_de(cle), "pos": pos, "sens": sens, "ecart": ecart_,
                      "page": page})
    return items


def cartes_indicateurs(page):
    """Les 3 indicateurs les plus atypiques de la page, au format carte du Résumé."""
    return [carte_resume(i["ton"], i["valeur"], i["rang"], i["lib"], i["concl"], i["cons"], i["fiab"],
                         frise_html(i["pos"], i["sens"], TON_RESUME[i["ton"]][0])) for i in items_page(page)]


def cartes_joueurs_cles():
    """Page Joueurs clés : les 3 joueurs (menace, moteur, maillon faible), consigne concrète pour chacun."""
    return [carte_resume(i["ton"], i["valeur"], i["rang"], i["lib"], i["concl"].split(" : ")[0], i["cons"], "ok",
                         haut_ind=46) for i in items_joueurs()]

def fin_page():
    """Remplit le Résumé (cadre doré) : 3 colonnes « 1 indicateur → 1 conclusion → 1 consigne »."""
    if ETAT.get("haut") is None:
        return
    page = ETAT["page"]
    try:
        if page == 10:
            cartes = cartes_joueurs_cles()
        elif page == 13:
            cartes = [carte_resume(i["ton"], i["valeur"], i["rang"], i["lib"], i["concl"], i["cons"], i["fiab"])
                      for i in items_gardien()]
        else:
            cartes = cartes_indicateurs(page)
    except Exception as erreur:
        cartes = []
        st.caption(f"Résumé indisponible : {erreur}")
    with ETAT["haut"]:
        if cartes:
            grille = "".join(f"<div>{c_}</div>" for c_ in cartes)
            st.markdown(
                f'<div style="border:3px solid {OR_RESUME};background:{FOND_RESUME};border-radius:12px;'
                f'padding:0 0 10px 0;margin:6px 0 8px 0;overflow:hidden">'
                f'<div style="background:{OR_RESUME};color:#fff;padding:6px 14px;font-weight:800;font-size:17px">'
                f'★ RÉSUMÉ <span style="font-weight:400;font-size:13px;opacity:0.95"> · 1 indicateur → 1 conclusion → '
                f'1 consigne · ' + ("les 3 joueurs à connaître" if page == 10 else
                                     f"le gardien ({nom_court(gardien_principal())})" if page == 13 else
                                     f"les 3 points où {EQUIPE} se distingue le plus des {NB_EQUIPES} clubs")
                + '</span><div style="font-weight:600;font-size:11.5px;margin-top:2px">'
                + " ".join(f'<span style="background:#fff;color:{TON_RESUME[k][0]};border-radius:4px;padding:0 6px;'
                           f'margin-right:4px">{TON_RESUME[k][2]}</span>{d_}'
                           for k, d_ in (("menace", "ils peuvent marquer"), ("force", "ils peuvent nous bloquer"),
                                         ("faille", "on peut marquer"), ("faiblesse", "moins bons, pas une consigne")))
                + '</div></div>'
                f'<div style="display:grid;grid-template-columns:repeat({len(cartes)},1fr);gap:12px;padding:10px 12px 0 12px">'
                f'{grille}</div></div>', unsafe_allow_html=True)
        if ETAT["ids"]:
            with st.expander("Les indicateurs ★ habituels de l'onglet (fiche complète)"):
                rangee(ETAT["ids"])
    ETAT["haut"] = None


def zone_n1(c):
    """Zone la plus visée (hors ballons joués courts) : (« premier poteau », 34)."""
    z = c[c["zone"] != "Court / en retrait"]["zone"].value_counts(normalize=True) * 100
    return (z.index[0].lower(), z.iloc[0]) if len(z) else (None, 0)


def bandeau_cote(texte, couleur=None):
    """Bandeau d'une sous-partie (un côté, la dernière passe…) : même couleur que les autres bandeaux."""
    st.markdown(f'<div class="cote" style="background:{COUL_BANDEAU}">{texte}</div>', unsafe_allow_html=True)


# =====================================================================================
# 7. PAGES
# =====================================================================================

# =====================================================================================
# 6 bis. AIDE À LA DÉCISION (page Synthèse)
# =====================================================================================
NOUS_EQ = META.get("adversaire_du_match", "Marseille")          # notre équipe (le staff qui lit le rapport)
SIGLE_NOUS = SIGLES.get(NOUS_EQ, NOUS_EQ[:3].upper())

# clé : (libellé court, unité, décimales, sens, (titre si FORCE, consigne), (titre si FAIBLESSE, consigne))
#   sens = +1 si une valeur haute est bonne pour l'équipe, -1 si une valeur basse est bonne.
LECTURES = {
    "xg_match": ("xG créés / match", "", 2, +1,
                 ("Attaque qui crée beaucoup", "Rester compact, ne pas se découvrir"),
                 ("Attaque peu productive", "Défendre haut, oser prendre des risques")),
    "passes_surface_match": ("passes réussies dans la surface / match", "", 1, +1,
                             ("Ils jouent dans la surface", "Milieux qui redescendent dans la surface"),
                             ("Ils entrent peu dans la surface", "Bloc bas compact : les forcer à frapper de loin")),
    "xg_centre_match": ("xG sur centres / match", "", 2, +1,
                        ("Dangereux sur centres", "Fermer le centreur, doubler le 2e poteau"),
                        ("Centres sans danger", "Les laisser centrer, protéger l'axe")),
    "xg_tete_match": ("xG de la tête / match", "", 2, +1,
                      ("Dangereux de la tête", "Nos meilleurs joueurs de tête sur leurs cibles"),
                      ("Aucun danger de la tête", "Pas de sur-marquage aérien nécessaire")),
    "xg_recup15_match": ("xG dans les 15 s après récupération / match", "", 2, +1,
                         ("Tranchants en transition", "Sécuriser la perte : 2 joueurs derrière le ballon"),
                         ("Aucun danger à la récupération", "Attaquer en nombre, latéraux hauts")),
    "xg_cpa_match": ("xG sur coups de pied arrêtés / match", "", 2, +1,
                     ("Menace sur CPA", "Zéro faute évitable autour de la surface"),
                     ("CPA inoffensifs", "Zone simple + 2 joueurs devant pour contrer")),
    "xg_axe_match": ("xG dans l'axe du but / match", "", 2, +1,
                     ("Dangereux dans l'axe", "Centraux qui restent dans l'axe"),
                     ("Peu de danger dans l'axe", "Serrer l'intérieur, les pousser sur les côtés")),
    "recup_hautes_match": ("récupérations dans nos 40 m / match", "", 1, +1,
                           ("Pressing haut qui récupère", "Relance longue ou vers les côtés, pas d'axe court"),
                           ("Ils récupèrent bas", "Construire court et calmement")),
    "buts_moins_xg": ("buts − xG (saison)", "", 1, +1,
                      ("Finition au-dessus du lot", "Limiter les tirs, même de loin"),
                      ("Ils gâchent leurs occasions", "Un match fermé les pénalise")),
    "xg_concede_match": ("xG concédés / match", "", 2, -1,
                         ("Défense qui concède peu", "Patience : soigner CPA et frappes"),
                         ("Défense qui concède beaucoup", "Les attaquer d'entrée")),
    "passes_surface_concedees_match": ("passes adverses réussies dans leur surface / match", "", 1, -1,
                                       ("Surface verrouillée", "Centres en retrait et 2es ballons"),
                                       ("Défense perméable dans la surface", "Combiner court, appels dans la surface")),
    "xg_centre_concede_match": ("xG concédés sur centres / match", "", 2, -1,
                                ("Solides sur centres", "Chercher le jeu au sol"),
                                ("Fragiles sur centres", "Attaquer les côtés et centrer")),
    "xg_tete_concede_match": ("xG concédés de la tête / match", "", 2, -1,
                              ("Solides de la tête", "Éviter les centres aériens"),
                              ("Fragiles de la tête", "Centres aériens sur notre meilleur joueur de tête")),
    "pct_aeriens_surface_gagnes": ("duels aériens gagnés dans leur surface", " %", 0, +1,
                                   ("Maîtres de leur surface dans les airs", "Centres au sol plutôt qu'aériens"),
                                   ("Perdent les duels dans leur surface", "Centres aériens : on gagne les duels")),
    "xg_perte15_concede_match": ("xG concédés dans les 15 s après une perte / match", "", 2, -1,
                                 ("Bien replacés à la perte", "Inutile de forcer la transition"),
                                 ("Lents à se replacer après la perte", "À la récup : 1re passe vers l'avant")),
    "xg_cpa_concede_match": ("xG concédés sur CPA / match", "", 2, -1,
                             ("Solides sur CPA", "Ne pas compter sur les CPA"),
                             ("Fragiles sur CPA", "Provoquer corners et fautes")),
    "xg_axe_concede_match": ("xG concédés dans l'axe du but / match", "", 2, -1,
                             ("Axe du but fermé", "Contourner par les côtés"),
                             ("Axe du but perméable", "Attaquer l'axe, frapper dans la surface")),
    "pertes_tiers_def_match": ("ballons perdus dans leur tiers défensif / match", "", 1, -1,
                               ("Relance propre", "Fermer les lignes de passe sans presser haut"),
                               ("Perdent des ballons près de leur but", "Presser haut leur relance")),
    "tirs_concedes_contre_match": ("tirs concédés en contre-attaque / match", "", 1, -1,
                                   ("Bien protégés en contre", "Attaquer placé"),
                                   ("Exposés en contre-attaque", "Chercher la contre-attaque")),
    "pct_xg_concede_dernier_quart": ("des xG concédés le sont après la 75e", " %", 0, -1,
                                     ("Solides en fin de match", "Ne pas attendre la fin pour accélérer"),
                                     ("Craquent en fin de match", "Garder de l'énergie pour les 15 dernières min")),
}

TEXTES_GARDIEN = {
    "sorties_aeriennes_match": ("sorties aériennes (captées ou boxées) / match", "", 1, 0,
                                ("Gardien qui sort beaucoup", "Centres tendus, entre lui et ses défenseurs"),
                                ("Gardien sur sa ligne", "Centres au point de penalty, on attaque le ballon")),
    "balayeur_match": ("sorties hors de sa surface / match", "", 1, 0,
                       ("Gardien libéro", "Frapper de loin quand il est avancé"),
                       ("Reste dans son but", "Profondeur dans le dos des centraux")),
}
# Résumé des pages : (libellé, unité, décimales, sens, (conclusion, consigne) si le Celta est BON,
# (conclusion, consigne) s'il est MAUVAIS). sens 0 = style : « bon » = valeur haute. Consignes pour l'OM.
TEXTES_RESUME = {
    **TEXTES_GARDIEN,
    "pct_arrets": ("des tirs cadrés arrêtés par le gardien", " %", 0, +1,
                   ("Gardien décisif", "Frapper fort et placé, pas de loin"),
                   ("Gardien fragile", "Cadrer souvent, frapper vite")),
    "pct_aeriens_gagnes": ("duels aériens gagnés (tout le terrain)", " %", 0, +1,
                           ("Dominent les duels aériens", "Éviter le jeu long sur eux"),
                           ("Perdent les duels aériens", "Jeu long et 2es ballons")),
    "pct_Axe": ("des actions du dernier tiers dans l'axe", " %", 0, 0,
                ("Attaquent beaucoup par l'axe", "Milieu compact, fermer l'axe"),
                ("Attaquent peu par l'axe", "Défendre les côtés en priorité")),
    "points_5": ("points sur les 5 derniers matchs", "", 0, +1, ("En forme", "Les prendre au sérieux d'entrée"),
                 ("En manque de résultats", "Les bousculer tôt : le doute s'installe")),
    "buts_pour_match": ("buts marqués / match", "", 1, +1, ("Marquent beaucoup", "Concentration sur chaque action"),
                        ("Marquent peu", "Un but d'avance peut suffire")),
    "buts_contre_match": ("buts encaissés / match", "", 1, -1, ("Encaissent peu", "Être patients, user le bloc"),
                          ("Encaissent beaucoup", "Les attaquer d'entrée")),
    "field_tilt": ("des passes du dernier tiers (field tilt)", " %", 0, +1,
                   ("Dominent le territoire", "Bloc médian, contre rapide"),
                   ("Peu présents chez l'adversaire", "Les enfermer dans leur camp")),
    "possession": ("de possession estimée", " %", 0, 0, ("Aiment garder le ballon", "Presser pour casser leur rythme"),
                   ("Laissent le ballon", "Construire patiemment")),
    "relances_courtes_pct": ("de relances courtes du gardien", " %", 0, 0,
                             ("Relance courte au sol", "Presser la 1re passe"),
                             ("Relance longue", "Gagner le 1er duel et le 2e ballon")),
    "passes_prog_match": ("passes progressives / match", "", 0, +1,
                          ("Progressent vite vers l'avant", "Couper les passes verticales"),
                          ("Progressent peu", "Presser au milieu, ils jouent à plat")),
    "entrees_surface_match": ("entrées dans la surface / match", "", 1, +1,
                              ("Entrent souvent dans la surface", "Défendre la zone de vérité"),
                              ("Entrent peu dans la surface", "Bloc compact, frappes de loin")),
    "entrees_suivies_tir_pct": ("entrées dans la surface suivies d'un tir", " %", 0, +1,
                                ("Entrent et frappent vite", "Fermer le tireur dès l'entrée"),
                                ("Entrent sans frapper", "Défendre debout, sans plonger")),
    "centres_match": ("centres / match", "", 1, 0, ("Équipe de centres", "Fermer les côtés, doubler le 2e poteau"),
                      ("Centrent peu", "Serrer l'axe")),
    "centres_reussis_pct": ("des centres réussis", " %", 0, +1, ("Centres précis", "Empêcher le centre à la source"),
                            ("Centres imprécis", "Laisser centrer, gagner le duel")),
    "xg_par_centre": ("xG par centre", "", 3, +1, ("Chaque centre est dangereux", "Fermer le centreur en priorité"),
                      ("Centres peu dangereux", "Laisser centrer, protéger l'axe")),
    "tirs_match": ("tirs / match", "", 1, +1, ("Tirent beaucoup", "Bloquer les frappes"),
                   ("Tirent peu", "Un tir peut décider : vigilance")),
    "xg_par_tir": ("xG par tir", "", 2, +1, ("Tirs de qualité", "Fermer les zones de frappe proches"),
                   ("Tirs de loin, peu dangereux", "Les laisser frapper de loin")),
    "pct_tirs_surface": ("des tirs pris dans la surface", " %", 0, +1, ("Frappent dans la surface", "Protéger la surface"),
                         ("Frappent souvent de loin", "Ne pas plonger, contrer la frappe")),
    "pct_xg_cpa": ("de leurs xG viennent des CPA", " %", 0, 0, ("Dépendants des CPA", "Zéro faute évitable"),
                   ("Peu de danger sur CPA", "Défendre les CPA sans sur-marquage")),
    "contres_tir_match": ("contre-attaques jusqu'au tir / match", "", 1, +1,
                          ("Contre-attaquent souvent", "2 joueurs derrière le ballon"),
                          ("Contre-attaquent peu", "Monter en nombre")),
    "recup_tir_match": ("récupérations suivies d'un tir ≤ 15 s / match", "", 1, +1,
                        ("Récupération → tir rapide", "Sécuriser nos pertes"),
                        ("Lents après la récupération", "Contre-presser sans crainte")),
    "ppda": ("PPDA (bas = pressing intense)", "", 1, -1, ("Pressing intense", "Relancer long ou par les côtés"),
             ("Pressing peu intense", "Construire court et calmement")),
    "hauteur_def_m": ("hauteur moyenne des actions défensives", " m", 0, 0, ("Défendent haut", "Jouer dans leur dos"),
                      ("Défendent bas", "Patience, jeu entre les lignes")),
    "tirs_concedes_match": ("tirs concédés / match", "", 1, -1, ("Concèdent peu de tirs", "Chaque occasion compte"),
                            ("Concèdent beaucoup de tirs", "Multiplier les frappes")),
    "xg_par_tir_concede": ("xG par tir concédé", "", 2, -1, ("Ne laissent que des tirs lointains", "Chercher le tir dans la surface"),
                           ("Laissent des tirs dangereux", "Attaquer la surface")),
    "pct_xg_axe_concede": ("des xG concédés dans l'axe du but", " %", 0, -1, ("Axe protégé", "Contourner par les côtés"),
                           ("Axe du but perméable", "Attaquer l'axe, frapper dans la surface")),
    "aeriens_surface_perdus_match": ("duels aériens perdus dans leur surface / match", "", 1, -1,
                                     ("Peu de duels perdus dans leur surface", "Centres au sol plutôt qu'aériens"),
                                     ("Perdent des duels dans leur surface", "Centres aériens dans la surface")),
    "corners_match": ("corners / match", "", 1, 0, ("Obtiennent beaucoup de corners", "Défendre sans concéder de corner"),
                      ("Obtiennent peu de corners", "Peu de volume à défendre")),
    "pct_aeriens_off_gagnes": ("duels aériens gagnés dans le dernier tiers", " %", 0, +1,
                               ("Gagnent les duels aériens devant", "Nos meilleurs de tête au marquage"),
                               ("Perdent les duels aériens devant", "Jouer le duel, pas de sur-marquage")),
    "pct_buts_cpa": ("de leurs buts sur CPA", " %", 0, 0, ("Marquent beaucoup sur CPA", "Zéro faute évitable"),
                     ("Marquent peu sur CPA", "Défendre les CPA simplement")),
    "premier_ballon_pct": ("1er ballon gagné sur corner subi", " %", 0, +1,
                           ("Gagnent le 1er ballon sur corner", "Viser le 2e ballon et le retrait"),
                           ("Perdent le 1er ballon sur corner", "Corners aériens au premier poteau")),
    "pct_buts_encaisses_cpa": ("des buts encaissés sur CPA", " %", 0, -1, ("Encaissent peu sur CPA", "Ne pas compter sur les CPA"),
                               ("Encaissent beaucoup sur CPA", "Provoquer corners et fautes")),
    "pct_xg_concede_2e_mt": ("des xG concédés en 2e mi-temps", " %", 0, -1,
                             ("Solides en 2e mi-temps", "Faire la différence avant la pause"),
                             ("Plus fragiles en 2e mi-temps", "Accélérer après la pause")),
    "pct_xg_cree_dernier_quart": ("de leurs xG créés après la 75e", " %", 0, +1,
                                  ("Poussent en fin de match", "Garder des forces pour la fin"),
                                  ("S'éteignent en fin de match", "Finir fort, changements offensifs")),
    "xg_pour_6": ("xG créés après la 75e / match", "", 2, +1, ("Dangereux en fin de match", "Fermer le match, CPA compris"),
                  ("Peu dangereux en fin de match", "Prendre des risques en fin de match")),
    "xg_contre_6": ("xG concédés après la 75e / match", "", 2, -1, ("Tiennent en fin de match", "Ne pas attendre la fin"),
                    ("Craquent après la 75e", "Garder du jus pour la fin")),
    "xg_contre_1": ("xG concédés dans le 1er quart d'heure / match", "", 2, -1,
                    ("Démarrent bien les matchs", "Pas de panique si ça bloque"),
                    ("Entrent mal dans les matchs", "Mettre l'intensité d'entrée")),
    "xg_pour_1": ("xG créés dans le 1er quart d'heure / match", "", 2, +1,
                  ("Démarrent fort", "Être prêts dès le coup d'envoi"),
                  ("Démarrent lentement", "Frapper fort d'entrée")),
}
# Indicateurs candidats de chaque page : le Résumé garde les 3 où le Celta est le plus ATYPIQUE parmi les clubs
CANDIDATS_PAGES = {
    1: ["points_5", "buts_moins_xg", "xg_match", "xg_concede_match", "buts_pour_match", "buts_contre_match"],
    2: ["field_tilt", "possession", "relances_courtes_pct", "passes_prog_match", "pertes_tiers_def_match",
        "recup_hautes_match", "pct_aeriens_gagnes"],
    3: ["pct_Axe", "entrees_surface_match", "entrees_suivies_tir_pct", "centres_match", "centres_reussis_pct",
        "passes_surface_match", "xg_centre_match", "xg_par_centre"],
    4: ["tirs_match", "xg_match", "xg_par_tir", "pct_tirs_surface", "xg_tete_match", "xg_axe_match", "buts_moins_xg",
        "pct_xg_cpa"],
    5: ["contres_tir_match", "recup_tir_match", "xg_recup15_match", "tirs_concedes_contre_match",
        "xg_perte15_concede_match", "pertes_tiers_def_match"],
    6: ["ppda", "recup_hautes_match", "hauteur_def_m"],
    7: ["pct_arrets", "xg_concede_match", "tirs_concedes_match", "xg_par_tir_concede", "passes_surface_concedees_match",
        "xg_centre_concede_match", "xg_tete_concede_match", "pct_xg_axe_concede", "pct_aeriens_surface_gagnes"],
    8: ["xg_cpa_match", "corners_match", "pct_xg_cpa", "pct_buts_cpa", "pct_aeriens_off_gagnes", "xg_tete_match"],
    9: ["xg_cpa_concede_match", "premier_ballon_pct", "pct_buts_encaisses_cpa", "pct_aeriens_surface_gagnes",
        "xg_tete_concede_match", "aeriens_surface_perdus_match"],
    11: ["pct_xg_concede_dernier_quart", "pct_xg_cree_dernier_quart", "pct_xg_concede_2e_mt", "xg_pour_6", "xg_contre_6",
         "xg_pour_1", "xg_contre_1"],
}


# Libellés des indicateurs secondaires (dépliants)
DETAILS = {
    "centres_match_tous": ("centres / match", "", 1, +1), "xg_par_centre": ("xG par centre", "", 3, +1),
    "buts_centre": ("buts sur centre (saison)", "", 0, +1),
    "centres_concedes_match": ("centres adverses / match", "", 1, -1),
    "xg_par_centre_concede": ("xG concédé par centre adverse", "", 3, -1),
    "buts_centre_concedes": ("buts encaissés sur centre (saison)", "", 0, -1),
    "pct_aeriens_off_gagnes": ("duels aériens gagnés dans le dernier tiers", " %", 0, +1),
    "aeriens_off_gagnes_match": ("duels aériens gagnés dans le dernier tiers / match", "", 1, +1),
    "buts_tete": ("buts de la tête (saison)", "", 0, +1),
    "pct_aeriens_surface_gagnes": ("duels aériens gagnés dans sa surface", " %", 0, +1),
    "aeriens_surface_perdus_match": ("duels aériens perdus dans sa surface / match", "", 1, -1),
    "buts_tete_concedes": ("buts encaissés de la tête (saison)", "", 0, -1),
    "entrees_surface_match": ("entrées dans la surface / match", "", 1, +1),
    "recup_tir_match": ("récupérations suivies d'un tir ≤ 15 s / match", "", 1, +1),
    "pct_buts_axe": ("des buts marqués dans l'axe", " %", 0, +1),
    "pct_buts_axe_concedes": ("des buts encaissés dans l'axe", " %", 0, -1),
    "pct_xg_axe_concede": ("des xG concédés dans l'axe", " %", 0, -1),
    "corners_match": ("corners / match", "", 1, +1), "pct_buts_cpa": ("des buts sur CPA", " %", 0, +1),
    "premier_ballon_pct": ("1er ballon gagné sur corner subi", " %", 0, +1),
    "pct_buts_encaisses_cpa": ("des buts encaissés sur CPA", " %", 0, -1),
    "ppda": ("PPDA (bas = pressing intense)", "", 1, -1),
    "relances_courtes_pct": ("relances courtes du gardien", " %", 0, 0),
    "contres_tir_match": ("contre-attaques jusqu'au tir / match", "", 1, +1),
    "xg_pour_6": ("xG créés après la 75e / match", "", 2, +1),
    "xg_contre_6": ("xG concédés après la 75e / match", "", 2, -1),
    "pct_xg_cree_dernier_quart": ("des xG créés après la 75e", " %", 0, +1),
}

# Duels : (clé attaque, clé défense, thème, consigne si MENACE pour nous, consigne si ARME pour nous,
#          détails attaque, détails défense)
DUELS = [
    ("xg_centre_match", "xg_centre_concede_match", "Centres",
     "Fermer le centreur, doubler le 2e poteau", "Attaquer les côtés : 2 dans la surface + 1 en retrait",
     ["centres_match_tous", "xg_par_centre", "buts_centre"],
     ["centres_concedes_match", "xg_par_centre_concede", "buts_centre_concedes"]),
    ("xg_tete_match", "xg_tete_concede_match", "Jeu de tête",
     "Nos meilleurs de la tête sur leurs cibles", "Centres aériens sur notre meilleur joueur de tête",
     ["pct_aeriens_off_gagnes", "aeriens_off_gagnes_match", "buts_tete"],
     ["pct_aeriens_surface_gagnes", "aeriens_surface_perdus_match", "buts_tete_concedes"]),
    ("passes_surface_match", "passes_surface_concedees_match", "Jeu dans la surface",
     "Milieux qui redescendent dans la surface", "Combiner court, appels dans la surface",
     ["entrees_surface_match"], []),
    ("xg_recup15_match", "xg_perte15_concede_match", "Transitions",
     "Jamais les 2 latéraux hauts ensemble", "À la récup : 1re passe vers l'avant",
     ["recup_tir_match"], ["pertes_tiers_def_match"]),
    ("xg_axe_match", "xg_axe_concede_match", "Axe du but",
     "Centraux dans l'axe, sentinelle devant", "Attaquer l'axe, frapper dans la surface",
     ["pct_buts_axe"], ["pct_buts_axe_concedes", "pct_xg_axe_concede"]),
    ("xg_cpa_match", "xg_cpa_concede_match", "Coups de pied arrêtés",
     "Zéro faute évitable autour de la surface", "Provoquer corners et fautes",
     ["corners_match", "pct_buts_cpa"], ["premier_ballon_pct", "pct_buts_encaisses_cpa"]),
    ("recup_hautes_match", "pertes_tiers_def_match", "Pressing haut",
     "Relance longue, pas d'axe court", "Presser haut leur relance",
     ["ppda"], ["relances_courtes_pct"]),
    ("contres_tir_match", "tirs_concedes_contre_match", "Contre-attaques",
     "3 joueurs derrière le ballon", "Chercher la contre-attaque", [], []),
    ("pct_xg_cree_dernier_quart", "pct_xg_concede_dernier_quart", "Fin de match",
     "Gérer les efforts : finir à 11 concentrés", "Accélérer après la 75e : ils craquent",
     ["xg_pour_6"], ["xg_contre_6"]),
]


def info_cle(cle):
    """(libellé, unité, décimales, sens) d'un indicateur."""
    if cle in LECTURES:
        return LECTURES[cle][:4]
    if cle in TEXTES_RESUME:
        return TEXTES_RESUME[cle][:4]
    return DETAILS.get(cle, (cle, "", 2, +1))


def sens_de(cle):
    return info_cle(cle)[3]


def position(cle, equipe):
    """Valeur, médiane, qualité q (0 = la pire, 1 = la meilleure selon le sens) et rang d'une équipe."""
    if CMP is None or cle not in CMP.columns:
        return None
    s = CMP.set_index("equipe")[cle].dropna()
    if equipe not in s.index or len(s) < 6:
        return None
    v, n, sens = s[equipe], len(s), sens_de(cle) or 1
    mieux = (s > v).sum() if sens > 0 else (s < v).sum()
    q = 1 - (mieux + ((s == v).sum() - 1) / 2) / (n - 1)
    rm, rp = mieux + 1, n - mieux
    rang = (("le meilleur" if rm == 1 else f"{rm}e meilleur") if q >= 0.5 else ("le pire" if rp == 1 else f"{rp}e pire"))
    return {"v": v, "med": s.median(), "q": q, "n": n, "rang": f"{rang} sur {n}", "serie": s}


def val_txt(cle, v):
    lib, unite, d, _ = info_cle(cle)
    return f"{fmt(v, d)}{unite}"


def jauge(cle, equipe, couleur, etiquette=None):
    """Une ligne = les clubs comparés (points gris) ; l'équipe en gros avec sa valeur ; trait = médiane. À droite = le mieux."""
    pos = position(cle, equipe)
    if pos is None:
        return
    if etiquette:
        st.markdown(f'<div style="font-size:11.5px;color:{TEXTE};margin:2px 0 -14px 0">{etiquette}</div>',
                    unsafe_allow_html=True)
    s, sens = pos["serie"], sens_de(cle) or 1
    fig, ax = plt.subplots(figsize=(3.6, 0.46))
    ax.scatter(s.values, np.zeros(len(s)), s=14, color="#D5D9D0", zorder=2)
    ax.plot([s.median()] * 2, [-0.5, 0.5], color=GRIS, lw=1, ls=":", zorder=1)
    ax.text(s.median(), -0.6, "méd.", ha="center", va="top", fontsize=6.5, color=GRIS)
    ax.scatter([pos["v"]], [0], s=140, color=couleur, edgecolors="white", lw=1.5, zorder=3)
    ax.text(pos["v"], 0.55, val_txt(cle, pos["v"]), ha="center", va="bottom", fontsize=9, fontweight="bold",
            color=couleur, zorder=4)
    ax.set_ylim(-1.2, 1.5)
    ax.set_yticks([])
    ax.set_xticks([])
    if sens < 0:
        ax.invert_xaxis()
    for c in ("top", "right", "left", "bottom"):
        ax.spines[c].set_visible(False)
    fig.subplots_adjust(left=0.03, right=0.97, top=1, bottom=0)
    afficher(fig)


def jauge_duel(lignes, couleur):
    """Deux jauges empilées dans une seule image : [(clé, équipe, étiquette), (clé, équipe, étiquette)]."""
    fig, axes = plt.subplots(len(lignes), 1, figsize=(3.6, 0.62 * len(lignes)))
    for ax, (cle, equipe, etiquette) in zip(np.atleast_1d(axes), lignes):
        pos = position(cle, equipe)
        ax.set_yticks([])
        ax.set_xticks([])
        for c in ("top", "right", "left", "bottom"):
            ax.spines[c].set_visible(False)
        if pos is None:
            continue
        s_, sens = pos["serie"], sens_de(cle) or 1
        ax.scatter(s_.values, np.zeros(len(s_)), s=14, color="#D5D9D0", zorder=2)
        ax.plot([s_.median()] * 2, [-0.5, 0.5], color=GRIS, lw=1, ls=":", zorder=1)
        ax.scatter([pos["v"]], [0], s=130, color=couleur, edgecolors="white", lw=1.5, zorder=3)
        ax.text(pos["v"], 0.5, val_txt(cle, pos["v"]), ha="center", va="bottom", fontsize=8.5, fontweight="bold",
                color=couleur, zorder=4)
        ax.set_ylim(-0.9, 2.6)
        if sens < 0:
            ax.invert_xaxis()
        ax.text(0.0, 1.0, etiquette, transform=ax.transAxes, ha="left", va="top", fontsize=7.5, color=TEXTE)
    fig.subplots_adjust(left=0.02, right=0.98, top=1, bottom=0, hspace=0.05)
    afficher(fig)


def entete_carte(titre_, sous, couleur):
    st.markdown(f'<div style="border-left:5px solid {couleur};padding:2px 0 0 8px;margin-top:6px">'
                f'<div style="font-size:15.5px;font-weight:800;color:{couleur};line-height:1.15">{titre_}</div>'
                f'<div style="font-size:11.5px;color:{GRIS}">{sous}</div></div>', unsafe_allow_html=True)


def consigne(texte, couleur):
    st.markdown(f'<div style="font-size:13px;font-weight:700;color:{TEXTE};background:#F3F5F1;'
                f'border-left:4px solid {couleur};padding:3px 8px;margin:-6px 0 2px 0">→ {texte}</div>',
                unsafe_allow_html=True)


def ligne_detail(equipe, cle):
    pos = position(cle, equipe)
    if pos is None:
        return ""
    lib = info_cle(cle)[0]
    rang = f" · {pos['rang']}" if sens_de(cle) else ""
    return f"- **{equipe}** : {val_txt(cle, pos['v'])} {lib} (médiane {val_txt(cle, pos['med'])}{rang})"


FIAB_CLE = {"xg_centre_match": "approx", "xg_centre_concede_match": "approx", "xg_recup15_match": "approx",
            "xg_perte15_concede_match": "approx", "pertes_tiers_def_match": "approx"}


def fiab_de(*cles):
    """Fiabilité la plus prudente parmi plusieurs indicateurs (tout indicateur en xG = estimé, donc orange)."""
    ordre = ["ok", "approx", "doute"]
    return max((FIAB_CLE.get(c, "approx" if "xg" in c.lower() else "ok") for c in cles), key=ordre.index)


def choix_profil(force=True, n=3):
    lignes = [(cle, position(cle, EQUIPE)) for cle in LECTURES]
    lignes = [l for l in lignes if l[1] is not None]
    if force:
        return sorted([l for l in lignes if l[1]["q"] >= 0.70], key=lambda l: -l[1]["q"])[:n]
    return sorted([l for l in lignes if l[1]["q"] <= 0.30], key=lambda l: l[1]["q"])[:n]


def choix_duels(attaquant, defenseur, menace=True, n=3):
    duels = []
    for a, dcle, theme, c_menace, c_arme, det_a, det_d in DUELS:
        pa, pd_ = position(a, attaquant), position(dcle, defenseur)
        if pa is None or pd_ is None:
            continue
        score = 0.6 * (1 - pd_["q"]) + 0.4 * pa["q"]
        niveau = "fort" if score >= 0.72 else ("réel" if score >= 0.58 else "limité")
        duels.append({"score": score, "a": a, "d": dcle, "theme": theme, "consigne": c_menace if menace else c_arme,
                      "det_a": det_a, "det_d": det_d, "pa": pa, "pd": pd_, "niveau": niveau})
    return sorted(duels, key=lambda d: -d["score"])[:n]


def couleur_duel(niveau, menace):
    return ({"fort": ROUGE, "réel": ORANGE, "limité": GRIS} if menace else
            {"fort": VERT, "réel": TEAL, "limité": GRIS})[niveau]


def colonne_profil(choix, force=True):
    couleur = ROUGE if force else VERT
    if not choix:
        st.caption("Aucun indicateur assez marqué.")
    for cle, pos in choix:
        lib, unite, d, sens, (t_fort, c_fort), (t_faible, c_faible) = LECTURES[cle]
        entete_carte(point_fiab(fiab_de(cle), 10) + (t_fort if force else t_faible),
                     f"{lib} · <b>{pos['rang']}</b>", couleur)
        jauge(cle, EQUIPE, couleur)


def colonne_duels(duels, attaquant, defenseur, menace=True):
    if not duels:
        st.info(f"{NOUS_EQ} doit faire partie des clubs comparés (LIGUES_COMPARAISON).")
    for du in duels:
        couleur = couleur_duel(du["niveau"], menace)
        sigle_a, sigle_d = SIGLES.get(attaquant, attaquant[:4]), SIGLES.get(defenseur, defenseur[:4])
        entete_carte(point_fiab(fiab_de(du["a"], du["d"]), 10) + du["theme"],
                     f"{'Menace' if menace else 'Levier'} <b>{du['niveau']}</b> · {round(du['score'] * 100)}/100",
                     couleur)
        jauge_duel([(du["a"], attaquant, f"{sigle_a} en attaque · {du['pa']['rang']}"),
                    (du["d"], defenseur, f"{sigle_d} en défense · {du['pd']['rang']}")], couleur)
        with st.expander("Creuser"):
            st.markdown("\n".join([ligne_detail(attaquant, du["a"])] + [ligne_detail(attaquant, k) for k in du["det_a"]]
                                  + [ligne_detail(defenseur, du["d"])] + [ligne_detail(defenseur, k) for k in du["det_d"]]))
            if du["pa"]["q"] < 0.35 and du["pd"]["q"] < 0.25:
                st.caption(f"Faille marquée {de_nom(defenseur)} : {attaquant} en profite peu d'habitude, "
                           f"mais c'est là que {defenseur} est le plus fragile.")


def de_nom(nom):
    """« de Marseille », « d'Auxerre », « du Celta »."""
    if nom in ARTICLES:
        return ARTICLES[nom]
    return ("d'" + nom) if nom[:1].upper() in "AEIOUYH" else ("de " + nom)


FAMILLES_SWOT = [("force", "FORCES", "ils dominent · peuvent nous bloquer"),
                 ("faiblesse", "FAIBLESSES", "moins bons · pas une consigne de but"),
                 ("faille", "FAILLES DÉFENSIVES", "là où on peut marquer"),
                 ("menace", "MENACES OFFENSIVES", "là où ils peuvent nous marquer")]
THEMES = [(1, "Identité & forme"), (2, "Construction"), (3, "Attaques"), (4, "Finition"), (5, "Transitions"),
          (6, "Pressing"), (7, "Bloc défensif"), (8, "CPA offensifs"), (9, "CPA défensifs"),
          (10, "Joueurs clés"), (11, "Temps forts"), (13, "Gardien")]


def items_joueurs():
    """Les 3 joueurs clés (même choix que l'onglet 10), avec une consigne concrète pour chacun."""
    try:
        cles_, js = joueurs_cles()
    except Exception:
        return []
    items = []
    for role, ton, concl in (("menace", "menace", "Menace n° 1"), ("createur", "force", "Moteur du jeu"),
                             ("faible", "faille", "Maillon faible")):
        nom = cles_.get(role)
        if not nom:
            continue
        ligne, statut = poste_de(nom)
        items.append({"ton": ton, "concl": f"{concl} : {nom_court(nom)}", "cons": consigne_joueur(nom, role, js),
                      "valeur": nom_court(nom), "rang": ", ".join(x_ for x_ in (NOMS_POSTE.get(ligne, ""), statut) if x_),
                      "lib": detail_joueur(nom, role, js), "nom": nom, "page": 10, "ecart": 0.5})
    return items


def pastille(ton, court=False):
    c, fond, lib = TON_RESUME[ton]
    lib = {"FAILLE": "FAILLE", "FAIBLESSE": "FAIBL.", "DANS LA NORME": "NORME"}.get(lib, lib) if court else lib
    return (f'<span style="display:inline-block;min-width:{62 if court else 0}px;text-align:center;font-size:10.5px;'
            f'font-weight:800;color:#fff;background:{c};border-radius:4px;padding:1px 6px;margin-right:6px">{lib}</span>')


def swot_items():
    """Pour chaque famille, les 3 indicateurs les plus marqués de tout le rapport (sans doublon)."""
    pool, vus = [], set()
    for page, _ in THEMES:
        if page in (10, 13):
            continue
        for it in items_page(page, n=6):
            if it.get("cle") in vus or it["ton"] in ("norme", "style"):
                continue
            vus.add(it.get("cle"))
            pool.append(it)
    sortie = {}
    for fam, _, _ in FAMILLES_SWOT:
        choix, textes = [], set()
        for it in sorted([i for i in pool if i["ton"] == fam], key=lambda i: -i["ecart"]):
            if it["concl"] not in textes:
                textes.add(it["concl"])
                choix.append(it)
        sortie[fam] = choix[:3]
    return sortie


def carte_systeme():
    """Mini-terrain du XI type (postes officiels), les 3 joueurs clés entourés de leur couleur."""
    pos, principal = schema_xi(cle_donnees())
    xi = pos[pos["dans_xi"]]
    cles = {it["nom"]: it["ton"] for it in items_joueurs()}
    p_, fig, ax = terrain(taille=(6.2, 4.4))
    for nom in [n_ for n_ in cles if n_ not in xi.index and n_ in pos.index]:     # joueur clé hors XI type
        r = pos.loc[nom]
        x_, y_ = r["x"] - 7, r["y"] + 7
        ax.scatter(x_, y_, s=720, facecolors="none", edgecolors=TON_RESUME[cles[nom]][0], lw=3, ls="--", zorder=4)
        ax.scatter(x_, y_, s=300, color=COULEURS_ROLE.get(r["ligne_poste"], GRIS), edgecolors="white", zorder=5)
        texte_blanc(ax, x_, y_ - 5.5, f"{nom_court(nom)} (remplaçant)", ha="center", va="top", fontsize=8.5,
                    fontweight="bold", color=TON_RESUME[cles[nom]][0], zorder=6)
    for nom, r in xi.iterrows():
        coul = COULEURS_ROLE.get(r["ligne_poste"], GRIS)
        if nom in cles:
            ax.scatter(r["x"], r["y"], s=720, facecolors="none", edgecolors=TON_RESUME[cles[nom]][0], lw=3.5, zorder=4)
        ax.scatter(r["x"], r["y"], s=300, color=coul, edgecolors="white", lw=1.5, zorder=5)
        texte_blanc(ax, r["x"], r["y"] - 5.5, nom_court(nom), ha="center", va="top", fontsize=9.5, fontweight="bold",
                    color=TON_RESUME[cles[nom]][0] if nom in cles else TEXTE, zorder=6)
    afficher(fig)
    return principal


def consignes_match(failles, menaces, forces):
    """3 consignes, un thème (onglet) chacune : d'abord les failles, puis les menaces, puis les forces."""
    sortie, pages = [], set()
    for it in list(failles) + list(menaces) + list(forces):
        if it.get("page") in pages or it["cons"].startswith("Piste"):
            continue
        pages.add(it.get("page"))
        sortie.append(it["cons"])
        if len(sortie) == 3:
            break
    return sortie


# ------------------------------------------------------------------ SYNTHÈSE : composition probable
FICHIER_DISPOS = DOSSIER_BASE / "disponibilites.json"
DISPO_POIDS = {"absent": 0.0, "incertain": 0.5, "limite": 0.75, "retour": 0.8, "ok": 1.0}
DISPO_LIB = {"absent": ("Absents", "#B91C1C"), "incertain": ("Incertains", "#B45309"),
             "limite": ("Temps de jeu limité", "#B45309"), "retour": ("De retour de blessure", "#0369A1")}
CONF_COMPO = {"sur": ("#15803D", "quasi sûr"), "probable": ("#D97706", "probable"), "doute": ("#B91C1C", "à confirmer")}


def lire_dispos():
    """Disponibilités saisies à la main (presse, conférence, convocation) : disponibilites.json."""
    try:
        return json.loads(FICHIER_DISPOS.read_text(encoding="utf-8")) if FICHIER_DISPOS.exists() else {}
    except (OSError, ValueError):
        return {}


def compo_probable(cible=None, n_recents=6):
    """
    XI probable du prochain match : pour chaque case du système le plus utilisé récemment, le joueur au meilleur
    score = forme récente (titularisations et minutes des n derniers matchs, les plus récents et ceux de la même
    compétition comptent plus) + titularisations de la saison, × disponibilité, × habitude du poste (minutes
    passées sur cette case, postes officiels Opta). Affectation optimale (un joueur par case).
    Renvoie (tableau des 11 cases, système, infos).
    """
    from scipy.optimize import linear_sum_assignment
    dispos = lire_dispos()
    cible = cible or dispos.get("competition_du_match", "Europe")
    dossier = DOSSIER_BASE / "toutes"
    if not (dossier / "t1_postes.csv").exists():
        dossier = DOSSIER_DONNEES
    p = charger("t1_postes.csv", dossier)
    m = charger("t1_matchs.csv", dossier).sort_values("date").reset_index(drop=True)
    if "competition" not in m.columns:
        m["competition"] = "Liga"
    statuts = {nom: (v.get("statut", "ok") if isinstance(v, dict) else str(v))
               for nom, v in dispos.get("joueurs", {}).items()}
    rec = m.tail(n_recents).iloc[::-1].reset_index(drop=True)
    poids = {r.game_id: 0.8 ** k * (1.4 if r.competition == cible else 1.0) for k, r in rec.iterrows()}
    pm = p.groupby(["game_id", "player"]).agg(tit=("titulaire", "max"), mn=("minutes", "sum")).reset_index()
    pm["tit"] = pm["tit"].astype(str).str.lower().isin(["true", "1"])
    pm["part"] = np.where(pm["tit"], 1.0, 0.5 * np.minimum(pm["mn"] / 90, 1))
    r_ = pm[pm["game_id"].isin(poids)]
    forme = (r_["part"] * r_["game_id"].map(poids)).groupby(r_["player"]).sum() / sum(poids.values())
    saison = pm[pm["tit"]].groupby("player").size() / max(len(m), 1)
    joueurs = sorted(set(pm["player"].dropna()))
    base = pd.Series({j: (0.7 * forme.get(j, 0) + 0.3 * saison.get(j, 0)) * DISPO_POIDS.get(statuts.get(j, "ok"), 1)
                      for j in joueurs})
    recents = p[p["game_id"].isin(poids)].drop_duplicates("game_id")["systeme"].value_counts()
    systeme = recents.index[0]
    cases = (p[p["systeme"] == systeme].groupby(["profondeur", "largeur"])["minutes"].sum()
             .sort_values(ascending=False).head(11).reset_index())
    total = p.groupby("player")["minutes"].sum()
    hab = np.zeros((len(joueurs), len(cases)))
    for i, j in enumerate(joueurs):
        pj = p[p["player"] == j]
        for k, c in cases.iterrows():
            d = np.hypot(pj["profondeur"] - c["profondeur"], (pj["largeur"] - c["largeur"]) * 0.8)
            hab[i, k] = (pj["minutes"] * np.clip(1 - d / 2.5, 0, 1)).sum() / max(total.get(j, 0), 1)
    score = base.values[:, None] * np.sqrt(np.where(hab >= 0.15, hab, 0))
    lignes_, colonnes_ = linear_sum_assignment(-score)
    sortie = []
    for i, k in zip(lignes_, colonnes_):
        col = score[:, k].copy()
        col[lignes_] = -1
        a = int(np.argmax(col))
        s1, s2 = score[i, k], max(col[a], 0)
        nom = joueurs[i]
        conf = "sur" if s1 >= 1.8 * s2 else ("probable" if s1 >= 1.3 * s2 else "doute")
        if statuts.get(nom, "ok") != "ok" and conf == "sur":
            conf = "probable"
        x_, y_ = case_vers_terrain(cases.loc[k, "profondeur"], cases.loc[k, "largeur"])
        sortie.append({"nom": nom, "alt": joueurs[a] if s2 > 0.05 else "", "conf": conf, "x": x_, "y": y_,
                       "ligne": ligne_de(cases.loc[k, "profondeur"]), "statut": statuts.get(nom, "ok"),
                       "statut_alt": statuts.get(joueurs[a], "ok")})
    # Raison courte (5 à 10 mots) pour les postes « probable » et « à confirmer »
    tit_rec = {j: [bool(((pm["game_id"] == g) & (pm["player"] == j) & pm["tit"]).any()) for g in rec["game_id"]]
               for j in joueurs}
    ids_cible = [k for k, c in enumerate(rec["competition"]) if c == cible]
    ids_autre = [k for k, c in enumerate(rec["competition"]) if c != cible]
    court = lambda n_: str(n_).split()[-1]
    lib_st = {"limite": "temps de jeu limité", "retour": "revient de blessure", "incertain": "incertain"}
    lib_cible = "en Europe" if cible == "Europe" else "en " + cible
    for r in sortie:
        if r["conf"] == "sur":
            r["raison"] = ""
            continue
        t_, a_ = tit_rec.get(r["nom"], []), tit_rec.get(r["alt"], []) if r["alt"] else []
        nt, na = sum(t_), sum(a_)
        if r["statut"] != "ok":
            r["raison"] = f"{court(r['nom'])} {lib_st.get(r['statut'], '')}"
        elif a_ and a_[0] and not t_[0]:
            r["raison"] = (f"Titulaire {lib_cible}, {court(r['alt'])} au dernier match"
                           if ids_cible and t_[ids_cible[0]] else f"{court(r['alt'])} titulaire au dernier match")
        elif ids_cible and a_ and t_[ids_cible[0]] and not a_[ids_cible[0]] and ids_autre and a_[ids_autre[0]]:
            r["raison"] = f"Titulaire {lib_cible}, {court(r['alt'])} en Liga"
        elif r["alt"] and r["statut_alt"] != "ok":
            r["raison"] = f"{nt} titularisations sur {len(rec)}, {court(r['alt'])} {na} mais limité"
        else:
            r["raison"] = f"{nt} titularisations sur {len(rec)}, {court(r['alt'])} {na}" if r["alt"] else ""
    eu = m[m["competition"] == cible]
    infos = {"cible": cible, "n": len(rec), "dispos": dispos,
             "bilan": (int((eu["resultat"] == "V").sum()), int((eu["resultat"] == "N").sum()),
                       int((eu["resultat"] == "D").sum()), int(eu["points"].sum())) if len(eu) else None}
    return pd.DataFrame(sortie), systeme, infos


def carte_compo():
    """Terrain de la composition probable : couleur = ligne, anneau = degré de certitude, en dessous l'alternative."""
    xi, systeme, infos = compo_probable()
    cles = {it["nom"]: it["ton"] for it in items_joueurs()}
    p_, fig, ax = terrain(taille=(6.6, 4.6))
    xi = xi.assign(y=50 + (xi["y"] - 50) * 1.15)       # écarter un peu les couloirs : noms lisibles
    for _, r in xi.iterrows():
        anneau = CONF_COMPO[r["conf"]][0]
        ax.scatter(r["x"], r["y"], s=560, facecolors="none", edgecolors=anneau, lw=3.2, zorder=4)
        ax.scatter(r["x"], r["y"], s=290, color=COULEURS_ROLE.get(r["ligne"], GRIS), edgecolors="white", lw=1.5, zorder=5)
        etoile = "*" if r["statut"] != "ok" else ""
        texte_blanc(ax, r["x"], r["y"] - 5.2, nom_court(r["nom"]) + etoile, ha="center", va="top", fontsize=10.5,
                    fontweight="bold", color=TON_RESUME["menace"][0] if cles.get(r["nom"]) == "menace" else TEXTE, zorder=6)
        if r["alt"]:
            texte_blanc(ax, r["x"], r["y"] - 10.4, f"ou {nom_court(r['alt'])}" + ("*" if r["statut_alt"] != "ok" else ""),
                        ha="center", va="top", fontsize=8.8, color="#475569", zorder=6)
    afficher(fig)
    return xi, systeme, infos


def bloc_dispos(infos):
    """Absents, incertains, joueurs à ménager, retours : depuis disponibilites.json."""
    d = infos.get("dispos", {})
    joueurs = d.get("joueurs", {})
    lignes = []
    for statut, (lib, coul) in DISPO_LIB.items():
        noms = [f'<b>{nom_court(n)}</b> <span style="color:{GRIS}">({v.get("motif", "")})</span>'
                for n, v in joueurs.items() if isinstance(v, dict) and v.get("statut") == statut]
        if noms:
            lignes.append(f'<div style="margin:3px 0;font-size:12.5px;line-height:1.35"><span style="color:#fff;'
                          f'background:{coul};border-radius:4px;padding:0 6px;font-weight:800;font-size:11px">{lib}</span> '
                          + " · ".join(noms) + "</div>")
    if not lignes:
        lignes = [f'<div style="font-size:12.5px;color:{GRIS}">Aucune disponibilité saisie (fichier disponibilites.json).</div>']
    return "".join(lignes)


# ------------------------------------------------------------------ SYNTHÈSE : forces / faiblesses
# Seuls les indicateurs qui pèsent sur le score (occasions, buts, CPA, transitions, temps forts) vont en synthèse :
# pas de % de passes réussies, de possession ou de duels aériens au milieu du terrain.
IMPACT = {
    "points_5", "buts_moins_xg", "xg_match", "xg_concede_match", "buts_pour_match", "buts_contre_match",
    "field_tilt", "pertes_tiers_def_match", "recup_hautes_match", "ppda",
    "entrees_surface_match", "entrees_suivies_tir_pct", "passes_surface_match", "xg_centre_match", "xg_par_centre",
    "tirs_match", "xg_par_tir", "xg_tete_match", "xg_axe_match",
    "contres_tir_match", "recup_tir_match", "xg_recup15_match", "tirs_concedes_contre_match", "xg_perte15_concede_match",
    "pct_arrets", "tirs_concedes_match", "xg_par_tir_concede", "passes_surface_concedees_match",
    "xg_centre_concede_match", "xg_tete_concede_match", "pct_xg_axe_concede", "pct_aeriens_surface_gagnes",
    "aeriens_surface_perdus_match", "xg_cpa_match", "xg_cpa_concede_match", "premier_ballon_pct",
    "pct_xg_concede_dernier_quart", "pct_xg_cree_dernier_quart", "pct_xg_concede_2e_mt", "xg_pour_6", "xg_contre_6",
    "xg_pour_1", "xg_contre_1"}

# Quand / où ça se voit (constat, pas une consigne) : (si le Celta est BON, s'il est MOINS BON)
SEQUENCES = {
    "points_5": ("Sur leurs 5 derniers matchs", "Sur leurs 5 derniers matchs"),
    "buts_moins_xg": ("Sur leurs occasions : peu de déchet", "Sur leurs occasions : beaucoup de déchet"),
    "field_tilt": ("Ils installent le jeu dans notre moitié", None),
    "pertes_tiers_def_match": ("Leur relance depuis l'arrière", "Leur relance dans leur propre tiers"),
    "recup_hautes_match": ("Pendant notre construction : ils récupèrent dans notre moitié",
                           "Pendant notre construction : peu gênés dans notre camp"),
    "ppda": ("Pendant notre construction", "Pendant notre construction"),
    "entrees_surface_match": ("Entrées dans notre surface", None),
    "entrees_suivies_tir_pct": ("Dès qu'ils entrent dans notre surface", "Quand ils entrent dans notre surface"),
    "passes_surface_match": ("Passes reçues dans notre surface", None),
    "xg_centre_match": ("Sur leurs centres et les 2es ballons", "Sur leurs centres"),
    "xg_par_centre": ("Sur chacun de leurs centres", "Sur leurs centres"),
    "xg_par_tir": ("Tirs proches du but", "Tirs de loin ou mal placés"),
    "xg_tete_match": ("Ballons aériens dans notre surface", "Ballons aériens dans notre surface"),
    "xg_axe_match": ("Dans l'axe de notre but", "Dans l'axe de notre but"),
    "contres_tir_match": ("Dans les secondes qui suivent leur récupération", "Après leur récupération"),
    "recup_tir_match": ("Dans les 15 s après leur récupération", "Dans les 15 s après leur récupération"),
    "xg_recup15_match": ("Dans les 15 s après leur récupération", "Dans les 15 s après leur récupération"),
    "tirs_concedes_contre_match": ("Après leur perte de balle", "Après leur perte de balle, quand ils sont montés"),
    "xg_perte15_concede_match": ("Juste après leur perte : ils se replacent vite", "Dans les 15 s après leur perte de balle"),
    "pct_arrets": ("Sur les tirs cadrés", "Sur les tirs cadrés"),
    "xg_par_tir_concede": ("Tirs dans leur surface", "Tirs dans leur surface"),
    "passes_surface_concedees_match": ("Passes dans leur surface", "Combinaisons et passes dans leur surface"),
    "xg_centre_concede_match": ("Sur nos centres", "Sur nos centres et les 2es ballons (dans les 6 s)"),
    "xg_tete_concede_match": ("Ballons aériens dans leur surface", "Ballons aériens dans leur surface"),
    "pct_xg_axe_concede": ("Dans l'axe de leur but", "Dans l'axe de leur but"),
    "pct_aeriens_surface_gagnes": ("Ballons aériens dans leur surface", "Ballons aériens dans leur surface : centres, corners, coups francs"),
    "aeriens_surface_perdus_match": ("Ballons aériens dans leur surface", "Ballons aériens dans leur surface : centres, corners, coups francs"),
    "xg_cpa_match": ("Sur leurs corners et coups francs", "Sur leurs corners et coups francs"),
    "xg_cpa_concede_match": ("Sur nos corners et coups francs", "Sur nos corners et coups francs"),
    "premier_ballon_pct": ("Sur nos corners : le 1er ballon", "Sur nos corners : le 1er ballon"),
    "pct_xg_concede_dernier_quart": ("Après la 75e minute", "Après la 75e minute"),
    "xg_contre_6": ("Après la 75e minute", "Après la 75e minute"),
    "pct_xg_cree_dernier_quart": ("Après la 75e minute", "Après la 75e minute"),
    "xg_pour_6": ("Après la 75e minute", "Après la 75e minute"),
    "pct_xg_concede_2e_mt": ("En 2e mi-temps", "En 2e mi-temps"),
    "xg_pour_1": ("Dans le premier quart d'heure", "Dans le premier quart d'heure"),
    "xg_contre_1": ("Dans le premier quart d'heure", "Dans le premier quart d'heure"),
}
FAMILLE_DE = {"menace": "force", "force": "force", "faille": "faiblesse", "faiblesse": "faiblesse"}
BLOCS_SYNTHESE = {"force": ("ATTENTION À ÇA", "#1E3A8A", "#DBEAFE", "leurs forces : ils peuvent nous faire mal ou nous bloquer"),
                  "faiblesse": ("ON VA LES CHERCHER LÀ", "#14532D", "#DCFCE7", "leurs failles en défense et à la relance")}
DOMAINE_LIB = {"att": "en attaque", "def": "en défense", "ctrl": "dans le jeu"}


CPA_SIT = ("Corner", "Coup franc direct", "Autre CPA")
SURFACE = ("Axe de la surface", "Surface de but", "Surface côté G", "Surface côté D")
# Pour chaque indicateur : quels tirs compter (filtre) et comment le dire
FAITS = {
    "fin": (lambda t: t["minute"] >= 75, "après la 75e"),
    "debut": (lambda t: t["minute"] < 15, "avant la 15e"),
    "mt2": (lambda t: t["period"] == "SecondHalf", "en 2e mi-temps"),
    "tete": (lambda t: t["partie_corps"] == "Tête", "de la tête"),
    "centre": (lambda t: t["type_action"] == "Sur centre", "sur un centre"),
    "cpa": (lambda t: t["situation"].isin(CPA_SIT), "sur coup de pied arrêté"),
    "contre": (lambda t: t["situation"] == "Contre-attaque", "en contre-attaque"),
    "axe": (lambda t: t["zone"].isin(("Axe de la surface", "Surface de but")), "dans l'axe de la surface"),
    "surface": (lambda t: t["zone"].isin(SURFACE), "dans la surface"),
    "tout": (lambda t: t["minute"] >= 0, ""),
}
FAIT_DE = {
    "pct_xg_concede_dernier_quart": "fin", "xg_contre_6": "fin", "pct_xg_cree_dernier_quart": "fin", "xg_pour_6": "fin",
    "xg_contre_1": "debut", "xg_pour_1": "debut", "pct_xg_concede_2e_mt": "mt2",
    "pct_aeriens_surface_gagnes": "tete", "aeriens_surface_perdus_match": "tete", "xg_tete_concede_match": "tete",
    "xg_tete_match": "tete", "xg_centre_concede_match": "centre", "xg_centre_match": "centre", "xg_par_centre": "centre",
    "xg_cpa_concede_match": "cpa", "premier_ballon_pct": "cpa", "xg_cpa_match": "cpa",
    "xg_perte15_concede_match": "contre", "tirs_concedes_contre_match": "contre", "contres_tir_match": "contre",
    "recup_tir_match": "contre", "xg_recup15_match": "contre", "pct_xg_axe_concede": "axe", "xg_axe_match": "axe",
    "passes_surface_concedees_match": "surface", "xg_par_tir_concede": "surface",
    "xg_concede_match": "tout", "buts_contre_match": "tout", "xg_match": "tout", "buts_pour_match": "tout",
    "buts_moins_xg": "tout",
}


def fait_de(it):
    """Le fait à dire aux joueurs : combien de buts (et de tirs) dans cette séquence, sur la saison analysée."""
    k = FAIT_DE.get(it.get("cle"))
    if not k:
        return None
    contre = DOMAINE.get(it.get("cle")) == "def"
    t = TIRS_CONTRE if contre else TIRS_POUR
    if t is None or not len(t):
        return None
    filtre, lib = FAITS[k]
    try:
        sel = t[filtre(t)]
    except (KeyError, TypeError):
        return None
    b, B, n = int(sel["but"].sum()), int(t["but"].sum()), len(sel)
    verbe = "encaissé" if contre else "marqué"
    s_ = "s" if b > 1 else ""
    if k == "tout":
        return f"{B} buts {verbe}s, {len(t)} tirs {'concédés' if contre else 'tentés'} en {NB_MATCHS} matchs"
    part = n / max(len(t), 1) * 100
    return (f"{n} tirs {'concédés' if contre else 'tentés'} {lib} ({part:.0f} % de leurs tirs"
            f"{' concédés' if contre else ''}), {b} but{s_} {verbe}{s_}")


def pour_joueurs(it):
    """Message utile aux joueurs : leurs forces (attention) ou leurs failles qu'on peut aller chercher.
    Leurs faiblesses offensives (« tirent peu ») n'en sont pas : on ne dit pas « laissez-les faire »."""
    fam = FAMILLE_DE.get(it["ton"])
    return fam == "force" or (fam == "faiblesse" and DOMAINE.get(it.get("cle"), "def") != "att")


def sequence_de(it):
    s_ = SEQUENCES.get(it.get("cle"))
    if not s_:
        return None
    return s_[0] if FAMILLE_DE.get(it["ton"]) == "force" else s_[1]


def items_impact(page, n=3):
    """Les n points d'un onglet qui pèsent sur le match (filtre IMPACT), forces et faiblesses seulement."""
    return [i for i in items_page(page, n=8) if i.get("cle") in IMPACT and i["ton"] in FAMILLE_DE
            and pour_joueurs(i)][:n]


def synthese_items(n=3):
    """Les n forces et les n faiblesses les plus marquées du rapport, parmi les indicateurs à impact."""
    pool, vus = [], set()
    for page, _ in THEMES:
        if page in (10, 13):
            continue
        for it in items_page(page, n=8):
            if it.get("cle") in vus or it.get("cle") not in IMPACT or it["ton"] not in FAMILLE_DE \
                    or not pour_joueurs(it):
                continue
            vus.add(it.get("cle"))
            pool.append(it)
    def poids(i):          # à écart égal : là où on peut marquer (défense) / là où ils peuvent marquer (attaque)
        dom = DOMAINE.get(i.get("cle"), "def")
        bonus = (FAMILLE_DE[i["ton"]] == "faiblesse" and dom == "def") or (FAMILLE_DE[i["ton"]] == "force" and dom == "att")
        return i["ecart"] + (0.08 if bonus else 0)
    sortie = {}
    for fam in BLOCS_SYNTHESE:
        choix, textes, par_dom = [], set(), {}
        for it in sorted([i for i in pool if FAMILLE_DE[i["ton"]] == fam], key=lambda i: -poids(i)):
            dom = DOMAINE.get(it.get("cle"), "def")
            if it["concl"] in textes or par_dom.get(dom, 0) >= 2:
                continue
            textes.add(it["concl"])
            par_dom[dom] = par_dom.get(dom, 0) + 1
            choix.append(it)
        sortie[fam] = choix[:n]
    return sortie


def ligne_constat(it, fam, grand=True):
    """Un constat : titre, chiffre (valeur · ce qui est compté · rang), puis quand / où ça se voit."""
    c, fond = BLOCS_SYNTHESE[fam][1], BLOCS_SYNTHESE[fam][2]
    seq = sequence_de(it)
    fait = fait_de(it)
    dom = DOMAINE_LIB.get(DOMAINE.get(it.get("cle"), ""), "")
    puce = (f'<span style="font-size:10.5px;font-weight:800;color:{c};background:{fond};border-radius:4px;'
            f'padding:0 5px;margin-right:6px;vertical-align:2px">{dom.upper()}</span>' if dom else "")
    return (f'<div style="margin:7px 0 10px 0"><div style="font-size:{15.5 if grand else 13.5}px;font-weight:800;'
            f'color:{TEXTE};line-height:1.25">{puce}{it["concl"]}</div>'
            f'<div style="font-size:11.5px;color:{GRIS};margin:2px 0 0 0"><b>{it["valeur"]}</b> {it.get("lib", "")} · '
            f'{it["rang"]}</div>'
            + (f'<div style="font-size:12.5px;font-weight:700;color:{c};margin-top:2px">📍 {seq}'
               + (f' <span style="font-weight:600;color:{TEXTE}">→ {fait}</span>' if fait else "") + '</div>'
               if seq or fait else "")
            + '</div>')


def page_synthese():
    entete(0)
    if CMP is None or len(CMP) < 6:
        st.info(f"Comparatif {LIGUE_NOM} pas encore disponible : la synthèse a besoin des autres clubs.")
        return
    sw = synthese_items(3)
    joueurs = items_joueurs()
    f = charger("t1_formations.csv")
    dep = f[f["type"] == "FormationSet"].drop_duplicates("game_id")
    sys_ = dep["systeme"].value_counts()

    # ---- 1. Vision globale : composition probable + forces / faiblesses
    st.markdown(f'<div style="background:{OR_RESUME};color:#fff;padding:7px 14px;font-weight:800;border-radius:10px;'
                f'font-size:18px;margin-bottom:8px">★ {EQUIPE.upper()} EN UN COUP D\'ŒIL <span style="font-weight:400;'
                f'font-size:13px">· qui va jouer, ce qu\'ils font bien, ce qu\'ils font moins bien</span></div>',
                unsafe_allow_html=True)
    g, d = st.columns([1.35, 1], gap="medium")
    infos, xi = {}, None
    dispos = lire_dispos()
    with g:
        titre("Composition probable", dispos.get("match", "prochain match"), "approx")
        try:
            xi, systeme, infos = carte_compo()
        except Exception as erreur:
            st.info(f"Composition indisponible : {erreur}")
            systeme = sys_.index[0]
        leg = " · ".join(f'<span style="color:{c_};font-weight:800">◯</span> {l_}' for c_, l_ in CONF_COMPO.values())
        st.markdown(f'<div style="font-size:12px;color:{GRIS};margin:-6px 0 6px 0">Anneau : {leg} · « ou » = '
                    f'l\'alternative au poste · * = statut particulier · en rouge : leur menace n° 1</div>',
                    unsafe_allow_html=True)
    with d:
        if xi is not None and len(xi) and "raison" in xi.columns:
            doutes = xi[xi["conf"] != "sur"].assign(o=xi["conf"].map({"doute": 0, "probable": 1})).sort_values("o")
            if len(doutes):
                st.markdown(f'<div style="font-size:14px;font-weight:800;color:{TEXTE};margin:2px 0 4px 0">Pourquoi '
                            f'pas sûr</div>' + "".join(
                                f'<div style="margin:3px 0;font-size:12.5px;line-height:1.3">'
                                f'<span style="color:{CONF_COMPO[r["conf"]][0]};font-weight:800">◯</span> '
                                f'<b>{nom_court(r["nom"])}</b> <span style="color:{GRIS}">(ou {nom_court(r["alt"])})</span>'
                                f' : {r["raison"]}</div>' for _, r in doutes.iterrows()), unsafe_allow_html=True)
        titre("Qui manque, qui revient", f"disponibilités au {dispos.get('mise_a_jour', '')[8:10]}/"
                                         f"{dispos.get('mise_a_jour', '')[5:7]}", "approx")
        b = infos.get("bilan") if infos else None
        contexte = []
        if b:
            contexte.append(f'<b>{"Ligue Europa" if infos["cible"] == "Europe" else infos["cible"]}</b> : '
                            f'{b[3]} pts en {sum(b[:3])} matchs ({b[0]} V, {b[1]} N, {b[2]} D)')
        if dispos.get("calendrier"):
            contexte.append(dispos["calendrier"])
        if contexte:
            st.markdown(f'<div style="font-size:12.5px;margin:2px 0 6px 0">{" · ".join(contexte)}</div>',
                        unsafe_allow_html=True)
        st.markdown(bloc_dispos(infos or {"dispos": dispos}), unsafe_allow_html=True)
        st.markdown(f'<div style="font-size:12.5px;font-weight:800;color:{TEXTE};margin:10px 0 2px 0">Les joueurs à '
                    f'connaître</div>' + "".join(
                        f'<div style="margin:3px 0;font-size:12.5px;line-height:1.35">{pastille(j["ton"], True)}'
                        f'<b>{j["concl"]}</b> <span style="color:{GRIS}">· {j["lib"]}</span></div>' for j in joueurs),
                    unsafe_allow_html=True)
        maj = dispos.get("mise_a_jour", "")
        st.caption(f"Composition : titularisations et minutes des {infos.get('n', 6) if infos else 6} derniers matchs "
                   f"(les plus récents et ceux de la même compétition comptent plus), titularisations de la saison, "
                   f"postes officiels Opta, disponibilités du {maj[8:10]}/{maj[5:7]} "
                   f"({' ; '.join(dispos.get('sources', [])) or 'à saisir'}). Coupe du Roi non comptée "
                   f"(pas dans les données, équipe très remaniée). À mettre à jour dans disponibilites.json.")
    if True:
        cases = []
        for fam, (lib, c, fond, sous) in BLOCS_SYNTHESE.items():
            lignes = "".join(ligne_constat(it, fam) for it in sw.get(fam, [])) \
                or f'<div style="color:{GRIS};margin:8px 0">Rien de marqué</div>'
            cases.append(f'<div style="border:3px solid {c};border-radius:10px;overflow:hidden;background:#fff">'
                         f'<div style="background:{c};color:#fff;padding:6px 12px;font-weight:800;font-size:16px">{lib}'
                         f'<span style="font-weight:400;font-size:12px;opacity:0.95"> · {sous}</span></div>'
                         f'<div style="padding:2px 12px 4px 12px">{lignes}</div></div>')
        st.markdown(f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">{"".join(cases)}</div>',
                    unsafe_allow_html=True)
        st.caption(f"Seulement ce qui pèse sur le score (occasions, buts, CPA, transitions, moments du match), là où "
                   f"{EQUIPE} se démarque nettement des {NB_EQUIPES} clubs. Sous chaque constat : la valeur, ce qui est "
                   "compté et le rang, puis 📍 le moment ou la zone où ça se voit. Le détail est dans les onglets.")

    # ---- 2. Le discours en 5 minutes (replié par défaut)
    discours = st.expander("🗣️ Le discours aux joueurs (5 minutes) : cliquer pour l'afficher")
    forme = IND.loc["1.1", "valeur"] if "1.1" in IND.index else ""
    def avec_seq(it):
        q_, f_ = sequence_de(it), fait_de(it)
        detail = " : ".join(x_ for x_ in ((q_[0].lower() + q_[1:]) if q_ else "", f_ or "") if x_)
        return f'{it["concl"]}' + (f' <span style="color:{GRIS}">({detail})</span>' if detail else "")
    absents = [nom_court(n_) for n_, v in lire_dispos().get("joueurs", {}).items()
               if isinstance(v, dict) and v.get("statut") in ("absent", "incertain")]
    xi_txt = ""
    if xi is not None and len(xi):
        ordre = {"Gardien": 0, "Défense": 1, "Milieu": 2, "Attaque": 3}
        xi_o = xi.assign(o=xi["ligne"].map(ordre)).sort_values(["o", "y"], ascending=[True, False])
        xi_txt = " ; ".join(", ".join(nom_court(n_) for n_ in grp["nom"]) for _, grp in xi_o.groupby("o"))
    etapes = [
        ("0'-1'", "Qui ils sont", f"{systeme}, forme {forme}. Probablement : {xi_txt}"
                                  + (f". Absents : {', '.join(absents)}" if absents else "") + "."),
        ("1'-2'", "Attention à ça", " · ".join(avec_seq(i) for i in sw.get("force", [])) or "Rien de marqué"),
        ("2'-3'", "On va les chercher là", " · ".join(avec_seq(i) for i in sw.get("faiblesse", [])) or "Rien de marqué"),
        ("3'-4'", "Les joueurs à connaître", " · ".join(f'{j["concl"]} ({j["lib"]})' for j in joueurs) or "–"),
        ("4'-5'", "Les moments du match", " · ".join(f'{it["concl"]}' + (f' ({fait_de(it)})' if fait_de(it) else "")
                                                   for it in items_impact(11)) or "Pas de temps fort marqué"),
    ]
    discours.markdown("".join(
        f'<div style="display:flex;gap:12px;align-items:center;margin:5px 0;padding:6px 10px;border-radius:8px;'
        f'background:#F8FAFC;border-left:5px solid {COUL_BANDEAU}"><span style="font-weight:800;color:{COUL_BANDEAU};'
        f'min-width:58px">{t_}</span><span style="font-weight:800;min-width:220px;color:{TEXTE}">{q_}</span>'
        f'<span style="font-size:14.5px;color:{TEXTE}">{r_}</span></div>' for t_, q_, r_ in etapes), unsafe_allow_html=True)

    # ---- 3. À retenir par thème (un bloc par onglet, 3 constats au plus)
    section("À retenir par thème", "Profil", "3 messages au plus par onglet : attention à ça / on va les chercher là")
    blocs, deja = [], set()
    for page, lib in THEMES:
        try:
            if page == 10:
                items = [{**j, "fam": "force" if j["ton"] != "faille" else "faiblesse", "detail": j["lib"]} for j in joueurs]
            elif page == 13:
                items = [{**i, "fam": FAMILLE_DE.get(i["ton"], "profil"),
                          "detail": f'{i["valeur"]} · {i["rang"]}'} for i in items_gardien() if i["ton"] != "norme"]
            else:
                items = [{**i, "fam": FAMILLE_DE[i["ton"]], "detail": f'{i["valeur"]} {i["lib"]} · {i["rang"]}'}
                         for i in items_impact(page, n=8) if i["cle"] not in deja][:3]
                deja.update(i["cle"] for i in items)
        except Exception:
            items = []
        lignes = ""
        for it in items[:3]:
            c_ = {"force": BLOCS_SYNTHESE["force"][1], "faiblesse": BLOCS_SYNTHESE["faiblesse"][1]}.get(it["fam"], "#475569")
            q_ = sequence_de(it) if page not in (10, 13) else None
            lignes += (f'<div style="display:grid;grid-template-columns:76px 1fr;margin:6px 0;font-size:13px;line-height:1.3">'
                       f'<div><span style="display:inline-block;min-width:66px;text-align:center;font-size:10.5px;'
                       f'font-weight:800;color:#fff;background:{c_};border-radius:4px;padding:1px 4px">'
                       f'{ {"force": "FORCE", "faiblesse": "FAIBLESSE"}.get(it["fam"], "PROFIL")}</span></div><div><b>{it["concl"]}</b>'
                       f'<div style="font-size:11.5px;color:{GRIS}">{it["detail"]}</div>'
                       + (f'<div style="font-size:12px;font-weight:700;color:{c_}">📍 {q_}'
                          + (f' <span style="font-weight:600;color:{TEXTE}">→ {fait_de(it)}</span>' if fait_de(it) else "")
                          + '</div>' if q_ else "")
                       + '</div></div>')
        lignes = lignes or f'<div style="color:{GRIS};margin:6px 0">Rien à dire aux joueurs ici (détail dans l\'onglet)</div>'
        blocs.append(f'<div style="border:1px solid #CBD5E1;border-radius:10px;overflow:hidden;background:#fff">'
                     f'<div style="background:{COUL_BANDEAU};color:#fff;padding:4px 10px;font-weight:800;font-size:13.5px">'
                     f'{page}. {lib}</div><div style="padding:2px 10px 6px 10px">{lignes}</div></div>')
    st.markdown(f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px">{"".join(blocs)}</div>',
                unsafe_allow_html=True)

    # ---- 4. Pour aller plus loin
    with st.expander(f"Croiser avec {NOUS_EQ} : nos armes et leurs menaces contre nous"):
        armes, menaces = choix_duels(NOUS_EQ, EQUIPE, menace=False), choix_duels(EQUIPE, NOUS_EQ, menace=True)
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            st.markdown(f"**Nos armes ({SIGLE_NOUS} contre {SIGLE})**")
            colonne_duels(armes, NOUS_EQ, EQUIPE, menace=False)
        with c2:
            st.markdown(f"**Leurs menaces contre {SIGLE_NOUS}**")
            colonne_duels(menaces, EQUIPE, NOUS_EQ, menace=True)
    with st.expander("Notes du staff (forces, failles, joueurs à surveiller)"):
        notes = lire_notes()
        for col, (cle, t) in zip(st.columns(3), [("forces", "3 forces à neutraliser"), ("failles", "3 failles à exploiter"),
                                                  ("joueurs", "3 joueurs à surveiller")]):
            with col:
                k = f"synthese_{cle}"
                if k not in st.session_state:
                    st.session_state[k] = notes.get(k, "")
                st.text_area(t, key=k, on_change=sauver_note, args=(k,), height=110)



# ------------------------------------------------------------------ PAGE 1


def nom_club_court(nom):
    """« Real Sociedad » → « R. Sociedad », « Deportivo Alaves » → « D. Alaves », « Athletic Club » → « Athletic »."""
    mots = str(nom).split()
    if len(mots) >= 2 and mots[0] in ("Real", "Deportivo", "Rayo", "Racing", "Atletico", "Sporting", "Stade"):
        return f"{mots[0][0]}. {mots[1]}"[:12]
    if len(mots) >= 2 and mots[1] in ("Club", "FC", "CF"):
        return mots[0][:12]
    return str(nom)[:12]


NOMS_ABSCISSE = {"Real Madrid": "R. Madrid", "Atletico Madrid": "Atlético", "Rayo Vallecano": "Rayo",
                 "Real Sociedad": "R. Sociedad", "Real Betis": "Betis", "Racing Santander": "Santander",
                 "Deportivo Alaves": "Alavés", "Deportivo de A Coruna": "La Coruña", "Athletic Club": "Athletic",
                 "Union St.Gilloise": "Union SG", "Omonia Nicosia": "Omonia", "Paris Saint-Germain": "PSG"}


def nom_abscisse(nom):
    """Nom d'adversaire très court pour les axes (9 caractères maximum)."""
    return NOMS_ABSCISSE.get(nom, str(nom)[:9])


def libelle_match(m):
    """« J3 · Athletic Club (D) » : numéro du match du Celta dans la saison (≈ journée), adversaire, résultat."""
    m = m.sort_values("date").reset_index(drop=True)
    return [f"J{k + 1} · {nom_club_court(adv)}" for k, adv in enumerate(m["adversaire"])], m


def page_1():
    debut_page(1, ["1.1", "1.2", "1.3"])
    f = charger("t1_formations.csv")
    dep = f[f["type"] == "FormationSet"].drop_duplicates("game_id")
    pos, principal = schema_xi(cle_donnees())
    js = stats_joueurs(cle_donnees())
    on = entrees_en_jeu()
    dec = NOUS[(NOUS["type"] == "Pass") & a_qualif(NOUS, "IntentionalGoalAssist")]

    def apres_entree(r, df):
        return df[(df["game_id"] == r["game_id"]) & (df["player"] == r["player"]) & (df["minute"] >= r["minute"])]
    on["buts"] = [int(apres_entree(r, TIRS_POUR)["but"].sum()) for _, r in on.iterrows()]
    on["xg"] = [apres_entree(r, TIRS_POUR)["xg"].sum() for _, r in on.iterrows()]
    on["passes_dec"] = [len(apres_entree(r, dec)) for _, r in on.iterrows()]
    on["minutes_jouees"] = [max(NOUS[NOUS["game_id"] == r["game_id"]]["minute"].max(), 90) - r["minute"]
                            for _, r in on.iterrows()]
    t_ent = on.groupby("player").agg(entrees=("game_id", "size"), minute=("minute", "mean"), buts=("buts", "sum"),
                                     passes_dec=("passes_dec", "sum"), xg=("xg", "sum"),
                                     minutes=("minutes_jouees", "sum")).sort_values(["entrees", "minute"],
                                                                                    ascending=[False, True])
    t_ent["remplace"] = on.groupby("player")["sortant"].agg(
        lambda s_: s_.value_counts().index[0] if s_.notna().any() else "–")
    t_ent["nb_remplace"] = on.groupby("player")["sortant"].agg(
        lambda s_: int(s_.value_counts().iloc[0]) if s_.notna().any() else 0)
    t_ent["mene"] = on[on["etat_score"] == "Mené"].groupby("player").size().reindex(t_ent.index).fillna(0).astype(int)
    joues = (pos["titularisations"] + pos["entrees"]).replace(0, np.nan)
    pos["min_par_match"] = pos["minutes"] / joues

    section("Qui joue : le XI type et les entrants", "Profil")
    g, d = colonnes(2)

    def xi_type():
        xi = pos[pos["dans_xi"]]
        nl = int(xi["ligne"].max()) + 1
        p_, fig, ax = terrain(taille=(8, 5.8))
        for nom, r in xi.iterrows():
            k = int(r["ligne"])
            j = js.loc[nom] if nom in js.index else None
            if j is None:
                stat = ""
            elif k == -1:
                stat = f"{int(r['titularisations'])} titul."
            elif k == 0:
                stat = f"{fmt(j['pct_duels_gagnes'], 0)} % duels gagnés"
            elif k == nl - 1:
                stat = f"{int(j['buts'])} buts · {fmt(j['xg_90'], 2)} xG / 90"
            elif nl >= 4 and k == nl - 2:
                stat = f"{fmt(j['passes_cles_90'])} passes→tir / 90"
            else:
                stat = f"{fmt(j['passes_progressives_90'])} passes prog. / 90"
            coul = COULEURS_ROLE.get(r["role"], NAVY)
            ax.scatter(r["x"], r["y"], s=620, color=coul, edgecolors="white", lw=2, zorder=8)
            ax.text(r["x"], r["y"], f"{r['pct_minutes']:.0f}%", ha="center", va="center", color="white", fontsize=8.5,
                    fontweight="bold", zorder=9)
            etiquette_joueur(ax, r["x"], r["y"] - 1, nom_court(nom),
                             [f"{r['min_par_match']:.0f}' / match joué", stat], coul, police=8.5, couleur_1re=TEXTE)
        afficher(fig)
        st.caption(f"{principal} : pour chaque poste, le joueur le plus souvent titulaire (postes officiels Opta). "
                   "Dans le rond : **% des minutes jouées** sur la "
                   "saison. 1re ligne : minutes / match joué ; 2e : la stat clé du poste. "
                   "Bleu = défense, vert = milieu, orange = attaque.")
        moins = xi[xi["role"] != "Gardien"].sort_values("pct_minutes").head(2)
        if len(moins) and moins["pct_minutes"].iloc[0] < 60:
            lecture("Postes moins fixes : " + " et ".join(f"**{nom_court(n_)}** ({r_['pct_minutes']:.0f} %)"
                                                         for n_, r_ in moins.iterrows()) + ".", "info")

    def entrants_terrain():
        autres = pos[~pos["dans_xi"] & ((pos["entrees"] >= 2) | (pos["titularisations"] >= 2))]
        e = autres.sort_values("minutes", ascending=False).head(7)
        if e.empty:
            st.caption("Pas d'entrant régulier.")
            return
        xi = pos[pos["dans_xi"]]
        p_, fig, ax = terrain(taille=(8, 5.8))
        for nom, r in xi.iterrows():
            ax.scatter(r["x"], r["y"], s=230, color="#E5E7EB", edgecolors="white", zorder=3)
            ax.text(r["x"], r["y"] + 4.5, nom_court(nom), ha="center", va="bottom", fontsize=7, color="#9CA3AF", zorder=4)
        cibles = [(r["x"], r["y"]) for _, r in e.iterrows()]
        noms = [nom_court(n_) for n_ in e.index]
        lignes = [[f"{int(r['titularisations'])} titul. · {int(r['entrees'])} entrées",
                   f"{r['min_par_match']:.0f}' / match joué",
                   f"poste de {nom_court(r['remplace'])}" if isinstance(r["remplace"], str) else "poste variable"]
                  for _, r in e.iterrows()]
        places = placer_etiquettes(ax, np.array(cibles) + np.array([4, 0]), noms, lignes, 8.5, cercle=9)
        for (nom, r), (cx, cy), (px, py), nom_c, li in zip(e.iterrows(), cibles, places, noms, lignes):
            coul = COULEURS_ROLE.get(r["ligne_poste"], GRIS)
            ax.annotate("", xy=(cx, cy), xytext=(px, py), zorder=4,
                        arrowprops=dict(arrowstyle="-|>", color=coul, lw=1.2, alpha=0.7, shrinkA=9, shrinkB=7))
            if r["statut"] == "rotation":      # souvent titulaire : même cercle noir que sur les autres cartes
                ax.scatter(px, py, s=380 * 1.9 + 160, facecolors="none", edgecolors="black", lw=2.4, zorder=5)
            ax.scatter(px, py, s=620, color=coul, edgecolors="white", lw=2, zorder=8)
            ax.text(px, py, f"{r['pct_minutes']:.0f}%", ha="center", va="center", color="white", fontsize=8.5,
                    fontweight="bold", zorder=9)
            etiquette_joueur(ax, px, py - 1, nom_c, li, coul, police=8.5, couleur_1re=TEXTE)
        afficher(fig)
        st.caption("Dans le rond : **% des minutes jouées** (comme sur le XI type). Flèche = le poste qu'il occupe le "
                   "plus souvent dans le schéma officiel Opta. Cercle noir = souvent titulaire (3 titularisations ou plus).")
        tit_ = e[e["titularisations"] >= 3]
        if len(tit_):
            lecture("Souvent titulaires aussi : " + ", ".join(qui(n_, True) for n_ in tit_.index[:2]) + ".", "info",
                    resume="Effectif")
        else:
            lecture(f"Premier remplaçant : {qui(e.index[0], True)}.", "info", resume="Effectif")

    with g:
        bloc("XI type", xi_type)
    with d:
        bloc("Hors XI type : rotation et entrants", entrants_terrain,
             "% de minutes, titularisations, entrées et poste occupé")

    section("Systèmes et ajustements selon le score", "Profil")
    g, d = colonnes([1, 1.3])

    def systemes():
        s = dep["systeme"].value_counts()
        fig, ax = graphique((5.5, max(1.3, 0.5 * len(s) + 0.4)))
        couleurs = [VERT if i == 0 else "#9CA3AF" for i in range(len(s))]
        ax.barh(s.index[::-1], s.values[::-1], color=couleurs[::-1])
        for i, v in enumerate(s.values[::-1]):
            ax.text(v, i, f" {v / len(dep) * 100:.0f} %  ({v} matchs)", va="center", fontsize=10, fontweight="bold")
        ax.set_xticks([])
        ax.tick_params(axis="y", labelsize=11)
        afficher(fig)
        lecture(f"Départ en **{s.index[0]}** dans **{s.iloc[0] / len(dep) * 100:.0f} %** des matchs.", "info",
                resume="Système")

    def changements():
        fo = f.sort_values(["game_id", "minute"]).copy()
        fo["avant"] = fo.groupby("game_id")["systeme"].shift(1)
        vrais = fo[(fo["type"] == "FormationChange") & (fo["systeme"] != fo["avant"])]
        lignes = []
        for etat, libelle in (("Mené", "Menés"), ("Égalité", "À égalité"), ("Mène", "Ils mènent")):
            c = vrais[vrais["etat_score"] == etat]
            resume = "; ".join(f"{a} → {b} ({int(mn)}')" for a, b, mn in zip(c["avant"], c["systeme"], c["minute"])) \
                or "aucun"
            r = on[on["etat_score"] == etat]
            prem = r.groupby("game_id")["minute"].min()
            lignes.append({"Score": libelle, "Changement de système": resume,
                           "Remplacements / match": len(r) / NB_MATCHS,
                           "1er changement": f"{int(prem.mean())}e min" if len(prem) else "–"})
        table_html(pd.DataFrame(lignes), {"Remplacements / match": "%.1f"})
        lecture(f"**{len(vrais)}** vrai(s) changement(s) de système sur la saison.", "info")

    with g:
        bloc("Systèmes de départ utilisés", systemes)
    with d:
        bloc("Ajustements selon le score", changements)

    section("L'effectif : entrants et joueurs de rotation", "Profil")

    def tableau_entrants():
        d_ = t_ent.rename(columns={"entrees": "Entrées", "minute": "Minute moy.", "remplace": "Remplace surtout",
                                   "mene": "Entré mené", "buts": "Buts", "passes_dec": "Passes déc.", "xg": "xG"})
        d_["xG / 90"] = d_["xG"] / d_["minutes"].replace(0, np.nan) * 90
        d_.index.name = "Entrant"
        tableau(d_.reset_index()[["Entrant", "Entrées", "Minute moy.", "Remplace surtout", "Entré mené", "Buts",
                                  "Passes déc.", "xG / 90"]], "Entrées", "%d",
                {"Minute moy.": "%.0f'", "Entré mené": "%d", "Buts": "%d", "Passes déc.": "%d", "xG / 90": "%.2f"}, n=9)
        prem = on.groupby("game_id")["minute"].min().mean()
        mene = t_ent["mene"].idxmax() if t_ent["mene"].max() > 0 else None
        lecture(f"1er changement **{prem:.0f}e min**" + (f" · menés : {qui(mene, True)} entre." if mene else "."),
                "info")

    def rotation():
        r = pos[~pos["dans_xi"] & (pos["minutes"] >= 150)].sort_values("minutes", ascending=False).copy()
        r["Poste"] = [f"{NOMS_POSTE.get(l_, l_)} · {st_}" for l_, st_ in zip(r["ligne_poste"], r["statut"])]
        js_ = stats_joueurs(cle_donnees())
        r["xG / 90"] = js_["xg_90"].reindex(r.index)
        d_ = pd.DataFrame({"Joueur": r.index, "Poste": r["Poste"].values, "Titul.": r["titularisations"].values,
                           "Entrées": r["entrees"].values, "Min. / match joué": r["min_par_match"].values,
                           "% minutes": r["pct_minutes"].values, "xG / 90": r["xG / 90"].values})
        table_html(d_, {"Titul.": "%d", "Entrées": "%d", "Min. / match joué": "%.0f'", "% minutes": "%.0f %%",
                        "xG / 90": "%.2f"}, barre="% minutes", couleur_barre=NAVY)
        lecture(f"Titulaire possible : {qui(r['titularisations'].idxmax(), True)}, "
                f"{int(r['titularisations'].max())} titul.", "info")

    bloc("Les entrants : contexte et impact", tableau_entrants, "« Entré mené » = entré alors que l'équipe perdait")
    bloc("Joueurs de rotation (hors XI type)", rotation, "titularisations, entrées et temps de jeu")

    section("xG pour et contre, match par match", "Profil")

    def colonnes_xg():
        labels, m = libelle_match(charger("t1_matchs.csv"))
        fig, ax = graphique((14, 3.9))
        x = np.arange(len(m))
        l = 0.38
        b1 = ax.bar(x - l / 2, m["xg_pour"], l, color=TEAL, label="xG pour")
        b2 = ax.bar(x + l / 2, m["xg_contre"], l, color=ORANGE, label="xG contre")
        for b, v in list(zip(b1, m["xg_pour"])) + list(zip(b2, m["xg_contre"])):
            ax.text(b.get_x() + b.get_width() / 2, v, fmt(v, 1), ha="center", va="bottom", fontsize=8, fontweight="bold")
        ax.set_xticks(x, [f"{lb.split(' · ')[0]}\n{nom_abscisse(adv)}\n{int(bp)}-{int(bc)} {r}" for lb, adv, bp, bc, r in
                          zip(labels, m["adversaire"], m["buts_pour"], m["buts_contre"], m["resultat"])], fontsize=8)
        for e_, r in zip(ax.get_xticklabels(), m["resultat"]):
            e_.set_color({"V": VERT, "N": GRIS, "D": ROUGE}[r])
        ax.axvspan(len(m) - 5.5, len(m) - 0.5, color="#F1F5F0", zorder=0)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.legend(frameon=False, fontsize=9, loc="upper left")
        afficher(fig)
        dern = m.tail(5)
        lecture(f"5 derniers matchs : **{fmt(dern['xg_pour'].mean(), 2)}** xG créés, **{fmt(dern['xg_contre'].mean(), 2)}** "
                "concédés / match.", "faille" if dern["xg_contre"].mean() > dern["xg_pour"].mean() else "menace",
                resume="Forme")

    bloc("xG pour / contre par match", colonnes_xg, "J = n° du match du Celta dans la saison (≈ journée)", fiab="approx")

    m = charger("t1_matchs.csv")
    g, d = colonnes([1, 1.25])

    def dom_ext():
        t = m.groupby("lieu").agg(Matchs=("game_id", "size"), Pts=("points", "mean"), BP=("buts_pour", "mean"),
                                  BC=("buts_contre", "mean"), xGp=("xg_pour", "mean"), xGc=("xg_contre", "mean"))
        t = t.reindex([l for l in ("Dom.", "Ext.") if l in t.index])
        t.index = ["Domicile" if l == "Dom." else "Extérieur" for l in t.index]
        t.index.name = "Lieu"
        t = t.rename(columns={"Pts": "Points / match", "BP": "Buts pour / match", "BC": "Buts contre / match",
                              "xGp": "xG créés / match", "xGc": "xG concédés / match"})
        table_html(t.reset_index(), {"Matchs": "%d", "Points / match": "%.1f", "Buts pour / match": "%.1f",
                                     "Buts contre / match": "%.1f", "xG créés / match": "%.2f",
                                     "xG concédés / match": "%.2f"},
                   degrade={"xG créés / match": ("Greens", 0, 2), "xG concédés / match": ("Reds", 0, 2)}, police=13)
        if "Extérieur" in t.index and "Domicile" in t.index:
            e_, d_ = t.loc["Extérieur"], t.loc["Domicile"]
            lecture(f"À l'extérieur : **{fmt(e_['xG créés / match'], 2)}** xG créés, "
                    f"**{fmt(e_['xG concédés / match'], 2)}** concédés / match.", "info", resume="À l'extérieur")

    def tranches_xg():
        bornes, libs = [-0.01, 0.5, 1, 1.5, 2, 99], ["< 0,5 xG", "0,5 à 1", "1 à 1,5", "1,5 à 2", "> 2 xG"]
        lignes = []
        for lib, lo, hi in zip(libs, bornes[:-1], bornes[1:]):
            ligne = {"xG du match": lib}
            for col, quoi in (("xg_pour", "créés"), ("xg_contre", "concédés")):
                dedans = m[(m[col] > lo) & (m[col] <= hi)]
                ligne[f"Matchs · xG {quoi}"] = len(dedans)
                ligne[f"dom. / ext. ({quoi})"] = (f"{(dedans['lieu'] == 'Dom.').sum()} / "
                                                      f"{(dedans['lieu'] == 'Ext.').sum()}")
            lignes.append(ligne)
        t = pd.DataFrame(lignes)
        table_html(t, {"Matchs · xG créés": "%d", "Matchs · xG concédés": "%d"},
                   degrade={"Matchs · xG créés": ("Greens", 0, None), "Matchs · xG concédés": ("Reds", 0, None)},
                   police=13)
        peu = int((m["xg_pour"] < 1).sum())
        lecture(f"**{peu} matchs sur {len(m)}** sous 1 xG créé.", "faille" if peu >= len(m) / 2 else "info")

    with g:
        bloc("Domicile / extérieur", dom_ext, "moyennes par match", fiab="approx")
    with d:
        bloc("Combien d'xG par match ?", tranches_xg, "nombre de matchs par tranche d'xG créés et concédés",
             fiab="approx")



# ------------------------------------------------------------------ PAGE 2
def page_2():
    debut_page(2, ["2.1", "2.2", "2.3"])
    rel = charger("t2_relances_gardien.csv")
    prog = charger("t2_passes_progressives.csv")
    js = stats_joueurs(cle_donnees())

    section("Sortie de balle du gardien", "Avec ballon")
    g, d = colonnes(2)

    def relances():
        zone, pct = carte_9(rel["end_x"], rel["end_y"])
        courtes = (rel["type_relance"] == "Courte").mean() * 100
        lecture(f"Gardien vise **{zone}** · **{courtes:.0f} %** de relances courtes.", "info", resume="Relance")

    def relayeurs_terrain():
        r = rel.dropna(subset=["receveur"])
        g_ = r.groupby("receveur").agg(n=("end_x", "size"),
                                       courtes=("type_relance", lambda s_: (s_ == "Courte").mean() * 100))
        g_["pct"] = g_["n"] / len(rel) * 100
        carte_joueurs(g_, "pct", lambda r_: [f"{r_['pct']:.0f} % des relances",
                                             f"{r_['n'] / NB_MATCHS:.1f} / match · {r_['courtes']:.0f} % courtes"],
                      n=7, taille=(8, 5.4))
        top = g_.sort_values("n", ascending=False).index[:3]
        lecture(f"Presser {qui(top[0], True)} : 1er relais, {g_.loc[top[0], 'pct']:.0f} % des relances.", "faille",
                resume="Pressing sur la relance")

    with g:
        bloc("Où relance le gardien", relances, "point d'arrivée des relances du gardien")
    with d:
        bloc("Premiers relayeurs du gardien", relayeurs_terrain, "joueurs placés à leur poste du XI type",
             fiab="approx")

    section("Construction et progression", "Avec ballon")
    g, d = colonnes([1.3, 1])

    def construction_terrain():
        c = charger("t2_construction_touches.csv").dropna(subset=["player"])
        g_ = c["player"].value_counts().rename("n").to_frame()
        g_["par90"] = par_90(g_["n"])
        g_ = g_.dropna(subset=["par90"]).join(js[["metres_gagnes_90", "passes_progressives_90"]], how="left")
        carte_joueurs(g_, "par90", lambda r_: [f"{r_['par90']:.0f} ballons / 90",
                                               f"{fmt(r_['metres_gagnes_90'], 0)} m gagnés / 90",
                                               f"{fmt(r_['passes_progressives_90'], 1)} passes prog. / 90"],
                      n=8, taille=(8.6, 6.2))
        top = g_.sort_values("par90", ascending=False)
        mg = g_["metres_gagnes_90"].idxmax()
        lecture(f"Couper {qui(top.index[0], True)} et {qui(mg, True)}." if mg != top.index[0]
                else f"Couper {qui(mg, True)} de ses relais.", "menace", resume="Construction")
        st.caption("Ballons = touches dans leur moitié pendant la construction. Mètres gagnés = de combien ses passes "
                   "réussies rapprochent le ballon du but adverse.")

    def progressives_cotes():
        parts = parts_bandes(prog["y"].values)
        fig, ax = graphique((6, 3.2))
        couleurs = [VERT if v == parts.max() else "#9CA3AF" for v in parts.values]
        ax.bar(["Gauche", "Axe", "Droite"], parts.values, color=couleurs, width=0.6)
        for i, v in enumerate(parts.values):
            ax.text(i, v + 1, f"{v:.0f} %", ha="center", fontsize=13, fontweight="bold", color=TEXTE)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="x", labelsize=11)
        afficher(fig)
        cotes = parts["G"] + parts["D"]
        lecture(f"Ils progressent **{'par les côtés' if cotes > parts['Axe'] * 1.5 else 'côtés et axe'}** ({cotes:.0f} % côtés).",
                "info")

    with g:
        bloc("Qui touche le ballon en construction", construction_terrain,
             "joueurs à leur poste · ballons touchés, mètres gagnés et passes progressives par 90 min", fiab="approx")
    with d:
        bloc("Passes progressives : quel côté ?", progressives_cotes, "point de départ des passes progressives")



# ------------------------------------------------------------------ PAGE 3
def page_3():
    debut_page(3, ["3.1", "3.2", "3.3"])
    coul = charger("t3_couloirs.csv").set_index("couloir")["pct"].to_dict()
    moy = {c: CMP[f"pct_{c}"].median() for c in ORDRE_COULOIRS} if CMP is not None and len(CMP) >= 6 else None
    ent = charger("t3_entrees_surface.csv")

    section("Par où ils attaquent et qui entre dans la surface", "Avec ballon")
    g, d = colonnes(2)

    def couloirs():
        if not moy:
            carte_couloirs(coul, moy)
            return
        p_, fig, ax = terrain(taille=(8, 5.2))
        ecarts = {c: coul.get(c, 0) - moy[c] for c in ORDRE_COULOIRS}
        lim = max(4.0, max(abs(v) for v in ecarts.values()))
        for (y0, y1), nom in zip(zip(BORNES_Y5[:-1], BORNES_Y5[1:]), ORDRE_COULOIRS[::-1]):
            e_ = ecarts[nom]
            fond = ORANGE if e_ > 0 else "#2563EB"
            ax.add_patch(Rectangle((66.7, y0), 33.3, y1 - y0, facecolor=fond, alpha=0.08 + 0.55 * abs(e_) / lim,
                                   edgecolor="white", lw=2, zorder=1))
            couleur = ORANGE if e_ >= 2 else ("#1D4ED8" if e_ <= -2 else TEXTE)
            texte_blanc(ax, 64, (y0 + y1) / 2, f"{nom} : {coul.get(nom, 0):.0f} %", ha="right", va="center",
                        fontsize=11, fontweight="bold", color=TEXTE, zorder=4)
            ecart_txt = "≈ 0 pt" if abs(e_) < 0.5 else f"{'+' if e_ > 0 else '−'}{abs(e_):.0f} pts"
            texte_blanc(ax, 83.3, (y0 + y1) / 2, f"{ecart_txt}\n({LIGUE_COURT} {moy[nom]:.0f} %)",
                        ha="center", va="center", fontsize=11, fontweight="bold", color=couleur, zorder=4)
        ax.text(83.3, 101.5, "écart à la médiane des clubs", ha="center", va="bottom", fontsize=9, color=GRIS)
        afficher(fig)
        st.caption("Orange = ils utilisent ce couloir PLUS que les autres équipes ; bleu = MOINS.")
        cotes = coul.get("Couloir G", 0) + coul.get("Couloir D", 0)
        interieur = 100 - cotes
        cmp_cotes = CMP["pct_Couloir G"] + CMP["pct_Couloir D"]
        med_int = 100 - cmp_cotes.median()
        rang_int = int((100 - cmp_cotes > interieur).sum() + 1)
        top_c = max(coul, key=coul.get)
        debut = (f"Les côtés restent leurs couloirs **les plus utilisés** (gauche {coul.get('Couloir G', 0):.0f} %, "
                 f"droit {coul.get('Couloir D', 0):.0f} %)" if top_c in ("Couloir G", "Couloir D")
                 else f"Leur couloir n° 1 est **{top_c}** ({coul[top_c]:.0f} %)")
        if interieur - med_int >= 3:
            suite = (f", mais ils jouent **plus à l'intérieur que les autres équipes** : {interieur:.0f} % dans l'axe et "
                     f"les demi-espaces (médiane {med_int:.0f} %, {rang_int}e sur {NB_EQUIPES}). Fermer les côtés ne "
                     "suffit pas : milieu compact.")
        elif interieur - med_int <= -3:
            suite = (f", et **plus que les autres équipes** ({cotes:.0f} % sur les côtés, médiane {100 - med_int:.0f} %) : "
                     "défendre les ailes en priorité.")
        else:
            suite = ", dans la norme des autres équipes."
        lecture(("**Côtés d'abord**, mais plus intérieurs que la moyenne : milieu compact." if interieur - med_int >= 3 else ("**Très orientés côtés** : défendre les ailes en priorité." if interieur - med_int <= -3 else "Répartition **dans la norme** des autres équipes.")), "info", resume="Couloirs")

    def qui_entre_terrain():
        e = ent.dropna(subset=["player"])
        g_ = e.groupby("player").agg(n=("mode", "size"), tir=("suivie_tir", "mean"))
        modes = pd.crosstab(e["player"], e["mode"], normalize="index") * 100
        g_["mode"] = [f"{modes.loc[n].idxmax().lower()} {modes.loc[n].max():.0f} %" for n in g_.index]
        g_["par90"] = par_90(g_["n"])
        g_ = g_.dropna(subset=["par90"])
        carte_joueurs(g_, "par90", lambda r_: [f"{r_['par90']:.1f} entrées / match",
                                               f"{r_['tir'] * 100:.0f} % suivies d'un tir",
                                               f"surtout : {r_['mode']}"], n=7, taille=(8, 6.0))
        t3 = g_.sort_values("par90", ascending=False).head(3)
        lecture(f"Danger n° 1 dans la surface : {qui(t3.index[0], True)}, {t3['par90'].iloc[0]:.1f} / match.",
                "menace", resume="Surface")

    with g:
        bloc("Par où attaquent-ils, comparé aux autres ?", couloirs,
             "part des actions dans le dernier tiers par couloir, et écart avec la médiane des clubs")
    with d:
        bloc("Qui amène le ballon dans la surface", qui_entre_terrain,
             "joueurs placés à leur poste · 1re ligne = entrées / match · 2e = efficacité · 3e = façon d'entrer",
             fiab="approx")
        with st.expander("Le détail en tableaux (passeurs, centreurs, porteurs)"):
            for mode, libelle in (("Passe", "Passeurs"), ("Centre", "Centreurs"), ("Conduite", "Porteurs de balle")):
                e = ent[ent["mode"] == mode]
                if not len(e):
                    continue
                t = pd.DataFrame({"Entrées / 90": par_90(e["player"].value_counts()),
                                  "% suivies d'un tir": e.groupby("player")["suivie_tir"].mean() * 100}).dropna()
                t.index.name = libelle
                tableau(t.reset_index(), "Entrées / 90", "%.1f", {"% suivies d'un tir": "%.0f %%"}, n=4)

    # ---- Centres, côté par côté
    cent = charger("t3_centres.csv")
    if len(cent):
        ETAT["graphique"] = "Centres côté gauche / côté droit"
        cote_1 = cent["cote"].value_counts().idxmax()
        zone_1 = cent["zone_arrivee"].value_counts(normalize=True)
        st.markdown("")
        lecture(f"**{fmt(len(cent) / NB_MATCHS, 1)} centres / match**, surtout côté **{cote_1.lower()}**, "
                f"vers **{zone_1.index[0].lower()}**.", "menace", resume="Centres")
    for cote, couleur in (("Gauche", ORANGE), ("Droit", NAVY)):
        c = cent[cent["cote"] == cote]
        bandeau_cote(f"Centres côté {cote.lower()} · {fmt(len(c) / NB_MATCHS, 1)} / match · "
                     f"{fmt(c['reussi'].mean() * 100 if len(c) else np.nan, 0)} % réussis", couleur)
        if not len(c):
            st.caption("Aucun centre de ce côté.")
            continue
        arr_c = c["zone_arrivee"].value_counts(normalize=True) * 100
        typ_c = c["type_centre"].value_counts(normalize=True) * 100
        n1 = c["player"].value_counts()
        retenir(f"centres côté {cote.lower()}", [
            ("menace", f"Vers **{arr_c.index[0].lower()}** ({arr_c.iloc[0]:.0f} %), centre **{typ_c.index[0].lower()}**."),
            ("menace", f"Centreur n° 1 : {qui(n1.index[0], True)}, {n1.iloc[0] / NB_MATCHS:.1f} / match."),
        ], couleur)
        stats_c = c.groupby("player").agg(n=("reussi", "size"), reussis=("reussi", "mean"))
        stats_c["par90"] = par_90(stats_c["n"])
        stats_c = stats_c.dropna(subset=["par90"])
        c1, c2 = colonnes([1, 1.25])
        with c1:
            titre("D'où et vers où ?", "choisir un centreur ou voir tous les centres", "ok")
            joueurs = ["Tous les centreurs"] + list(c["player"].value_counts().index)
            choix = st.selectbox("Centreur", joueurs, key=f"centreur_{cote}", label_visibility="collapsed",
                                 format_func=lambda n_: n_ if n_ == "Tous les centreurs" else
                                 f"{libelle_joueur(n_)} · {(c['player'] == n_).sum()} centres")
            cc = c if choix == "Tous les centreurs" else c[c["player"] == choix]
            try:
                carte_centres(cc, cote, largeur=380)
            except Exception as erreur:
                st.info(f"Visuel indisponible : {erreur}")
            if len(cc):
                arr = cc["zone_arrivee"].value_counts(normalize=True) * 100
                dep_ = cc["zone_depart"].value_counts(normalize=True) * 100
                lecture(f"Surtout vers **{arr.idxmax().lower()}** ({arr.max():.0f} %), {len(cc)} centres.", "menace")
        with c2:
            titre("Qui centre de ce côté ?", "joueurs à leur poste · centres / match et % réussis", "ok")
            try:
                carte_joueurs(stats_c, "par90", lambda r_: [f"{r_['par90']:.1f} centres / match",
                                                            f"{r_['reussis'] * 100:.0f} % réussis"],
                              n=6, taille=(7.4, 4.6), police=10)
            except Exception as erreur:
                st.info(f"Visuel indisponible : {erreur}")
            titre("Type de centre de chaque joueur", "% de ses centres de ce côté · case foncée = son centre préféré",
                  "doute")
            types = pd.crosstab(c["player"], c["type_centre"], normalize="index").mul(100)
            colonnes_pct = list(types.columns)
            types.insert(0, "Centres", c["player"].value_counts())
            types["Zone visée n° 1"] = c.groupby("player")["zone_arrivee"].agg(lambda s_: s_.value_counts().index[0])
            types = types.sort_values("Centres", ascending=False).head(7)
            types.index = [libelle_joueur(n_) for n_ in types.index]
            types.index.name = "Joueur"
            table_html(types.reset_index(), {**{k: "%.0f %%" for k in colonnes_pct}, "Centres": "%d"},
                       degrade={k: ("Oranges", 0, 100) for k in colonnes_pct})
            typ = c["type_centre"].value_counts(normalize=True) * 100
            lecture(f"Centre dominant : **{typ.idxmax().lower()}** ({typ.max():.0f} %).", "info")

    # ---- Dernier geste
    bandeau_cote("Dernière passe", VIOLET)
    cles = charger("t3_passes_cles.csv")
    g, d = colonnes(2)

    def derniere_passe():
        zone, pct = carte_9(cles["x"], cles["y"])
        lecture(f"Dernière passe surtout depuis **{zone}** ({pct:.0f} %).", "menace")

    def passeurs():
        t = pd.DataFrame({"derniere": par_90(cles["player"].value_counts()),
                          "avant": par_90(cles["avant_derniere_joueur"].value_counts())}).fillna(0)
        t = t[t.sum(axis=1) > 0]
        carte_joueurs(t, "derniere", lambda r_: [f"{r_['derniere']:.2f} dern. passe / match",
                                                 f"{r_['avant']:.2f} avant-dern. / match"], n=8, taille=(8, 5.4))
        lecture(f"Passeur n° 1 : {qui(t['derniere'].idxmax(), True)}.", "menace")

    with g:
        bloc("Zone de la dernière passe", derniere_passe, "passes qui amènent un tir")
    with d:
        bloc("Passeurs du dernier geste", passeurs, "joueurs à leur poste · couleur = poste · cercle noir = 3 premiers",
             fiab="approx")


def carte_centres(c, cote, largeur=None):
    """Demi-terrain : zones de départ (sur l'aile) et d'arrivée (dans la surface) des centres d'un côté."""
    p, fig, ax = terrain(demi=True)
    haut = cote == "Gauche"
    def miroir(r):
        x0, y0, w, h = r
        return [r if haut else (x0, 100 - y0 - h, w, h)]
    depart = {"Près de la ligne de but": (94, 78.9, 6, 21.1), "Hauteur de la surface": (83, 78.9, 11, 21.1),
              "Avant la surface": (60, 63.2, 23, 36.8)}
    arrivee = {"Premier poteau": (94.2, 50, 5.8, 13.2), "Second poteau": (94.2, 36.8, 5.8, 13.2),
               "Point de penalty": (83, 36.8, 11.2, 26.4), "Côté de la surface (même côté)": (83, 63.2, 11.2, 15.7),
               "Côté opposé de la surface": (83, 21.1, 17, 15.7), "Retrait / entrée de surface": (70, 21.1, 13, 42.1)}
    colorier(ax, [miroir(r) for r in depart.values()], [(c["zone_depart"] == z).sum() for z in depart], len(c), police=10)
    colorier(ax, [miroir(r) for r in arrivee.values()], [(c["zone_arrivee"] == z).sum() for z in arrivee], len(c), police=10)
    texte_blanc(ax, 72, 98 if haut else 2, "départ", fontsize=9, color=GRIS, va="top" if haut else "bottom")
    afficher(fig, largeur)


# ------------------------------------------------------------------ PAGE 4
def page_4():
    debut_page(4, ["4.1", "4.2", "4.3"])
    b = TIRS_POUR[TIRS_POUR["but"]]

    def zones():
        z, pct = carte_zones_tir(TIRS_POUR, largeur=360)
        lecture(f"Tirs surtout en **{z.lower()}** ({pct:.0f} %).", "info", resume="Zones de tir")

    def buts_axe():
        t = TIRS_POUR
        axe = lambda d_: d_["y"].between(36.8, 63.2)
        pb = axe(b).mean() * 100 if len(b) else 0
        px_ = t.loc[axe(t), "xg"].sum() / max(t["xg"].sum(), 1e-9) * 100
        med = CMP["pct_buts_axe"].median() if CMP is not None and "pct_buts_axe" in CMP.columns else np.nan
        p_, fig, ax = terrain(demi=True)
        ax.add_patch(Rectangle((50, 36.8), 50, 26.4, facecolor=ORANGE, alpha=0.13, zorder=1))
        for yy in (36.8, 63.2):
            ax.plot([50, 100], [yy, yy], color=ORANGE, ls="--", lw=1.2, zorder=2)
        ax.scatter(t["x"], t["y"], s=20 + 600 * t["xg"], color="#9CA3AF", alpha=0.55, edgecolors="white", zorder=4)
        ax.scatter(b["x"], b["y"], s=300, marker="*", color=ORANGE, edgecolors=TEXTE, lw=0.8, zorder=6)
        texte_blanc(ax, 66, 50, f"Axe du but\n{pb:.0f} % des buts\n{px_:.0f} % des xG", ha="center", va="center",
                    fontsize=14, fontweight="bold", color=ORANGE, zorder=7)
        nb = max(len(b), 1)
        texte_blanc(ax, 66, 82, f"Côté gauche : {(b['y'] > 63.2).sum() / nb * 100:.0f} % des buts", ha="center",
                    fontsize=10, color=GRIS, zorder=7)
        texte_blanc(ax, 66, 18, f"Côté droit : {(b['y'] < 36.8).sum() / nb * 100:.0f} % des buts", ha="center",
                    fontsize=10, color=GRIS, zorder=7)
        afficher(fig, 360)
        txt = (f"**{pb:.0f} % de leurs buts** viennent de **l'axe du but**"
               + (f" (médiane {LIGUE_COURT} : {med:.0f} %)" if pd.notna(med) else "") + ". ")
        pn = position("pct_buts_axe_concedes", NOUS_EQ) if CMP is not None and "pct_buts_axe_concedes" in CMP.columns else None
        if pn is not None:
            txt += f"**{NOUS_EQ} encaisse {pn['v']:.0f} %** de ses buts dans l'axe (médiane {pn['med']:.0f} %)."
        lecture(f"**{pb:.0f} %** de leurs buts dans l'axe" + (f" ; {SIGLE_NOUS} y encaisse **{pn['v']:.0f} %**." if pn is not None else "."),
                "menace", resume="Axe du but")

    def tireurs_terrain():
        t = TIRS_POUR.groupby("player").agg(tirs=("x", "size"), buts=("but", "sum"), xg=("xg", "sum"))
        t["tirs90"] = par_90(t["tirs"])
        t = t.dropna(subset=["tirs90"])
        carte_joueurs(t, "tirs90", lambda r_: [f"{r_['tirs90']:.1f} tirs / match",
                                               f"{int(r_['buts'])} but{'s' if r_['buts'] > 1 else ''} · {r_['xg']:.1f} xG"],
                      n=6, taille=(5.4, 4.8), police=9.5)
        a = t.sort_values("tirs90", ascending=False).index[0]
        x_ = t.sort_values("xg", ascending=False).index[0]
        lecture(f"Tireur n° 1 : {qui(a, True)}" + (f" · plus dangereux : {qui(x_, True)}." if x_ != a else "."),
                "menace", resume="Tireurs")

    section("Où et qui : les zones de tir, l'axe du but, les tireurs", "Avec ballon")
    c0, c1, c2 = colonnes(3)
    with c0:
        bloc("D'où frappent-ils ?", zones, "% de tirs par zone ; orange = buts")
    with c1:
        bloc("Leurs buts viennent de l'axe", buts_axe, "étoiles = buts ; gris = tirs (taille = xG)", fiab="approx")
    with c2:
        bloc("Qui tire ?", tireurs_terrain, "à leur poste · tirs / match, buts et xG (estimé)")

    section(f"Comment ils marquent · {len(b)} buts ({fmt(len(b) / NB_MATCHS, 1)} / match)", "Avec ballon")
    for col, (champ, lib, coul_) in zip(colonnes(3), (("situation", "Situation des buts", TEAL),
                                                        ("partie_corps", "Surface de frappe", NAVY),
                                                        ("type_action", "Comment ?", ORANGE))):
        with col:
            titre(lib, "", "ok")
            if len(b):
                barres_h(b[champ].value_counts(), coul_, taille=(4.6, 2))
    with st.expander("Le détail des tireurs en tableau"):
        t = TIRS_POUR.assign(go=a_qualif(TIRS_POUR, "BigChance")).groupby("player").agg(
            Tirs=("x", "size"), Cadrés=("cadre", "sum"), Buts=("but", "sum"), **{"Gr. occ. Opta": ("go", "sum")},
            xG=("xg", "sum"))
        t["Tirs / 90"] = par_90(t["Tirs"])
        t["xG / tir"] = t["xG"] / t["Tirs"]
        t = t.dropna(subset=["Tirs / 90"])
        t.index = [libelle_joueur(n_) for n_ in t.index]
        t.index.name = "Joueur"
        tableau(t.reset_index()[["Joueur", "Tirs / 90", "Tirs", "Cadrés", "Buts", "Gr. occ. Opta", "xG", "xG / tir"]],
                "Tirs / 90", "%.1f", {"Tirs": "%d", "Cadrés": "%d", "Buts": "%d", "Gr. occ. Opta": "%d", "xG": "%.1f",
                                      "xG / tir": "%.2f"}, n=10)
        st.caption("Gr. occ. Opta = grosse occasion notée par l'opérateur Opta (donnée fiable). xG = estimation du "
                   "modèle maison (orange).")



# ------------------------------------------------------------------ PAGE 5
def page_5():
    debut_page(5, ["5.1", "5.2", "5.3"])
    tr = charger("t5_transitions.csv")
    cs = charger("t5_contres_subis.csv")
    cs = cs.assign(perte_x=100 - cs["recup_x"], perte_y=100 - cs["recup_y"])
    for col in ("xg", "minute", "periode", "lieu"):
        if col not in cs.columns:
            cs[col] = np.nan
    cs["zone_perte"] = [nom_zone9(a, b_) for a, b_ in zip(cs["perte_x"], cs["perte_y"])]
    cs["match"] = [f"{str(dt)[:10]} · {adv}" + (f" ({l})" if isinstance(l, str) and l else "")
                   for dt, adv, l in zip(cs["date"], cs["adversaire"], cs["lieu"])]

    section("Leurs transitions : quand ils récupèrent le ballon", "Avec ballon")
    g, d = colonnes(2)

    def recup():
        zone, pct = carte_9(tr["recup_x"], tr["recup_y"])
        lecture(f"Récupérations dangereuses surtout dans **{zone}**.", "menace")

    def acteurs():
        impl = tr["joueurs"].dropna().astype(str).str.split("|").explode().value_counts()
        t = impl.rename("n").to_frame()
        t["tirs"] = tr["tireur"].value_counts().reindex(t.index).fillna(0)
        minutes = MINUTES.reindex(t.index)
        t["par90"] = (t["n"] / minutes * 90).where(minutes >= MINUTES_MIN)
        t = t.dropna(subset=["par90"])
        carte_joueurs(t, "par90", lambda r_: [f"{r_['par90']:.2f} implications / match",
                                              f"{int(r_['n'])} actions · {int(r_['tirs'])} tirs"],
                      n=8, taille=(8, 5.4))
        a = t["par90"].idxmax()
        lecture(f"À notre perte, surveiller d'abord {qui(a, True)}.", "menace", resume="Leurs transitions")

    with g:
        bloc("Récupérations qui mènent au tir", recup, "récupération suivie d'un tir en moins de 15 s", fiab="approx")
    with d:
        bloc("Acteurs de leurs transitions", acteurs, "joueurs à leur poste · implication dans l'action récup → tir",
             fiab="approx")

    section("Leurs pertes de balle : nos occasions de contre", "Sans ballon")
    g, d = colonnes(2, [1, 1.1])
    buts_ = cs[cs["but"]].sort_values(["date", "minute"])

    def pertes():
        def dessus(ax):
            ax.scatter(cs["perte_x"], cs["perte_y"], s=30 + 900 * cs["xg"].fillna(0), color=NAVY, alpha=0.45,
                       edgecolors="white", zorder=5)
            ax.scatter(buts_["perte_x"], buts_["perte_y"], s=260, marker="X", color=ROUGE, edgecolors="white", zorder=7)
            vrais = buts_[["perte_x", "perte_y"]].to_numpy(dtype=float)
            places = ecarter(vrais + np.array([0, 5]), 15, 6)
            for k, ((lx, ly), (vx, vy)) in enumerate(zip(places, vrais)):
                ax.plot([vx, lx], [vy, ly], color=ROUGE, lw=0.7, alpha=0.7, zorder=7)
                texte_blanc(ax, lx, ly, str(k + 1), ha="center", va="bottom", fontsize=10, fontweight="bold",
                            color=ROUGE, zorder=8)
        zone, pct = carte_9(cs["perte_x"], cs["perte_y"], poids=cs["xg"].fillna(0), unite_poids="xG", dessus=dessus)
        st.caption("Zones colorées selon les xG concédés après les pertes (vert = le plus) ; points = pertes suivies "
                   "d'un tir adverse en moins de 15 s (taille = xG) ; croix rouges numérotées = buts encaissés "
                   "(voir le listing).")
        lecture(f"Presser à la perte : **{zone}**.", "faille", resume="Contre-pressing")

    def listing_buts():
        if buts_.empty:
            st.caption("Aucun but encaissé juste après une perte.")
            return
        l = pd.DataFrame({"N°": range(1, len(buts_) + 1), "Match": buts_["match"].values,
                          "Minute": [f"{int(m)}' ({p_})" if pd.notna(m) else "–" for m, p_ in
                                     zip(buts_["minute"], buts_["periode"])],
                          "Perte de": buts_["perdu_par"].values, "Zone de la perte": buts_["zone_perte"].values,
                          "Buteur": buts_["tireur"].values, "Délai": [f"{d_:.0f} s" for d_ in buts_["delai_s"]],
                          "xG": buts_["xg"].round(2).values})
        table_html(l, {"N°": "%d", "xG": "%.2f"})
        z = buts_["zone_perte"].value_counts()
        lecture(f"**{len(buts_)} buts** encaissés juste après une perte.", "faille")

    with g:
        bloc("Où ils perdent le ballon", pertes, f"pertes suivies d'un tir adverse en moins de 15 s (sens d'attaque {DE_EQ})",
             fiab="approx")
    with d:
        bloc("Pertes qui ont coûté un but : listing vidéo", listing_buts, "numéros = croix rouges sur la carte",
             fiab="approx")

    g, d = colonnes(2)

    def perdeurs():
        t = cs.groupby("perdu_par").agg(pertes=("xg", "size"), xg=("xg", "sum"), buts=("but", "sum"))
        t["Pertes → tir / 90"] = par_90(t["pertes"])
        t = t.sort_values(["xg", "pertes"], ascending=False)
        t.index.name = "Joueur"
        d_ = t.reset_index().rename(columns={"pertes": "Pertes → tir adverse", "xg": "xG concédés",
                                             "buts": "Buts encaissés"})
        d_["Joueur"] = [libelle_joueur(n_) for n_ in d_["Joueur"]]
        tableau(d_[["Joueur", "xG concédés", "Pertes → tir adverse", "Buts encaissés", "Pertes → tir / 90"]],
                "xG concédés", "%.2f", {"Pertes → tir adverse": "%d", "Buts encaissés": "%d",
                                        "Pertes → tir / 90": "%.2f"}, n=8)
        a = t.index[0]
        lecture(f"Cible du pressing : {qui(a, True)}.", "faille", resume="Joueur à presser")

    def grosses_sans_but():
        gs = cs[~cs["but"] & (cs["xg"] >= 0.10)].sort_values("xg", ascending=False)
        if gs.empty:
            st.caption("Aucune perte n'a amené de grosse occasion (xG ≥ 0,10) sans but.")
            return
        l = pd.DataFrame({"Match": gs["match"].values,
                          "Minute": [f"{int(m)}' ({p_})" if pd.notna(m) else "–" for m, p_ in zip(gs["minute"], gs["periode"])],
                          "Perte de": gs["perdu_par"].values, "Zone de la perte": gs["zone_perte"].values,
                          "Tireur": gs["tireur"].values, "xG": gs["xg"].values})
        table_html(l, {"xG": "%.2f"}, degrade={"xG": ("Reds", None, None)}, police=12)
        lecture(f"**{len(gs)}** grosses occasions offertes après une perte, sans but.", "faille")

    with g:
        bloc("Qui perd les ballons qui coûtent cher", perdeurs,
             f"dernier joueur {DE_EQ} à toucher le ballon avant le tir adverse ; trié par xG concédés", fiab="approx")
    with d:
        bloc("Grosses occasions concédées après une perte, sans but", grosses_sans_but, "xG ≥ 0,10 · listing vidéo",
             fiab="approx")



# ------------------------------------------------------------------ PAGE 6
def page_6():
    debut_page(6, ["6.1", "6.2", "6.3"])
    rec = charger("t6_recuperations.csv")
    h = IND.loc["6.3", "valeur_num"] if "6.3" in IND.index else np.nan

    section(f"Où et comment {EQUIPE} récupère le ballon", "Sans ballon")
    g, d = colonnes(2)

    def ou_recup():
        zone, pct = carte_9(rec["x"], rec["y"], ligne_x=h / 1.05 if pd.notna(h) else None,
                            legende_ligne=f"hauteur moyenne : {fmt(h, 0)} m")
        lecture(f"Récupèrent surtout dans **{zone}** ({pct:.0f} %).", "info", resume="Zone de récupération")

    def nuage_pressing():
        if CMP is None or len(CMP) < 6:
            st.info(f"Comparatif {LIGUE_NOM} indisponible.")
            return
        d_ = CMP[["equipe", "ppda", "recup_hautes_match"]].copy()
        d_["nom"] = d_["equipe"]
        nuage(d_, "ppda", "recup_hautes_match", "PPDA (à droite = pressing plus intense)",
              "Récupérations hautes / match", inverser_x=True, n_top=0,
              surbrillance={EQUIPE: ORANGE, NOUS_EQ: NAVY}, quadrant="Pressing intense et efficace")
        r = CMP.set_index("equipe")
        moins_ = r.loc[EQUIPE, 'ppda'] > r['ppda'].median()
        lecture(f"PPDA **{fmt(r.loc[EQUIPE, 'ppda'])}** : pressing **{'moins' if moins_ else 'plus'}** intense que la médiane.",
                "faille" if moins_ else "menace", resume="Intensité")

    with g:
        bloc("Où ils récupèrent le ballon", ou_recup, fiab="ok")
    with d:
        bloc(f"Pressing : {EQUIPE} face aux autres clubs", nuage_pressing, f"chaque point = un club de {LIGUE_NOM}")

    section(f"Intensité du pressing {DE_EQ} : selon le moment et selon l'adversaire", "Sans ballon",
            "PPDA = passes laissées à l'adversaire avant une action défensive (bas = pressing intense)")
    g, d = colonnes([1, 1.5])

    def tranches():
        t = charger("t6_ppda_tranches.csv")
        fig, ax = graphique((6, 3.2))
        ax.bar(t["tranche"], t["ppda"], color=[VERT if v == t["ppda"].min() else ROUGE if v == t["ppda"].max()
                                               else "#C9CFC4" for v in t["ppda"]])
        for i, v in enumerate(t["ppda"]):
            ax.text(i, v, f"{fmt(v)}", ha="center", va="bottom", fontsize=10, fontweight="bold")
        ax.set_ylabel("PPDA (bas = pressing intense)", fontsize=9)
        afficher(fig)
        fort = t.loc[t["ppda"].idxmin(), "tranche"]
        faible = t.loc[t["ppda"].idxmax(), "tranche"]
        lecture(f"Pressent le plus **{fort}**, le moins **{faible}**.", "info", resume="Moment du pressing")

    def ppda_matchs():
        labels, m = libelle_match(charger("t1_matchs.csv"))
        m["label"] = labels
        m = m.sort_values("ppda", ascending=False).reset_index(drop=True)
        med = CMP["ppda"].median() if CMP is not None and len(CMP) >= 6 else np.nan
        fig, ax = graphique((9, 3.4))
        couleurs = [VERT if v <= m["ppda"].quantile(0.25) else ROUGE if v >= m["ppda"].quantile(0.75) else "#C9CFC4"
                    for v in m["ppda"]]
        ax.bar(range(len(m)), m["ppda"], color=couleurs)
        for i, (v, r) in enumerate(zip(m["ppda"], m["resultat"])):
            ax.text(i, v, f"{fmt(v, 0)}\n{r}", ha="center", va="bottom", fontsize=8.5, fontweight="bold",
                    color={"V": VERT, "N": GRIS, "D": ROUGE}.get(r, GRIS))
        if pd.notna(med):
            ax.axhline(med, color=TEXTE, ls="--", lw=1)
            ax.text(len(m) - 0.5, med, f"médiane {LIGUE_COURT}", fontsize=8, va="bottom", ha="right")
        ax.set_xticks(range(len(m)), m["label"], rotation=35, ha="right", fontsize=8.5)
        ax.set_ylabel("PPDA du Celta", fontsize=9)
        ax.margins(y=0.18)
        afficher(fig)
        lecture(f"Pressing {DE_EQ}, du plus faible au plus intense.", "info")

    with g:
        bloc("Selon le moment du match", tranches, "PPDA par tranche de 15 minutes")
    with d:
        bloc(f"Selon l'adversaire : PPDA {DE_EQ} match par match", ppda_matchs, "trié par intensité", fiab="approx")



# ------------------------------------------------------------------ PAGE 7
def page_7():
    debut_page(7, ["7.1", "7.2", "7.3"])
    section("D'où vient le danger quand on les attaque", "Sans ballon")
    g, d = colonnes(2)

    def zones():
        z, pct = carte_zones_tir(TIRS_CONTRE, largeur=400)
        lecture(f"Adversaires frappent surtout en **{z.lower()}** ({pct:.0f} %).", "faille", resume="Zone de tir")

    def cote_attaque():
        a = charger("t7_couloirs_adverses.csv")
        pct = (a["couloir"].value_counts(normalize=True) * 100).to_dict()
        etiq = {"Couloir G": f"Couloir droit {SIGLE}", "Demi-esp. G": f"Demi-esp. droit {SIGLE}", "Axe": "Axe",
                "Demi-esp. D": f"Demi-esp. gauche {SIGLE}", "Couloir D": f"Couloir gauche {SIGLE}"}
        carte_couloirs(pct, etiquettes=etiq)
        top = max(pct, key=pct.get)
        lecture(f"Côté le plus attaqué : **{etiq[top]}** ({pct[top]:.0f} %).", "faille", resume="Côté faible")

    with g:
        bloc("Où frappent leurs adversaires", zones, "tirs concédés ; points orange = buts encaissés")
    with d:
        bloc("Côté attaqué par l'adversaire", cote_attaque, f"vu du côté {DE_EQ} ({SIGLE})")

    def comment():
        s = TIRS_CONTRE.groupby("situation")["xg"].sum().sort_values(ascending=False)
        part = s / s.sum() * 100
        barres_h(part, ROUGE, " %", taille=(6, 2.4))
        lecture(f"Danger concédé surtout en **{part.index[0].lower()}** ({part.iloc[0]:.0f} %).", "faille",
                resume="Comment ils concèdent")

    section("Comment ils concèdent", "Sans ballon")
    g, d = colonnes(2)
    with g:
        bloc("Comment ils concèdent le danger", comment, "part des xG concédés par type d'action", fiab="approx")
    with d:
        bloc("Grosses occasions concédées : d'où ?", carte_occasions_concedees,
             "1re mi-temps / 2e mi-temps / buts encaissés", fiab="approx")

    st.caption("Le gardien (zones du but, sorties, jeu au pied) a son onglet : « 13. Gardien ».")


ZONES_BUT = [("HighLeft", "Haut gauche"), ("HighCentre", "Haut centre"), ("HighRight", "Haut droite"),
             ("LowLeft", "Bas gauche"), ("LowCentre", "Bas centre"), ("LowRight", "Bas droite")]


def cadres_concedes():
    """Tirs cadrés concédés (but ou arrêt du gardien), hors penalty et hors tirs contrés par un défenseur."""
    t = TIRS_CONTRE
    c = t[t["type"].isin(["Goal", "SavedShot"]) & ~a_qualif(t, "Blocked") & ~a_qualif(t, "Penalty")].copy()
    c["zone_but"] = None
    for z, _ in ZONES_BUT:
        c.loc[a_qualif(c, z), "zone_but"] = z
    return c


def repere_gardiens():
    chemin = DOSSIER_BASE / "gardiens_ligue.json"
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}


def stats_zones_but():
    c = cadres_concedes()
    ref = repere_gardiens()
    lignes = []
    for z, lib in ZONES_BUT:
        cz = c[c["zone_but"] == z]
        n, b = len(cz), int(cz["but"].sum())
        lignes.append({"z": z, "Zone (vue du tireur)": lib, "Cadrés": n, "Buts": b,
                       "% arrêtés": (1 - b / n) * 100 if n else np.nan,
                       "Repère ligues": ref.get(z, {}).get("pct_arrets", np.nan)})
    return pd.DataFrame(lignes), c, ref


def carte_but():
    """Le but découpé en 6 zones : buts / tirs cadrés et % d'arrêts du gardien (rouge = zone faible)."""
    t, c, ref = stats_zones_but()
    fig, ax = plt.subplots(figsize=(7.32, 3.2))
    for k, r in t.iterrows():
        col, ligne = k % 3, 1 - k // 3
        x0, y0 = col * 2.44, ligne * 1.22
        pct = r["% arrêtés"]
        rref = r["Repère ligues"]
        if pd.isna(pct):
            fond = "#F3F4F6"
        else:
            ecart = (pct - (rref if pd.notna(rref) else 70)) / 30
            fond = CMAP_ZONES(0.5 + 0.5 * max(-1, min(1, ecart)))
        ax.add_patch(Rectangle((x0, y0), 2.44, 1.22, facecolor=fond, edgecolor="white", lw=3, alpha=0.85))
        txt = (f"{int(r['Buts'])} but{'s' if r['Buts'] > 1 else ''} / {int(r['Cadrés'])} cadrés\n"
               + (f"{pct:.0f} % arrêtés" if pd.notna(pct) else "aucun tir")
               + (f"\n(ligues : {rref:.0f} %)" if pd.notna(rref) else ""))
        texte_blanc(ax, x0 + 1.22, y0 + 0.61, txt, ha="center", va="center", fontsize=10.5, fontweight="bold",
                    color=TEXTE)
    ax.plot([0, 0, 7.32, 7.32], [0, 2.44, 2.44, 0], color=TEXTE, lw=6, solid_capstyle="round")
    ax.set_xlim(-0.3, 7.62)
    ax.set_ylim(-0.25, 2.7)
    ax.axis("off")
    ax.text(0, -0.2, "← gauche du tireur (droite du gardien)", fontsize=9, color=GRIS, va="top")
    ax.text(7.32, -0.2, "droite du tireur (gauche du gardien) →", fontsize=9, color=GRIS, va="top", ha="right")
    afficher(fig)
    tot = len(c)
    pct_tot = (1 - c["but"].mean()) * 100 if tot else np.nan
    pos = position("pct_arrets", EQUIPE)
    faible = t[(t["Cadrés"] >= 3)].copy()
    faible["ecart"] = faible["% arrêtés"] - faible["Repère ligues"].fillna(70)
    if len(faible):
        z = faible.sort_values("ecart").iloc[0]
        lecture(f"Zone faible : **{z['Zone (vue du tireur)'].lower()}** (vu du tireur), {int(z['Buts'])} buts sur "
                f"{int(z['Cadrés'])} cadrés.", "faille", resume="Gardien")
    st.caption(f"{pct_tot:.0f} % des tirs cadrés arrêtés" + (f" ({pos['rang']})" if pos else "")
               + ". Peu de tirs par zone : une tendance à vérifier en vidéo.")


def tableau_gardien():
    t, c, ref = stats_zones_but()
    gk = NOUS[NOUS["type"] == "Save"]["player"].value_counts()
    t = t.drop(columns="z")
    table_html(t, {"Cadrés": "%d", "Buts": "%d", "% arrêtés": "%.0f %%", "Repère ligues": "%.0f %%"},
               degrade={"% arrêtés": ("RdYlGn", 40, 100)}, police=13)
    tot = len(c)
    if tot:
        ref_tot = ref.get("total", {}).get("pct_arrets")
        lecture(f"{nom_court(gk.index[0]) if len(gk) else 'Le gardien'} arrête **{(1 - c['but'].mean()) * 100:.0f} %** "
                f"des tirs cadrés" + (f" (ligues : {ref_tot:.0f} %)." if ref_tot else "."), "info")
    if not ref:
        st.caption("Repère des ligues disponible après la prochaine extraction (aspiration.py).")


# ------------------------------------------------------------------ PAGE 8
def page_8():
    debut_page(8, ["8.1", "8.2", "8.3"])
    corners, cfs = cpa(True, "corner"), cpa(True, "cf")
    for cote, couleur in (("Gauche", ORANGE), ("Droit", NAVY)):
        c, f = corners[corners["cote"] == cote], cfs[cfs["cote"] == cote]
        bandeau_cote(f"Côté {cote.lower()} · {fmt(len(c) / NB_MATCHS, 1)} corners et {fmt(len(f) / NB_MATCHS, 1)} "
                     "coups francs / match", couleur)
        items = []
        for data, lib in ((c, "Corners"), (f, "Coups francs")):
            zn, pz = zone_n1(data)
            if zn:
                items.append(("menace", f"{lib} : visent **{zn}** ({pz:.0f} %)."))
        tout_ = pd.concat([c, f])
        if len(tout_):
            t1 = tout_["player"].value_counts().index[0]
            tr_ = tout_[tout_["player"] == t1]["trajectoire"].mode()
            items.append(("info", f"Tireur : {qui(t1, True)}, ballon **{tr_.iloc[0].lower() if len(tr_) else '?'}**."))
        retenir(f"CPA côté {cote.lower()}", items, couleur)
        c1, c2, c3 = colonnes([1, 1, 1])
        for col, data, lib in ((c1, c, "Zones visées sur corner"), (c2, f, "Zones visées sur coup franc")):
            with col:
                titre(lib, "", "ok")
                if len(data):
                    z, courts = carte_cpa(data, cote, couleur)
                else:
                    st.caption("Aucun.")
        with c3:
            titre("Tireurs et pied", "trajectoire déduite du pied", "approx")
            tout = pd.concat([c.assign(genre="Corners"), f.assign(genre="Coups francs")])
            if len(tout):
                t = tout.groupby("player").agg(**{"Par match": ("genre", "size"),
                                                   "Pied": ("pied", lambda s: s.mode().iloc[0]),
                                                   "Trajectoire": ("trajectoire", lambda s: s.mode().iloc[0])})
                t["Par match"] = t["Par match"] / NB_MATCHS
                t.index = [libelle_joueur(n_) for n_ in t.index]
                t.index.name = "Tireur"
                tableau(t.reset_index(), "Par match", "%.1f", n=4)
                st.caption("Trajectoire déduite du pied : un droitier à gauche (ou un gaucher à droite) donne un "
                           "ballon rentrant vers le but.")

    g, d = colonnes(2)

    def cibles():
        tout = pd.concat([corners.assign(genre="Corner"), cfs.assign(genre="Coup franc")])
        t = pd.crosstab(tout["receveur"], tout["genre"])
        t["Total / match"] = t.sum(axis=1) / NB_MATCHS
        cpa_tirs = TIRS_POUR[TIRS_POUR["situation"].isin(SITUATIONS_CPA)]
        t["Tirs sur CPA"] = cpa_tirs["player"].value_counts().reindex(t.index).fillna(0)
        cible_1 = t["Total / match"].idxmax()
        t.index = [libelle_joueur(n_) for n_ in t.index]
        t.index.name = "Joueur"
        tableau(t.reset_index(), "Total / match", "%.2f",
                {c: "%d" for c in t.columns if c != "Total / match"}, n=7)
        lecture(f"Cible n° 1 sur CPA : {qui(cible_1, True)}.", "menace", resume="Cible sur CPA")
        st.caption(f"Joueur trouvé = 1er joueur {DE_EQ} à toucher le ballon après le corner ou le coup franc (≈).")

    def buteurs():
        c = TIRS_POUR[TIRS_POUR["situation"].isin(SITUATIONS_CPA)]
        t = c.groupby("player").agg(**{"Tirs CPA": ("x", "size"), "xG CPA": ("xg", "sum")})
        b = c[c["but"]]
        for sit, lib in (("Corner", "Buts corner"), ("Coup franc direct", "Buts CF direct"), ("Autre CPA", "Buts autre CPA")):
            t[lib] = b[b["situation"] == sit]["player"].value_counts().reindex(t.index).fillna(0)
        t["Buts CPA"] = t[["Buts corner", "Buts CF direct", "Buts autre CPA"]].sum(axis=1)
        danger_1 = t["xG CPA"].idxmax()
        t.index = [libelle_joueur(n_) for n_ in t.index]
        t.index.name = "Joueur"
        tableau(t.reset_index(), "xG CPA", "%.2f", {k: "%d" for k in t.columns if k != "xG CPA"}, n=7)
        lecture(f"{int(t['Buts CPA'].sum())} but(s) sur CPA · danger n° 1 : {qui(danger_1, True)}.", "menace",
                resume="Danger sur CPA")
        st.caption("Autre CPA = coup franc indirect ou touche.")

    with g:
        bloc("Joueurs recherchés sur CPA", cibles, "nombre de fois où le joueur est trouvé", fiab="approx")
    with d:
        bloc("Buteurs et tireurs sur CPA", buteurs, "classés par danger créé (xG estimé)", fiab="approx")

    def surfaces():
        c = TIRS_POUR[TIRS_POUR["situation"].isin(SITUATIONS_CPA)]
        t = c.groupby("partie_corps").agg(Tirs=("x", "size"), Buts=("but", "sum"), xG=("xg", "sum"))
        t["xG / tir"] = t["xG"] / t["Tirs"]
        t["% des tirs"] = t["Tirs"] / t["Tirs"].sum() * 100
        t.index.name = "Surface"
        tableau(t.reset_index(), "% des tirs", "%.0f %%", {"Tirs": "%d", "Buts": "%d", "xG": "%.2f", "xG / tir": "%.2f"})
        lecture(f"Sur CPA, ils frappent surtout **{t['% des tirs'].idxmax().lower()}**.", "menace",
                resume="Surface de frappe")

    bloc("Surface de frappe sur CPA", surfaces, "tête, pied droit, pied gauche")


# ------------------------------------------------------------------ PAGE 9
def qui_repousse():
    """Joueurs de l'équipe analysée qui interviennent dans les 6 s après un corner ou un coup franc adverse."""
    adverses = pd.concat([cpa(False, "corner"), cpa(False, "cf")])
    gestes = NOUS[NOUS["type"].isin(["Clearance", "Interception", "Claim", "Punch", "KeeperPickup"])
                  | ((NOUS["type"] == "Aerial") & (NOUS["outcome_type"] == "Successful"))]
    lignes = []
    for gid, a in adverses.groupby("game_id"):
        gg = gestes[gestes["game_id"] == gid]
        for t in a["temps_s"]:
            s = gg[(gg["temps_s"] > t) & (gg["temps_s"] <= t + 6)]
            lignes += list(zip(s["player"], s["type"]))
    if not lignes:
        return pd.DataFrame()
    d = pd.DataFrame(lignes, columns=["player", "type"])
    d["type"] = d["type"].replace({"Aerial": "Duel aérien gagné", "Clearance": "Dégagement", "Interception": "Interception",
                                   "Claim": "Sortie aérienne", "Punch": "Sortie aérienne", "KeeperPickup": "Sortie aérienne"})
    t = pd.crosstab(d["player"], d["type"])
    t["Interventions / match"] = t.sum(axis=1) / NB_MATCHS
    t.index.name = "Joueur"
    return t


def page_9():
    debut_page(9, ["9.1", "9.2", "9.3"])
    corners, cfs = cpa(False, "corner"), cpa(False, "cf")
    for cote, couleur in (("Gauche", ORANGE), ("Droit", NAVY)):
        c, f = corners[corners["cote"] == cote], cfs[cfs["cote"] == cote]
        cote_aja = "droit" if cote == "Gauche" else "gauche"
        bandeau_cote(f"CPA adverses depuis le côté {cote_aja} {DE_EQ} · {fmt(len(c) / NB_MATCHS, 1)} corners et "
                     f"{fmt(len(f) / NB_MATCHS, 1)} coups francs subis / match", couleur)
        items = []
        for data, lib in ((c, "Corners"), (f, "Coups francs")):
            zn, pz = zone_n1(data)
            if zn:
                items.append(("faille", f"{lib} adverses : visent **{zn}** ({pz:.0f} %)."))
        pb_ = charger("t9_corners_subis.csv")
        pb_ = pb_[(pb_["cote"] == cote) & (pb_["premier_ballon"] != "Indéterminé")] if pb_ is not None else None
        if pb_ is not None and len(pb_):
            part_ = (pb_["premier_ballon"] == "Défense").mean() * 100
            items.append(("faille" if part_ < 70 else "info", f"1er ballon gagné : **{part_:.0f} %** des corners."))
        retenir(f"CPA adverses depuis le côté {cote_aja} {DE_EQ}", items, couleur)
        if cote == "Gauche" and "9.3" in IND.index and pd.notna(IND.loc["9.3", "valeur_num"]):
            r93 = IND.loc["9.3"]
            ETAT["graphique"] = "Premier ballon sur les corners de ce côté"
            ETAT["resume"].append({"theme": "Premier ballon", "ton": "faille" if r93["statut"] == "Point faible" else "info",
                                   "texte": f"1er ballon gagné sur **{r93['valeur']}** des corners subis "
                                            f"({r93['rang']}).", "graphique": ETAT["graphique"], "prioritaire": True})
        c1, c2, c3 = colonnes([1, 1, 1])
        with c3:
            titre("Premier ballon sur les corners de ce côté", "qui gagne le 1er ballon dans les 4 s", "approx")
            cs_ = charger("t9_corners_subis.csv")
            cs_ = cs_[(cs_["cote"] == cote) & (cs_["premier_ballon"] != "Indéterminé")] if cs_ is not None else None
            if cs_ is not None and len(cs_):
                part = (cs_["premier_ballon"] == "Défense").mean() * 100
                st.markdown(f'<div style="font-size:30px;font-weight:800;color:{VERT if part >= 70 else ROUGE}">'
                            f'{part:.0f} %</div><div class="sous">des premiers ballons gagnés par {EQUIPE} '
                            f'({len(cs_)} corners jugés)</div>', unsafe_allow_html=True)
                gagneurs = cs_[cs_["premier_ballon"] == "Défense"]["premier_ballon_joueur"].value_counts().head(4)
                if len(gagneurs):
                    table_html(gagneurs.rename("1ers ballons").rename_axis("Joueur").reset_index(), {"1ers ballons": "%d"},
                               barre="1ers ballons", couleur_barre=couleur)
        for col, data, lib in ((c1, c, "Zones visées sur corner"), (c2, f, "Zones visées sur coup franc")):
            with col:
                titre(lib, "", "ok")
                if len(data):
                    z, courts = carte_cpa(data, cote, couleur)
                else:
                    st.caption("Aucun.")

    g, d = colonnes(2)

    def repousse():
        t = qui_repousse()
        if not len(t):
            st.info("Aucune intervention détectée.")
            return
        r1 = t["Interventions / match"].idxmax()
        t.index = [libelle_joueur(n_) for n_ in t.index]
        t.index.name = "Joueur"
        tableau(t.reset_index(), "Interventions / match", "%.2f", {c: "%d" for c in t.columns if c != "Interventions / match"}, n=7)
        lecture(f"Repousse le plus : {qui(r1, True)}.", "info")

    def tirs_concedes():
        cp = TIRS_CONTRE[TIRS_CONTRE["situation"].isin(SITUATIONS_CPA)]
        carte_zones_tir(cp, largeur=380, couleurs_points={"Corner": (ORANGE, "Corner"), "Coup franc direct": (NAVY, "Coup franc direct"),
                                             "Autre CPA": (VIOLET, "CF indirect / touche")})
        s = cp["situation"].value_counts()
        lecture(f"{len(cp)} tirs concédés sur CPA, **{int(cp['but'].sum())} buts**.", "info", resume="Tirs concédés")

    with g:
        bloc("Qui repousse le plus", repousse, "dans les 6 s après un corner ou un coup franc adverse")
    with d:
        bloc("Tirs concédés sur CPA", tirs_concedes, "orange = corner · bleu = coup franc direct · violet = indirect / touche")

    def surfaces():
        cp = TIRS_CONTRE[TIRS_CONTRE["situation"].isin(SITUATIONS_CPA)]
        t = cp.groupby("partie_corps").agg(Tirs=("x", "size"), Buts=("but", "sum"), xG=("xg", "sum"))
        t["% des tirs"] = t["Tirs"] / t["Tirs"].sum() * 100
        t.index.name = "Surface"
        tableau(t.reset_index(), "% des tirs", "%.0f %%", {"Tirs": "%d", "Buts": "%d", "xG": "%.2f"})
        lecture(f"Sur CPA, difficulté surtout **{t['xG'].idxmax().lower()}**.", "faille", resume="Point faible")

    bloc("Surface de frappe concédée sur CPA", surfaces, "où ça pêche : jeu de tête ou second ballon au pied",
         fiab="approx")


# ------------------------------------------------------------------ PAGE 10
def page_10():
    debut_page(10, ["10.1", "10.2", "10.3"])
    js = scores_joueurs()              # joueurs réguliers seulement ; pas de défenseur en « menace »
    js["decisifs"] = js["buts"] + js["passes_dec"]
    pos, _ = schema_xi(cle_donnees())
    roles = {r.nom: (pos.loc[n, "ligne_poste"] if n in pos.index else "Autre") for n, r in js.iterrows()}
    roles = {k: ("Autre" if v == "Gardien" else v) for k, v in roles.items()}
    section("Les joueurs à cibler", "Profil", "couleur = poste · cercle noir = les 3 à cibler")

    g, d = colonnes(2)
    with g:
        bloc("Menace : finition et création",
             lambda: nuage(js, "grosses_occasions_90", "passes_cles_90", "Grosses occasions Opta / 90 (finit)",
                           "Passes qui amènent un tir / 90 (crée)", taille="decisifs",
                           lib_taille="buts + passes décisives", top="menace", roles=roles),
             "comptages Opta uniquement (pas de modèle xG) : grosse occasion notée par Opta, passe reliée au tir",
             fiab="ok")
        top = js.nlargest(3, "menace")
        lecture("À neutraliser : " + ", ".join(qui(n_, True) for n_ in top.index[:2]) + ".", "menace",
                resume="Menaces")
    with d:
        bloc("Créateur : sollicité et progression",
             lambda: nuage(js, "ballons_touches_90", "metres_gagnes_90", "Ballons touchés / 90 (sollicité)",
                           "Mètres gagnés par la passe / 90 (fait avancer)", taille="transitions_90",
                           lib_taille="implication dans les transitions", top="createur", roles=roles),
             "celui qu'on cherche, qui fait avancer l'équipe et qu'on trouve vite en transition", fiab="approx")
        top = js.nlargest(3, "createur")
        lecture("Moteurs du jeu : " + ", ".join(qui(n_, True) for n_ in top.index[:2]) + ".", "menace",
                resume="Créateurs")

    g, d = colonnes(2)
    with g:
        bloc("Maillons faibles à attaquer",
             lambda: nuage(js, "pertes_balle_90", "duels_perdus_90", "Pertes de balle / 90",
                           "Duels perdus / 90 (dribblé + aérien perdu)", taille="dribbles_subis_90",
                           lib_taille="dribbles subis", top="faible", quadrant="Cible prioritaire", roles=roles),
             "qui perd le ballon et ses duels : joueur à presser et à défier", fiab="approx")
        top = js.nlargest(3, "faible")
        lecture("À attaquer : " + ", ".join(qui(n_, True) for n_ in top.index[:2]) + ".", "faille",
                resume="Maillons faibles")
    with d:
        titre("Fiche rapide des joueurs", f"joueurs ayant joué au moins {MINUTES_MIN} minutes · seule la colonne "
              "xG est estimée (modèle maison), le reste est compté par Opta", "ok")
        t = js[["minutes", "buts", "passes_dec", "grosses_occasions_90", "passes_cles_90", "xg_90", "ballons_touches_90",
                "metres_gagnes_90", "pertes_balle_90", "pct_duels_gagnes"]].sort_values("minutes", ascending=False)
        t.index = [libelle_joueur(n_).replace(" · ", " — ") for n_ in t.index]
        t.index.name = "Joueur (poste, statut)"
        t.columns = ["Min.", "Buts", "P. déc.", "Gr. occ./90", "Passes→tir/90", "xG/90 (estimé)", "Ballons/90",
                     "m gagnés/90", "Pertes/90", "% duels"]
        formats = {c: "%.1f" for c in t.columns}
        formats.update({"Min.": "%.0f", "Buts": "%.0f", "P. déc.": "%.0f", "Gr. occ./90": "%.2f",
                        "xG/90 (estimé)": "%.2f", "% duels": "%.0f %%"})
        table_html(t.reset_index(), formats, degrade={"Gr. occ./90": ("Oranges", None, None),
                                                      "Passes→tir/90": ("Oranges", None, None),
                                                      "Pertes/90": ("Reds", None, None)}, police=11.5)


def scores_joueurs():
    """
    Scores des joueurs (écarts à la moyenne de l'équipe) : menace (grosses occasions Opta + passes qui amènent
    un tir), créateur (ballons touchés + mètres gagnés + transitions), maillon faible (pertes + duels perdus +
    dribbles subis). Seuls les joueurs réguliers comptent (≥ 35 % des minutes du plus utilisé) ; la menace
    exclut défenseurs et gardien (un défenseur dangereux sur CPA est traité dans l'onglet CPA).
    """
    js = stats_joueurs(cle_donnees()).copy()
    if "grosses_occasions_90" not in js.columns:
        go = TIRS_POUR[a_qualif(TIRS_POUR, "BigChance")]["player"].value_counts()
        js["grosses_occasions"] = go.reindex(js.index).fillna(0)
        js["grosses_occasions_90"] = js["grosses_occasions"] / js["minutes"] * 90
    z = lambda c: (js[c] - js[c].mean()) / (js[c].std() or 1)
    js["menace"] = (z("grosses_occasions_90") + z("passes_cles_90")) / 2
    js["createur"] = (z("ballons_touches_90") + z("metres_gagnes_90") + z("transitions_90")) / 3
    js["faible"] = (z("pertes_balle_90") + z("duels_perdus_90") + z("dribbles_subis_90")) / 3
    pos, _ = schema_xi(cle_donnees())
    js["ligne"] = [pos.loc[n, "ligne_poste"] if n in pos.index else "Autre" for n in js.index]
    js["py"] = [pos.loc[n, "y"] if n in pos.index else 50 for n in js.index]
    js["eligible"] = (js["minutes"] >= max(MINUTES_MIN, 0.35 * js["minutes"].max())) & (js["ligne"] != "Gardien")
    for c in ("menace", "createur", "faible"):
        js.loc[~js["eligible"], c] -= 10                  # hors course (trop peu de minutes)
    js.loc[js["ligne"] == "Défense", "menace"] -= 10      # pas de défenseur en « menace n° 1 »
    return js


def joueurs_cles():
    js = scores_joueurs()
    menace = js["menace"].idxmax()
    createur = js.drop(index=[menace])["createur"].idxmax()
    faible = js.drop(index=[menace, createur])["faible"].idxmax()
    return {"menace": menace, "createur": createur, "faible": faible}, js


def cote_om(y):
    """Côté du terrain vu de l'OM (le côté gauche du Celta est notre droite)."""
    return "côté notre droite" if y > 62 else ("côté notre gauche" if y < 38 else "dans l'axe")


def detail_joueur(nom, role, js):
    r = js.loc[nom]
    if role == "menace":
        return (f"{fmt(r['grosses_occasions_90'], 1)} grosse(s) occasion(s) / 90 · {fmt(r['passes_cles_90'], 1)} "
                f"passes → tir / 90 · {int(r['buts'])} but(s)")
    if role == "createur":
        return f"{fmt(r['ballons_touches_90'], 0)} ballons / 90 · {fmt(r['metres_gagnes_90'], 0)} m gagnés / 90"
    return (f"{fmt(r['pertes_balle_90'], 1)} pertes · {fmt(r['dribbles_subis_90'], 1)} dribbles subis · "
            f"{fmt(r['aeriens_perdus_90'], 1)} duels aériens perdus / 90")


def consigne_joueur(nom, role, js):
    """Une consigne concrète (qui fait quoi, où), tirée de ses chiffres et de son poste."""
    r = js.loc[nom]
    ligne, y = r["ligne"], r["py"]
    court = nom_court(nom)
    if role == "menace":
        tp = TIRS_POUR[TIRS_POUR["player"] == nom]
        n = len(tp)
        if n >= 4 and tp["situation"].isin(SITUATIONS_CPA).mean() >= 0.5:
            return "Sur leurs CPA : marquage individuel par notre meilleur joueur de tête"
        if n >= 4 and (tp["partie_corps"] == "Tête").mean() >= 0.4:
            return "Sur les centres : notre meilleur joueur de tête collé à lui"
        if ligne == "Attaque" and 38 <= y <= 62:
            return "Un central toujours au contact, couper ses appels dans la surface"
        if ligne == "Attaque":
            pied = tp["partie_corps"].isin(["Pied droit", "Pied gauche"])
            p_ = tp.loc[pied, "partie_corps"].mode()
            fort_ = f" (frappe surtout du {p_.iloc[0].lower()})" if len(p_) else ""
            return f"{cote_om(y).capitalize()} : le pousser vers la ligne, fermer l'intérieur{fort_}"
        return "Le suivre dans ses courses vers la surface, fermer sa frappe"
    if role == "createur":
        ou = "à la relance" if ligne == "Défense" else "au milieu"
        return f"Le presser dès sa réception {ou}, {cote_om(y)}, et lui couper la passe vers l'avant"
    zs = {"pertes": r.get("pertes_balle_90", 0), "dribbles": r.get("dribbles_subis_90", 0),
          "aeriens": r.get("aeriens_perdus_90", 0)}
    moy = {k: js.loc[js["eligible"], c].mean() for k, c in (("pertes", "pertes_balle_90"),
                                                            ("dribbles", "dribbles_subis_90"),
                                                            ("aeriens", "aeriens_perdus_90"))}
    pire = max(zs, key=lambda k: zs[k] / (moy[k] or 1))
    return {"pertes": f"Le presser à la réception, {cote_om(y)} : il perd des ballons",
            "dribbles": f"Le provoquer en 1 contre 1, {cote_om(y)}",
            "aeriens": f"Jouer des ballons aériens dans sa zone, {cote_om(y)}"}[pire]


# ------------------------------------------------------------------ TRANCHES DE 15 MINUTES
TRANCHES_15 = ["0-15'", "15-30'", "30-45'+", "45-60'", "60-75'", "75-90'+"]


def tranche_15(df):
    """Tranche de 15 minutes (les arrêts de jeu restent dans la dernière tranche de la mi-temps)."""
    mn = df["minute"].astype(float)
    mt1 = df["period"] == "FirstHalf"
    return pd.Series(np.select([mt1 & (mn < 15), mt1 & (mn < 30), mt1, mn < 60, mn < 75], TRANCHES_15[:5],
                               default=TRANCHES_15[5]), index=df.index)


def carte_occasions_concedees(seuil=None, camp="contre"):
    """Tirs concédés (ou créés) : 1re mi-temps (bleu), 2e mi-temps (orange), buts (étoiles rouges) ; taille = xG.
    Avec un seuil : occasions au-dessus du seuil d'xG, grosses occasions Opta et buts."""
    base = TIRS_CONTRE if camp == "contre" else TIRS_POUR
    t = base[base["situation"] != "Penalty"]
    if seuil:
        t = t[(t["xg"] >= seuil) | t["but"] | a_qualif(t, "BigChance")]
    p_, fig, ax = terrain(demi=True, taille=(5.4, 4.8))
    for per, coul, lib in (("FirstHalf", NAVY, "1re MT"), ("SecondHalf", ORANGE, "2e MT")):
        s_ = t[(t["period"] == per) & ~t["but"]]
        ax.scatter(s_["x"], s_["y"], s=25 + 700 * s_["xg"], color=coul, alpha=0.55, edgecolors="white", zorder=4,
                   label=f"{lib} ({len(s_)})")
    b_ = t[t["but"]]
    ax.scatter(b_["x"], b_["y"], s=300, marker="*", color=ROUGE, edgecolors="white", zorder=6, label=f"But ({len(b_)})")
    ax.legend(loc="lower left", fontsize=8, frameon=True)
    afficher(fig, 430)
    mt = t.groupby("period")["xg"].sum()
    quoi = "concédés" if camp == "contre" else "créés"
    lecture(f"xG {quoi} : **{fmt(mt.get('FirstHalf', 0) / NB_MATCHS, 2)}** en 1re MT, "
            f"**{fmt(mt.get('SecondHalf', 0) / NB_MATCHS, 2)}** en 2e.", "faille" if camp == "contre" else "menace")


COUL_EQUIPE, COUL_NOUS = "#4A9EDB", "#0B1F3A"     # Celta = bleu ciel (barres) ; OM = bleu marine (points)


def graphique_tranches(camp="contre"):
    """xG par tranche de 15 min : l'équipe en barres, NOTRE équipe en points, médiane des clubs en pointillés."""
    cols = [f"xg_{'contre' if camp == 'contre' else 'pour'}_{k}" for k in range(1, 7)]
    if CMP is None or not set(cols) <= set(CMP.columns):
        st.info("Relancer aspiration.py (CACHE_SEUL = True suffit) pour obtenir les xG par tranche.")
        return None
    r = CMP.set_index("equipe")
    fig, ax = graphique((13, 3.1))
    x = np.arange(6)
    v_eq = r.loc[EQUIPE, cols].values
    barres = ax.bar(x, v_eq, 0.55, color=COUL_EQUIPE, label=f"{EQUIPE} (barres)", zorder=2)
    for b_, v in zip(barres, v_eq):
        ax.text(b_.get_x() + b_.get_width() / 2, v / 2, fmt(v, 2), ha="center", va="center", fontsize=10,
                fontweight="bold", color="white", zorder=3)
    if NOUS_EQ in r.index:
        v_n = r.loc[NOUS_EQ, cols].values
        ax.scatter(x, v_n, s=170, color=COUL_NOUS, edgecolors="white", lw=1.5, zorder=4, label=f"{NOUS_EQ} (points)")
        for xx, v in zip(x, v_n):
            ax.annotate(fmt(v, 2), (xx, v), xytext=(16, 0), textcoords="offset points", va="center", fontsize=9,
                        fontweight="bold", color=COUL_NOUS)
    med = CMP[cols].median().values
    ax.plot(x, med, color=GRIS, ls="--", lw=1.4, marker="_", markersize=30, zorder=3, label="médiane des clubs")
    ax.axvline(2.5, color="#D1D5DB", lw=1.2, zorder=1)
    ax.text(2.5, ax.get_ylim()[1] * 0.98, "  mi-temps", fontsize=8.5, color=GRIS, va="top")
    ax.set_xticks(x, TRANCHES_15, fontsize=11)
    ax.set_ylabel("xG par match", fontsize=9)
    ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False, fontsize=10)
    fig.subplots_adjust(right=0.82)
    afficher(fig)
    return r, cols


def page_temps():
    debut_page(11, [])
    section("Quand concèdent-ils ? Quand créent-ils ?", "Sans ballon",
            f"{EQUIPE} en barres bleu ciel, {NOUS_EQ} en points bleu marine, médiane des clubs en pointillés")
    titre("xG concédés par tranche de 15 minutes", "moyenne / match", "approx")
    res = graphique_tranches("contre")
    if res:
        r, cols = res
        c = r.loc[EQUIPE, cols]
        txt = (f"{EQUIPE} concède le plus entre **{TRANCHES_15[int(np.argmax(c.values))]}** ({fmt(c.max(), 2)} xG/match) ; "
               f"**{fmt(r.loc[EQUIPE, 'pct_xg_concede_dernier_quart'], 0)} %** de ses xG concédés arrivent après la 75e "
               f"(médiane {fmt(CMP['pct_xg_concede_dernier_quart'].median(), 0)} %).")
        if NOUS_EQ in r.index:
            o = r.loc[NOUS_EQ, cols]
            txt += (f" {NOUS_EQ} concède le plus entre **{TRANCHES_15[int(np.argmax(o.values))]}** "
                    f"({fmt(o.max(), 2)} xG/match).")
        lecture(f"Ils concèdent surtout **{TRANCHES_15[int(np.argmax(c.values))]}**" + (f" ; {SIGLE_NOUS} surtout **{TRANCHES_15[int(np.argmax(r.loc[NOUS_EQ, cols].values))]}**." if NOUS_EQ in r.index else "."),
                "faille", resume="Quand ils concèdent")
    titre("xG créés par tranche de 15 minutes", "moyenne / match", "approx")
    res = graphique_tranches("pour")
    if res:
        r, cols = res
        p_ = r.loc[EQUIPE, cols]
        lecture(f"Ils créent surtout **{TRANCHES_15[int(np.argmax(p_.values))]}** ({fmt(p_.max(), 2)} xG / match).",
                "menace", resume="Quand ils créent")

    t = TIRS[TIRS["situation"] != "Penalty"].copy()
    t["tranche"] = tranche_15(t)
    section("Match par match", "Sans ballon", "xG par tranche de 15 min, 1re / 2e mi-temps")
    quoi = st.radio("Afficher", ["xG concédés", "xG créés"], horizontal=True, label_visibility="collapsed")
    camp = "contre" if quoi == "xG concédés" else "pour"
    labels, m = libelle_match(charger("t1_matchs.csv"))
    tab = t[t["camp"] == camp].pivot_table(index="game_id", columns="tranche", values="xg", aggfunc="sum") \
        .reindex(columns=TRANCHES_15).reindex(m["game_id"]).fillna(0)
    tab["1re MT"] = tab[TRANCHES_15[:3]].sum(axis=1)
    tab["2e MT"] = tab[TRANCHES_15[3:]].sum(axis=1)
    tab["Écart 2e − 1re"] = tab["2e MT"] - tab["1re MT"]
    tab.insert(0, "Match", [f"{lb} ({r_}) · {str(dt)[:10]}" for lb, r_, dt in zip(labels, m["resultat"], m["date"])])
    cmap = "Reds" if camp == "contre" else "Greens"
    table_html(tab.reset_index(drop=True), {k: "%.2f" for k in TRANCHES_15 + ["1re MT", "2e MT", "Écart 2e − 1re"]},
               degrade={**{k: (cmap, 0, max(tab[TRANCHES_15].max().max(), 0.01)) for k in TRANCHES_15},
                        "Écart 2e − 1re": ("RdBu_r" if camp == "contre" else "RdBu", -1, 1)}, police=12)
    ecart = tab["Écart 2e − 1re"].mean()
    lecture(f"2e MT : **{'+' if ecart >= 0 else '−'}{fmt(abs(ecart), 2)}** {quoi.lower()} / match vs la 1re.", "info")

    for camp, titre_s, phase, ton in (("contre", "Grosses occasions concédées", "Sans ballon", "faille"),
                                      ("pour", "Grosses occasions créées", "Avec ballon", "menace")):
        section(f"{titre_s} : listing vidéo", phase,
                "grosse occasion Opta, xG ≥ 0,20 ou but · du plus dangereux au moins dangereux")
        g, d = colonnes(2, [1, 1.6])
        with g:
            bloc("D'où ?", lambda c_=camp: carte_occasions_concedees(0.10, c_),
                 "xG ≥ 0,10, grosses occasions Opta et buts · 1re / 2e MT", fiab="approx")
        with d:
            titre("Listing vidéo", "✓ Opta = grosse occasion notée par Opta (fiable) · xG = estimation maison", "ok")
            tt = t[t["camp"] == camp].copy()
            tt["go"] = a_qualif(tt, "BigChance")
            go = tt[tt["go"] | (tt["xg"] >= 0.20) | tt["but"]].sort_values("xg", ascending=False)
            tireur = "Tireur adverse" if camp == "contre" else f"Tireur {DE_EQ}"
            l = pd.DataFrame({"Match": [f"{str(dt)[:10]} · {nom_club_court(adv)}" for dt, adv in zip(go["date"], go["adversaire"])],
                              "Minute": [f"{int(mn)}' ({'1re' if p_ == 'FirstHalf' else '2e'})"
                                         for mn, p_ in zip(go["minute"], go["period"])],
                              tireur: go["player"].values if camp == "contre"
                              else [libelle_joueur(n_) for n_ in go["player"]],
                              "Comment": [f"{s_} · {c_}" for s_, c_ in zip(go["situation"], go["type_action"])],
                              "Opta": np.where(go["go"], "✓", ""), "xG": go["xg"].values,
                              "But": np.where(go["but"], "⚽", "")})
            table_html(l.head(25), {"xG": "%.2f"}, degrade={"xG": ("Reds" if camp == "contre" else "Greens", None, None)},
                       police=11.5)
            if len(go) > 25:
                st.caption(f"25 premières sur {len(go)} (les plus dangereuses).")
            quoi = "concédées" if camp == "contre" else "créées"
            lecture(f"**{len(go)}** grosses occasions {quoi}, **{int(go['but'].sum())} buts**.", ton,
                    resume=f"Occasions {quoi}" if camp == "pour" else None)


# ------------------------------------------------------------------ LIGA VS EUROPE
def xi_officiel(postes):
    """XI type tiré des postes officiels Opta : {joueur: (profondeur, largeur)} (même règle que l'onglet 1)."""
    if postes is None or postes.empty:
        return {}
    pp = postes.dropna(subset=["player", "profondeur", "largeur"]).copy()
    pp["case"] = list(zip(pp["profondeur"].astype(float), pp["largeur"].astype(float)))
    tit_ = pp[pp["titulaire"].astype(str).str.lower().eq("true")].groupby(["game_id", "player"]).head(1)
    if tit_.empty:
        return {}
    par_case = tit_.groupby(["case", "player"]).size().rename("departs").to_frame()
    total = tit_.groupby("player").size()
    par_case["score"] = par_case["departs"] + 0.5 * total.reindex(par_case.index.get_level_values(1)).values
    cases_sys = tit_["case"].value_counts().index[:11]
    xi, pris = {}, set()
    for (case, nom) in par_case.sort_values("score", ascending=False).index:
        if case in cases_sys and case not in xi.values() and nom not in pris:
            xi[nom] = case
            pris.add(nom)
    return xi


def page_europe():
    entete(12)
    dossiers = {p_[0]: p_[2] for p_ in PERIMETRES}
    if not (dossiers["Europe"] / "t1_matchs.csv").exists():
        section("Les matchs européens ne sont pas encore extraits", "Profil")
        st.markdown(
            f"Pour comparer, relancer **aspiration.py sur le PC** avec `CACHE_SEUL = False` : le script télécharge "
            f"aussi les matchs de Ligue Europa {DE_EQ} (≈ 3 min par match) et crée les dossiers `europe` et `toutes`. "
            "Un choix **Matchs analysés** apparaît alors dans le menu de gauche (Liga / Ligue Europa / Toutes "
            "compétitions) et cette page compare les deux.")
        return
    m_l, m_e = charger("t1_matchs.csv", dossiers["Liga"]), charger("t1_matchs.csv", dossiers["Europe"])
    n_l, n_e = len(m_l), len(m_e)

    section(f"Le jeu : Liga ({n_l} matchs) contre Ligue Europa ({n_e} matchs)", "Profil",
            "écart marqué = au moins 25 % de différence · peu de matchs européens : à confirmer en vidéo")
    lignes = []
    for col, lib, d in (("points", "Points / match", 2), ("buts_pour", "Buts marqués / match", 2),
                        ("buts_contre", "Buts encaissés / match", 2), ("xg_pour", "xG créés / match", 2),
                        ("xg_contre", "xG concédés / match", 2), ("possession", "Possession (%)", 0),
                        ("field_tilt", "Field tilt (%)", 0), ("ppda", "PPDA (bas = pressing intense)", 1),
                        ("xg_cpa", "xG sur CPA / match", 2)):
        if col not in m_l.columns or col not in m_e.columns:
            continue
        vl, ve = pd.to_numeric(m_l[col], errors="coerce").mean(), pd.to_numeric(m_e[col], errors="coerce").mean()
        ecart = (ve - vl) / abs(vl) * 100 if vl else np.nan
        lignes.append({"Indicateur": lib, "Liga": vl, "Europe": ve, "Écart": ecart,
                       "Lecture": "écart marqué" if pd.notna(ecart) and abs(ecart) >= 25 else "proche"})
    t = pd.DataFrame(lignes)
    table_html(t, {"Liga": "%.2f", "Europe": "%.2f", "Écart": lambda v: f"{'+' if v >= 0 else '−'}{abs(v):.0f} %"},
               degrade={"Écart": ("RdBu_r", -60, 60)}, police=13)
    marques = t[t["Lecture"] == "écart marqué"]
    lecture((f"En Europe : " + ", ".join(f"**{r.Indicateur.split(' (')[0].lower()}** "
                                         f"{'+' if r.Écart >= 0 else '−'}{abs(r.Écart):.0f} %"
                                         for r in marques.head(3).itertuples()) + ".")
            if len(marques) else "Pas d'écart marqué entre Liga et Europe.", "info", resume="Le jeu")

    section("Les joueurs : qui joue en Europe ?", "Profil", "titularisations en % des matchs de chaque compétition")
    t_l, t_e = charger("t1_titulaires.csv", dossiers["Liga"]), charger("t1_titulaires.csv", dossiers["Europe"])
    pct = pd.DataFrame({"Liga": t_l["player"].value_counts() / max(n_l, 1) * 100,
                        "Europe": t_e["player"].value_counts() / max(n_e, 1) * 100}).fillna(0)
    pct["Écart (pts)"] = pct["Europe"] - pct["Liga"]
    pct = pct[(pct["Liga"] >= 20) | (pct["Europe"] >= 20)].sort_values("Écart (pts)")
    pct.index = [libelle_joueur(n_) for n_ in pct.index]
    pct.index.name = "Joueur"
    g, d = colonnes(2)
    with g:
        titre("Titularisations Liga / Europe", "% des matchs de la compétition commencés comme titulaire", "ok")
        table_html(pct.reset_index(), {"Liga": "%.0f %%", "Europe": "%.0f %%",
                                       "Écart (pts)": lambda v: f"{'+' if v >= 0 else '−'}{abs(v):.0f}"},
                   degrade={"Écart (pts)": ("RdBu", -80, 80)}, police=12)
        plus = pct[pct["Écart (pts)"] >= 30].index.tolist()
        moins = pct[pct["Écart (pts)"] <= -30].index.tolist()
        lecture(("Titulaires surtout en Europe : " + ", ".join(f"**{n_.split(' · ')[0]}**" for n_ in plus[-3:]) + "."
                 if plus else "Pas de titulaire « spécial Europe ».")
                + (" Ménagés en Europe : " + ", ".join(f"**{n_.split(' · ')[0]}**" for n_ in moins[:3]) + "."
                   if moins else ""), "info", resume="Rotation")
    with d:
        titre("XI type : Liga (gris) et Europe (couleur)", "postes officiels Opta les plus souvent occupés", "ok")
        xl, xe = xi_officiel(charger("t1_postes.csv", dossiers["Liga"])), xi_officiel(charger("t1_postes.csv", dossiers["Europe"]))
        p_, fig, ax = terrain(taille=(8, 5.6))
        par_case_l = {c: n_ for n_, c in xl.items()}
        for nom, case in xe.items():
            x, y = case_vers_terrain(*case)
            meme = par_case_l.get(case) == nom
            coul = COULEURS_ROLE.get(ligne_de(case[0]), GRIS)
            ax.scatter(x, y, s=420, color=coul if not meme else "#CBD5E1", edgecolors="black" if not meme else "white",
                       lw=2.4 if not meme else 1.5, zorder=5)
            texte_blanc(ax, x, y - 6, nom_court(nom), ha="center", va="top", fontsize=9.5, fontweight="bold",
                        color=TEXTE if not meme else GRIS, zorder=6)
            if not meme and case in par_case_l:
                texte_blanc(ax, x, y - 10.5, f"(Liga : {nom_court(par_case_l[case])})", ha="center", va="top",
                            fontsize=8, color=GRIS, zorder=6)
        afficher(fig)
        changes = [n_ for n_, c in xe.items() if par_case_l.get(c) != n_]
        st.caption("Gris = même joueur au même poste qu'en Liga ; couleur + cercle noir = joueur différent en Europe "
                   "(entre parenthèses, le titulaire habituel en Liga).")
        lecture(f"**{len(changes)} poste(s) sur 11** changent en Europe." if xe else "XI européen indisponible.", "info")


# ------------------------------------------------------------------ GARDIEN
def gardien_principal():
    gk = NOUS[NOUS["type"].isin(["Save", "KeeperPickup", "Claim"])]["player"].value_counts()
    return gk.index[0] if len(gk) else "Le gardien"


def items_gardien():
    """3 cartes du Résumé de l'onglet Gardien : % d'arrêts, zone faible du but, sorties aériennes."""
    items = []
    t, c, ref = stats_zones_but()
    if len(c):
        pct = (1 - c["but"].mean()) * 100
        r_tot = ref.get("total", {}).get("pct_arrets")
        pos = position("pct_arrets", EQUIPE)
        ton = famille_indicateur("pct_arrets", pos) if pos else (
            "force" if r_tot and pct >= r_tot + 4 else ("faiblesse" if r_tot and pct <= r_tot - 4 else "norme"))
        concl, cons = {"force": ("Gardien décisif", "Frapper fort et placé, pas de loin"),
                       "faille": ("Gardien fragile", "Cadrer souvent, frapper vite"),
                       "faiblesse": ("Gardien un peu en dessous", "Piste : cadrer souvent")}.get(
            ton, ("Gardien dans la moyenne", "Pas un levier prioritaire"))
        items.append({"ton": ton, "valeur": f"{pct:.0f} %", "rang": pos["rang"].replace(" sur ", " des ") if pos
                      else (f"ligues : {r_tot:.0f} %" if r_tot else ""), "lib": "des tirs cadrés arrêtés",
                      "concl": concl, "cons": cons, "fiab": "ok", "page": 13, "ecart": 0.3})
    zf = t[t["Cadrés"] >= 3].copy()
    if len(zf):
        zf["ecart"] = zf["% arrêtés"] - zf["Repère ligues"].fillna(70)
        z = zf.sort_values("ecart").iloc[0]
        cote = {"gauche": "à droite du gardien", "droite": "à gauche du gardien", "centre": "au centre"}
        lieu = z["Zone (vue du tireur)"].lower()
        hauteur, cote_t = lieu.split(" ")[0], lieu.split(" ")[-1]
        ton = "faille" if z["ecart"] <= -20 else ("faiblesse" if z["ecart"] <= -8 else "norme")
        items.append({"ton": ton, "valeur": lieu.capitalize(), "rang": f"{int(z['Buts'])} buts / {int(z['Cadrés'])} cadrés",
                      "lib": "zone du but la plus faible (vue du tireur)",
                      "concl": f"Faible {'en ' if hauteur == 'haut' else 'au '}{hauteur} {cote[cote_t]}",
                      "cons": f"Viser {hauteur}, {cote_t} du tireur" if ton != "norme" else "Pas de zone faible nette",
                      "fiab": "approx", "page": 13, "ecart": 0.25})
    sorties = NOUS[NOUS["type"].isin(["Claim", "Punch"])]
    if len(NOUS):
        par_m = len(sorties) / NB_MATCHS
        pos = position("sorties_aeriennes_match", EQUIPE)
        if pos:
            ton = famille_indicateur("sorties_aeriennes_match", pos)
            fort, faible = TEXTES_GARDIEN["sorties_aeriennes_match"][4:6]
            concl, cons = (fort if pos["q"] >= 0.5 else faible) if ton != "norme" else ("Sorties dans la moyenne",
                                                                                        "Pas un levier prioritaire")
            rang = pos["rang"].replace(" sur ", " des ")
        else:
            ton, rang = "style", f"{int((sorties['outcome_type'] == 'Successful').sum())} réussies sur {len(sorties)}"
            concl = "Sort peu sur les centres" if par_m < 1.2 else "Sort souvent sur les centres"
            cons = ("Centres au point de penalty, on attaque le ballon" if par_m < 1.2
                    else "Centres tendus, entre lui et ses défenseurs")
        items.append({"ton": ton, "valeur": fmt(par_m, 1), "rang": rang, "lib": "sorties aériennes / match",
                      "concl": concl, "cons": cons, "fiab": "ok", "page": 13, "ecart": 0.2})
    return items


def page_gardien():
    debut_page(13, [])
    nom = gardien_principal()

    section(f"Où {nom_court(nom)} prend-il ses buts ?", "Sans ballon",
            "tirs cadrés hors penalty et hors tirs contrés · zones du but notées par Opta")
    g, d = colonnes(2)
    with g:
        bloc("Le but vu du tireur", carte_but, "gauche du dessin = gauche du tireur = droite du gardien", fiab="ok")
    with d:
        bloc("Zone par zone", tableau_gardien, "comparé à tous les gardiens de Liga + Ligue 1")

    section("D'où viennent les tirs cadrés, et lesquels passent ?", "Sans ballon")
    c = cadres_concedes()
    ref = repere_gardiens()
    g, d = colonnes(2)

    def carte_cadres():
        p_, fig, ax = terrain(demi=True, taille=(5.6, 5.0))
        ar = c[~c["but"]]
        bu = c[c["but"]]
        ax.scatter(ar["x"], ar["y"], s=30 + 600 * ar["xg"], color="#9CA3AF", alpha=0.6, edgecolors="white", zorder=4,
                   label=f"arrêtés ({len(ar)})")
        ax.scatter(bu["x"], bu["y"], s=320, marker="*", color=ROUGE, edgecolors="white", zorder=6,
                   label=f"buts ({len(bu)})")
        ax.legend(loc="lower left", fontsize=9, frameon=True)
        afficher(fig)
        loin = c[c["zone"].isin(["Entrée de surface", "Loin / excentré"])]
        if len(loin):
            lecture(f"De loin : **{int(loin['but'].sum())} buts** sur {len(loin)} tirs cadrés.",
                    "faille" if loin["but"].mean() > 0.2 else "info", resume="Tirs de loin")

    def par_zone_tir():
        lignes = []
        for z, gz in c.groupby("zone"):
            r_ = ref.get("zone_tir", {}).get(z, {}).get("pct_arrets", np.nan)
            lignes.append({"Zone de tir": z, "Cadrés": len(gz), "Buts": int(gz["but"].sum()),
                           "% arrêtés": (1 - gz["but"].mean()) * 100, "Repère ligues": r_})
        t = pd.DataFrame(lignes).sort_values("Cadrés", ascending=False)
        table_html(t, {"Cadrés": "%d", "Buts": "%d", "% arrêtés": "%.0f %%", "Repère ligues": "%.0f %%"},
                   degrade={"% arrêtés": ("RdYlGn", 30, 100)}, police=13)
        t2 = t[t["Cadrés"] >= 4].assign(e=lambda d_: d_["% arrêtés"] - d_["Repère ligues"].fillna(70))
        if len(t2):
            z = t2.sort_values("e").iloc[0]
            lecture(f"Le plus en difficulté sur les tirs en **{z['Zone de tir'][0].lower() + z['Zone de tir'][1:]}** ({z['% arrêtés']:.0f} % "
                    f"arrêtés).", "info")

    with g:
        bloc("Tirs cadrés concédés", carte_cadres, "taille = xG du tir · étoiles rouges = buts encaissés", fiab="ok")
    with d:
        bloc("Selon l'endroit du tir", par_zone_tir, "comparé à tous les gardiens de Liga + Ligue 1")

    section("Selon le type de tir", "Sans ballon", "tête ou pied, jeu placé, coup de pied arrêté ou contre")
    g, d = colonnes(2)

    def par_type(col, groupe, titre_col):
        def f_():
            cc = c.assign(_g=groupe(c))
            lignes = []
            for k, gk in cc.groupby("_g"):
                r_ = ref.get(col, {}).get(k, {}).get("pct_arrets", np.nan)
                lignes.append({titre_col: k, "Cadrés": len(gk), "Buts": int(gk["but"].sum()),
                               "% arrêtés": (1 - gk["but"].mean()) * 100, "Repère ligues": r_})
            table_html(pd.DataFrame(lignes), {"Cadrés": "%d", "Buts": "%d", "% arrêtés": "%.0f %%",
                                              "Repère ligues": "%.0f %%"},
                       degrade={"% arrêtés": ("RdYlGn", 30, 100)}, police=13)
        return f_

    corps = lambda d_: np.where(d_["partie_corps"] == "Tête", "Tête", "Pied")
    situ = lambda d_: np.select([d_["situation"].isin(SITUATIONS_CPA), d_["situation"] == "Contre-attaque"],
                                ["Coup de pied arrêté", "Contre-attaque"], default="Jeu placé")
    with g:
        bloc("Tête ou pied", par_type("corps", corps, "Surface de frappe"), "tirs cadrés hors penalty")
    with d:
        bloc("Situation de jeu", par_type("situation", situ, "Situation"), "tirs cadrés hors penalty")

    section("Sorties aériennes et jeu au pied", "Sans ballon")
    g, d = colonnes(2)
    gk_ev = NOUS[NOUS["player"] == nom]

    def carte_sorties():
        so = gk_ev[gk_ev["type"].isin(["Claim", "Punch", "KeeperSweeper", "Smother"])]
        p_, fig, ax = terrain(taille=(5.2, 5.4))
        styles = {"Claim": ("o", VERT, "ballon capté"), "Punch": ("s", ORANGE, "ballon boxé"),
                  "KeeperSweeper": ("^", NAVY, "sortie hors surface"), "Smother": ("D", VIOLET, "sortie dans les pieds")}
        for t_, (mk, col_, lib) in styles.items():
            s_ = so[so["type"] == t_]
            if len(s_):
                rate = s_["outcome_type"] == "Unsuccessful"
                ax.scatter(s_.loc[~rate, "x"], s_.loc[~rate, "y"], marker=mk, s=110, color=col_, edgecolors="white",
                           zorder=5, label=f"{lib} ({len(s_)})")
                ax.scatter(s_.loc[rate, "x"], s_.loc[rate, "y"], marker=mk, s=110, facecolors="white", edgecolors=col_,
                           lw=2, zorder=5)
        ax.set_xlim(-2, 40)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=2, fontsize=8, frameon=False)
        afficher(fig)
        st.caption("Symbole vide = sortie ratée. Le but défendu est à gauche.")
        cl = so[so["type"].isin(["Claim", "Punch"])]
        lecture(f"**{fmt(len(cl) / NB_MATCHS, 1)} sortie(s) aérienne(s) / match**, "
                f"{int((cl['outcome_type'] == 'Successful').sum())} réussies sur {len(cl)}.", "info", resume="Sorties")

    def jeu_au_pied():
        rel = charger("t2_relances_gardien.csv")
        passes = gk_ev[gk_ev["type"] == "Pass"]
        lignes = [("Sorties aériennes / match", fmt(len(gk_ev[gk_ev["type"].isin(["Claim", "Punch"])]) / NB_MATCHS, 1),
                   "sorties_aeriennes_match"),
                  ("Sorties hors surface / match", fmt((gk_ev["type"] == "KeeperSweeper").sum() / NB_MATCHS, 1),
                   "balayeur_match"),
                  ("Passes réussies", f"{(passes['outcome_type'] == 'Successful').mean() * 100:.0f} %" if len(passes)
                   else "–", None)]
        if rel is not None and len(rel):
            lignes += [("Relances courtes", f"{(rel['type_relance'] == 'Courte').mean() * 100:.0f} %", "relances_courtes_pct"),
                       ("Longueur moyenne des relances", f"{rel['longueur_m'].mean():.0f} m", None)]
        t = pd.DataFrame([{"Indicateur": l_, "Valeur": v_,
                           "Rang (38 clubs)": (position(k_, EQUIPE) or {}).get("rang", "après extraction") if k_ else "–"}
                          for l_, v_, k_ in lignes])
        table_html(t, police=13.5)
        st.caption("Le détail des relances (où, vers qui) est dans l'onglet « 2. Possession & construction ».")

    with g:
        bloc("Ses sorties", carte_sorties, "captés, boxés, sorties hors de la surface", fiab="ok")
    with d:
        bloc("Le gardien en chiffres", jeu_au_pied, "sorties et jeu au pied", fiab="ok")

    section("Listing vidéo : les buts encaissés", "Sans ballon", "hors penalty · zone du but vue du tireur")
    bu = c[c["but"]].sort_values(["date", "minute"])
    noms_z = dict(ZONES_BUT)
    l = pd.DataFrame({"Match": [f"{str(dt)[:10]} · {nom_club_court(a)}" for dt, a in zip(bu["date"], bu["adversaire"])],
                      "Minute": [f"{int(m_)}'" for m_ in bu["minute"]], "Tireur": bu["player"].values,
                      "D'où": bu["zone"].values, "Zone du but": [noms_z.get(z, "?") for z in bu["zone_but"]],
                      "Comment": [f"{s_} · {p_}" for s_, p_ in zip(bu["situation"], bu["partie_corps"])],
                      "xG": bu["xg"].values})
    table_html(l, {"xG": "%.2f"}, degrade={"xG": ("Reds", 0, 0.6)}, police=12)


# ------------------------------------------------------------------ LISTE DES INDICATEURS
INDICATEURS_LISTE = [
    # (indicateur, où dans le rapport, définition, source, fiabilité)
    ("xG (buts attendus)", "Partout", "Probabilité qu'un tir soit un but : modèle maison (distance, angle, tête, CPA, "
     "contre) entraîné sur 18 404 tirs StatsBomb", "WhoScored + modèle maison", "≈ Estimé (bien calibré, voir le contrôle ci-dessus ; ignore la position des défenseurs)"),
    ("Grosses occasions (Opta)", "4, 10, 11", "Qualificatif « BigChance » noté par l'opérateur Opta sur le tir",
     "WhoScored (Opta)", "✅ Fiable (jugement de l'opérateur, pas un modèle)"),
    ("xG créés / concédés hors penalty", "Synthèse, 1, 4, 7", "Somme des xG par match", "WhoScored + xG maison", "≈ Estimé (xG du modèle maison, contrôlé)"),
    ("Passes réussies dans la surface (pour / contre)", "Synthèse", "Passes réussies hors CPA qui arrivent dans la surface",
     "WhoScored (Opta)", "✅ Fiable"),
    ("xG sur centres", "Synthèse", "xG des tirs dans les 6 s après un centre de la même équipe (2e ballon compris)",
     "WhoScored + xG maison", "≈ Estimé (xG maison + fenêtre de 6 s)"),
    ("xG de la tête", "Synthèse", "xG des tirs de la tête (qualificatif Opta Head) ; buts de la tête = comptés",
     "WhoScored + xG maison", "≈ Estimé (xG du modèle maison, contrôlé)"),
    ("Duels aériens gagnés (dernier tiers / surface)", "Synthèse", "Duels aériens gagnés ÷ disputés dans la zone",
     "WhoScored (Opta)", "✅ Fiable"),
    ("xG après récupération / après perte (15 s)", "Synthèse, 5", "xG des tirs dans les 15 s après une récupération",
     "WhoScored + xG maison", "≈ Estimé (xG maison + fenêtre de 15 s)"),
    ("xG et buts dans l'axe du but", "Synthèse, 4", "Tirs pris dans la largeur des 6 mètres ; les buts sont comptés",
     "WhoScored + xG maison", "≈ Estimé (xG du modèle maison, contrôlé)"),
    ("xG sur CPA", "Synthèse, 8, 9", "Tirs sur corner, coup franc, touche", "WhoScored + xG maison", "≈ Estimé (xG du modèle maison, contrôlé)"),
    ("Pertes dans le tiers défensif", "Synthèse", "Dépossessions, dribbles et passes courtes ratés dans son tiers",
     "WhoScored (Opta)", "≈ Approximatif (définition maison de la perte)"),
    ("Récupérations hautes", "Synthèse, 6", "Récupérations dans les 40 derniers mètres", "WhoScored (Opta)", "✅ Fiable"),
    ("PPDA", "6", "Passes adverses dans leurs 60 % ÷ nos actions défensives dans la même zone", "WhoScored (Opta)",
     "✅ Fiable"),
    ("Hauteur des actions défensives", "6", "Position moyenne des actions défensives", "WhoScored (Opta)",
     "≈ Approximatif (pas de tracking)"),
    ("Possession / field tilt", "2", "Part des passes (totales / dans le dernier tiers)", "WhoScored (Opta)",
     "≈ Approximatif (possession estimée par les passes)"),
    ("xG par tranche de 15 min", "6, 11", "xG hors penalty par tranche (arrêts de jeu inclus en fin de mi-temps)",
     "WhoScored + xG maison", "≈ Estimé (xG du modèle maison, contrôlé)"),
    ("Relances du gardien (courtes / longues)", "2", "Passes du gardien ; longue = > 32 m ou ballon long Opta",
     "WhoScored (Opta)", "✅ Fiable"),
    ("Premier relais du gardien", "2", "Joueur de l'équipe qui touche le ballon dans les 6 s après la relance",
     "WhoScored (déduit)", "≈ Approximatif (Opta ne note pas le receveur)"),
    ("Entrées dans la surface", "3", "Passe, centre ou conduite qui entre dans la surface ; conduites déduites",
     "WhoScored (déduit)", "≈ Approximatif (conduites)"),
    ("Couloirs d'attaque", "3", "Passes et dribbles dans le dernier tiers, par couloir", "WhoScored (Opta)", "✅ Fiable"),
    ("Centres : côté, zones, réussite", "3", "Centres en jeu (hors corners et coups francs)", "WhoScored (Opta)",
     "✅ Fiable"),
    ("Type de centre (levé / tendu / en retrait)", "3", "Qualificatif « Chipped » et position", "WhoScored (Opta)",
     "⚠ À confirmer (qualificatif pas toujours renseigné)"),
    ("Dernière / avant-dernière passe", "3", "Passe reliée au tir / passe précédente de l'action", "WhoScored",
     "✅ / ≈ (avant-dernière déduite)"),
    ("Trajectoire des corners", "8", "Rentrant / sortant, déduit du pied et du côté si absent", "WhoScored (déduit)",
     "≈ Approximatif"),
    ("Premier ballon sur corner", "8, 9", "1er événement décisif dans les 4 s", "WhoScored (déduit)", "≈ Approximatif"),
    ("XI type et système", "1", "Joueurs les plus titularisés dans le système principal (formation Opta)",
     "WhoScored (Opta)", "✅ Fiable"),
    ("% de minutes jouées", "1", "Minutes jouées ÷ minutes possibles", "WhoScored (Opta)", "✅ Fiable"),
    ("Poste d'un joueur hors XI type", "1 et cartes", "Joueur du XI qu'il remplace en match (lien Opta) ou absent "
     "quand il est titulaire, gardé seulement s'il colle à sa position moyenne", "WhoScored (Opta) + déduit",
     "≈ Approximatif (un joueur peut changer de poste en cours de match)"),
    ("Statut : titulaire / rotation / entrant habituel", "Toutes les pages joueurs", "XI type ; rotation = 3 "
     "titularisations ou plus hors XI ; entrant habituel = 3 entrées ou plus, plus souvent remplaçant", "WhoScored (Opta)",
     "✅ Fiable"),
    ("Menace n° 1 (score)", "10", "Grosses occasions Opta / 90 + passes qui amènent un tir / 90 (écarts à la moyenne "
     "de l'équipe) : aucun xG dans ce score", "WhoScored (Opta)", "✅ Fiable (comptages) · le classement reste une aide au tri"),
    ("Scores créateur / maillon faible", "10", "Moyenne d'écarts à la moyenne de l'équipe sur 3 stats Opta",
     "WhoScored (Opta) + calcul maison", "⚠ Indicatif (aide au tri, pas une note)"),
    ("Comparatif des 38 clubs (Liga + Ligue 1)", "Synthèse, cartouches", "Mêmes définitions et même xG pour tous",
     "WhoScored + calcul maison", "⚠ À interpréter (styles de championnat différents)"),
    ("Pertes qui coûtent un tir / un but", "5", "Dernier joueur à toucher le ballon avant la récupération adverse "
     "suivie d'un tir en 15 s", "WhoScored (déduit)", "≈ Approximatif"),
]


def controle_sources():
    """Encadré « Peut-on se fier aux chiffres ? » : sources utilisées et contrôle du modèle xG."""
    section("Peut-on se fier aux chiffres ?", "Détail", "sources utilisées et contrôle du modèle xG")
    chemin = DOSSIER_BASE / "validation_xg.json"
    v = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None
    c1, c2, c3 = st.columns(3, gap="medium")
    cartes = [
        ("ok", "Données Opta (WhoScored)", "Tous les événements du match : tirs, buts, passes, positions, "
         "compositions, remplacements, <b>grosses occasions</b>. Saisis par les opérateurs Opta.",
         "Comptages = <b>fiables</b> (rond vert)."),
        ("approx", "xG : modèle maison", "Opta ne publie pas ses xG gratuitement. Modèle entraîné sur 18 404 tirs "
         "StatsBomb (distance, angle, tête, CPA, contre).", "Estimation = <b>rond orange</b>."),
        ("approx", "Déductions", "Receveur d'une passe, conduites, fenêtres de 6 ou 15 s, premier ballon : déduits "
         "de l'ordre des événements.", "Bon ordre de grandeur, <b>à vérifier en vidéo</b>."),
    ]
    for col, (niv, t, txt, concl) in zip((c1, c2, c3), cartes):
        coul = FIABILITE[niv][0]
        with col:
            st.markdown(f'<div style="border:2px solid {coul};border-radius:10px;padding:8px 12px;min-height:150px;'
                        f'color:{TEXTE};font-size:13.5px"><div style="font-weight:800;font-size:15px;color:{coul}">'
                        f'{point_fiab(niv)}{t}</div>{txt}<div style="margin-top:6px">→ {concl}</div></div>',
                        unsafe_allow_html=True)
    if v:
        ecart = (v["xg"] - v["buts"]) / v["buts"] * 100
        v["ligues"] = re.sub(r"(\d{2})(\d{2})$", r"20\1-\2", v["ligues"].replace("ESP-La Liga", "Liga")
                             .replace("FRA-Ligue 1", "Ligue 1"))
        lecture(f"Contrôle xG sur **{v['tirs']} tirs** ({v['ligues']}) : **{fmt(v['xg'], 0)} xG** prévus pour "
                f"**{v['buts']} buts** réels ({'+' if ecart >= 0 else '−'}{abs(ecart):.0f} %).", "info")
        lecture(f"Par club : corrélation buts / xG **{fmt(v['corr_equipes'], 2)}**, écart moyen "
                f"**{fmt(v['ecart_equipe_buts'], 0)} buts** sur la saison.", "info")
        if v.get("taux_but_grosses"):
            lecture(f"**{v['grosses_occasions_opta']} grosses occasions Opta**, **{v['taux_but_grosses']} %** marquées : "
                    "repère fiable pour la vidéo.", "info")
    st.caption("Understat (xG public) ne répond pas depuis cet environnement ; s'il répond lors d'une extraction, "
               "ses xG remplacent ceux du modèle pour l'équipe analysée. Pas de données de tracking (position des "
               "joueurs sans ballon).")


def page_indicateurs():
    entete(15)
    controle_sources()
    section("Liste des indicateurs", "Détail")
    d = pd.DataFrame(INDICATEURS_LISTE, columns=["Indicateur", "Onglet(s)", "Définition", "Source", "Fiabilité"])
    filtre = st.radio("Fiabilité", ["Tous", "✅ Fiable", "≈ Estimé ou approximatif", "⚠ À confirmer / indicatif"],
                      horizontal=True)
    if filtre != "Tous":
        d = d[d["Fiabilité"].str.startswith(filtre[0])]
    d = d.copy()
    d.insert(0, "", [point_fiab("ok" if f.startswith("✅") else "approx" if f.startswith("≈") else "doute", 11)
                     for f in d["Fiabilité"]])
    table_html(d, {"": lambda v: v}, police=12)
    st.caption("✅ Fiable = compté directement dans les données Opta. ≈ Estimé = xG du modèle maison ou donnée "
               "déduite (receveur, conduite, fenêtre de temps…) : bon ordre de grandeur, à vérifier en vidéo. "
               "⚠ = à interpréter avec prudence. "
               "Source des événements : WhoScored (données Opta), gratuites ; pas de données de tracking.")



# ------------------------------------------------------------------ DÉTAIL
def page_detail():
    entete(14)
    m = charger("t1_matchs.csv")
    tab = m[["date", "adversaire", "lieu", "buts_pour", "buts_contre", "resultat", "xg_pour", "xg_contre", "possession",
             "field_tilt", "ppda", "couloir_dominant", "xg_cpa"]].rename(columns={
        "buts_pour": "BP", "buts_contre": "BC", "resultat": "Rés.", "xg_pour": "xG pour", "xg_contre": "xG contre",
        "possession": "Possession %", "field_tilt": "Field tilt %", "ppda": "PPDA", "couloir_dominant": "Couloir dominant",
        "xg_cpa": "xG CPA"})
    style = tab.style.format(precision=2)
    for col, cm in (("xG pour", "Greens"), ("xG contre", "Reds"), ("Field tilt %", "Greens"), ("PPDA", "RdYlGn"), ("xG CPA", "Blues")):
        if tab[col].notna().any():
            style = style.background_gradient(subset=[col], cmap=cm)
    st.dataframe(style, hide_index=True, height=460)
    st.caption("Plus la case est foncée, plus la valeur est marquante. PPDA : vert = pressing intense.")
    if CMP is not None and len(CMP) >= 6:
        with st.expander(f"Comparatif complet des clubs de {LIGUE_NOM}"):
            st.dataframe(CMP.set_index("equipe").round(2))
    r = charger("rapport_extraction.csv")
    if r is not None:
        with st.expander("Rapport d'extraction"):
            st.dataframe(r, hide_index=True)


# =====================================================================================
# 8. MENU ET AFFICHAGE
# =====================================================================================
with st.sidebar:
    st.markdown(f"### Analyse adversaire\n**{EQUIPE}** · avant **{META.get('adversaire_du_match', '')}** "
                f"({META.get('date_du_match', '')})")
    choix = st.radio("Pages", [p[0] for p in PAGES], label_visibility="collapsed")
    st.markdown("---")
    st.markdown("**Fiabilité des données**<br>" + point_fiab("ok") + "fiable<br>" + point_fiab("approx")
                + "estimé (xG maison ou déduit)<br>" + point_fiab("doute") + "à confirmer", unsafe_allow_html=True)
    st.markdown("---")
    st.markdown('<span class="pill" style="background:#DCFCE7;color:#166534">Point fort</span>'
                '<span class="pill" style="background:#FEE2E2;color:#991B1B">Point faible</span>'
                '<span class="pill">Dans la moyenne</span>'
                '<span class="pill" style="background:#E0E7FF;color:#3730A3">Style</span>', unsafe_allow_html=True)
    st.caption(f"Statut = classement {DE_EQ} parmi les clubs de {LIGUE_NOM}. Cartes : vert = zone la plus utilisée, "
               "rouge = la moins utilisée. Joueurs : chiffres ramenés à 90 minutes (= un match).")

PAGES_F = [page_synthese, page_1, page_2, page_3, page_4, page_5, page_6, page_7, page_8, page_9, page_10, page_temps,
           page_europe, page_gardien, page_detail, page_indicateurs]
ETAT["haut"] = None
PAGES_F[[p[0] for p in PAGES].index(choix)]()
fin_page()
