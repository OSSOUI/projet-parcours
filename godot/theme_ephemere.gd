extends RefCounted
## Thème visuel unique de la démonstration (17/12) : toutes les couleurs de la
## scène, de l'interface au campus 3D, et la forme associée à chaque sens.
##
## Trois familles qu'on ne mélange pas :
##   - SENS : ce que le ruban veut dire. Couleurs franches, réservées aux données
##     (rubans, disques, courbe, légende) ; chacune a aussi sa FORME, pour une
##     lecture sans les couleurs (daltonisme, impression, vidéoprojecteur pâle) ;
##   - INTERFACE : encres et fonds des panneaux ;
##   - CAMPUS : le décor (sol, rues, bâtiments, lumière). Des tons naturels et
##     sourds qui ne concurrencent aucune couleur de sens.
## Changer une couleur ici la change partout ; aucune autre source ne doit en
## définir (main.gd, campus3d_stylise.gd et personnage3d.gd lisent ce fichier).

# --------------------------------------------------------------------- sens

const SENS := {
	"cercle_creatif": Color("#7b5cd6"),
	"tendance": Color("#2a9d8f"),
	"suivre_la_foule": Color("#e9a23b"),
	"ringard": Color("#c8553d"),
	"ironie": Color("#3d7cc8"),
	"aucun_sens": Color("#9a97a6"),
}
## Forme du repère au-dessus d'un porteur, et du symbole de la légende.
const FORMES := {
	"cercle_creatif": "losange", "tendance": "triangle", "suivre_la_foule": "rond",
	"ironie": "anneau", "ringard": "carre", "aucun_sens": "tiret",
}
## Message privé sans catégorie transmise : un trait neutre, jamais un sens inventé.
const SANS_SENS := Color("#8a879a")
## Ruban terne d'un étudiant qui ne le porte pas.
const NEUTRE := Color("#bdb9c4")

# ---------------------------------------------------------------- interface

const FOND := Color("#f7f6fa")
const ENCRE := Color("#24212e")
const DOUX := Color("#64607a")
const TRAIT := Color("#dcd8e6")
const ALERTE := Color("#b4472f")      # texte d'alerte : contraste 5,0 sur FOND (le rouge « ringard » n'atteint que 4,0)
const VERT := Color("#1f7d71")        # texte d'état : contraste 4,6 sur FOND (le vert « tendance » : 3,1)
const RETIRE := Color("#4f4b5c")      # a retiré le ruban (2D et 3D)
const ETIQUETTE := Color("#24212e")   # fond des étiquettes du campus (semi-opaque)
const SUR_SOMBRE := Color("#fbfaf7")  # texte sur fond sombre
const SUR_SOMBRE_DOUX := Color("#c9c5d6")
const ND := Color("#f0b45a")          # « N/D » : donnée absente du flux
# Plan 2D
const SOL_2D := Color("#e4ead9")
const CHEMIN_2D := Color("#cfc8b4")

# ------------------------------------------------------------------- campus

const PELOUSE := Color("#86a85f")
const PELOUSE_CLAIRE := Color("#9dba73")
const PRAIRIE := Color("#7c9a58")      # au-delà du campus, jusqu'à l'horizon
const BITUME := Color("#5f636b")
const MARQUAGE := Color("#e6e1d3")
const BORDURE := Color("#b8b2a6")
const DALLE := Color("#cdc5b4")        # allées et chemins en dur
const PARVIS := Color("#e2dacb")       # devant les bâtiments : les disques s'y lisent
const EAU := Color("#5b9ec9")
const BOIS := Color("#8a5f3c")
const METAL := Color("#3a3d44")
const FEUILLAGE := Color("#5f8a4a")
const FEUILLAGE_SOMBRE := Color("#4d7244")
const TRONC := Color("#5d4130")
const SOCLE := Color(0.08, 0.07, 0.12, 0.45)   # ombre de contact sous chaque étudiant
# Vêtements par groupe : sourds, impossibles à confondre avec les sens.
const HABITS := {
	"atelier_design": Color("#4a4258"), "cafeteria": Color("#c7b48c"),
	"asso_sportive": Color("#56784a"), "residence_a": Color("#8a6a4f"),
	"club_humour": Color("#9e6b85"), "residence_b": Color("#5d6776"),
}
const HABITS_AUTRES := [Color("#7d6b5a"), Color("#5e6f6a"), Color("#8b7d9c")]
const ACCESSOIRES := [Color("#c0392b"), Color("#2c3e50"), Color("#d4a017"), Color("#16a085"),
	Color("#8e44ad"), Color("#e67e22"), Color("#7f8c8d")]

# ------------------------------------------------------------------ lumière

const CIEL_HAUT := Color("#4f86c6")
const CIEL_HORIZON := Color("#c9dcea")
const CIEL_SOL := Color("#6f8a55")
const SOLEIL := Color("#ffd7a1")       # fin d'après-midi : plus bas, plus chaud
const SOLEIL_ENERGIE := 1.55
const SOLEIL_ELEVATION := -34.0        # degrés (−50 avant le 17/12)
const SOLEIL_AZIMUT := -38.0
const AMBIANCE := 0.32                 # lumière ambiante du ciel (0,5 avant)
