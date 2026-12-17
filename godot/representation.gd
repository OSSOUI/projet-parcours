extends RefCounted
## Modèle de représentation commun aux rendus 2D et 3D.
##
## Il ne dessine rien et ne simule rien. Il lit l'état envoyé par le pont
## (campus.instantane) et en tire ce dont les deux rendus ont besoin, calculé
## UNE fois : qui est dans quel groupe, la case de chaque bâtiment sur le plan,
## le rang de chaque étudiant devant son bâtiment, le réseau, les changements
## d'avis, et une apparence stable par étudiant.
##
## Ce que le moteur ne fournit pas, et que ce fichier n'invente pas :
##   - aucune position ni orientation : le modèle n'a pas d'espace, le "lieu"
##     où l'on se croise est le groupe. La place d'un étudiant est ATTRIBUÉE :
##     son bâtiment (son groupe) et son rang dans l'ordre de l'état ;
##   - l'apparence (teint, cheveux, taille, nuance des vêtements) est un choix
##     d'affichage, dérivé de l'identifiant par une empreinte FNV-1a : le même
##     étudiant a la même apparence à chaque image, à chaque rejeu et dans les
##     deux modes. Elle ne porte aucune information du modèle.

# Place de chaque bâtiment sur le plan, en case (colonne, ligne). Un groupe
# absent de cette table prend la première case libre (3 colonnes).
const PLAN := {
	"atelier_design": Vector2i(0, 0), "cafeteria": Vector2i(1, 0),
	"asso_sportive": Vector2i(2, 0), "residence_a": Vector2i(0, 1),
	"club_humour": Vector2i(1, 1), "residence_b": Vector2i(2, 1),
}

var etat: Dictionary = {}
var agents: Array = []         # agents de l'état, dans l'ordre de l'état
var par_id := {}               # id -> agent (le dictionnaire de l'état, non copié)
var par_nom := {}              # nom en minuscules -> id
var par_groupe := {}           # groupe -> [agents], dans l'ordre de l'état
var groupes: Array = []        # noms des groupes, triés
var cases := {}                # groupe -> Vector2i
var rang := {}                 # id -> rang dans son groupe (0, 1, ...)
var voisins := {}              # id -> {id: "fort" | "faible"}
var ponts := {}                # "groupe_a|groupe_b" -> nombre de liens faibles
var signature := ""            # change quand les agents ou leurs groupes changent
var changements: Array = []    # ids qui ont changé de choix ou de sens à ce message

var _avant := {}               # id -> [porte, categorie], au message précédent


func construire(nouvel_etat: Dictionary, saut: bool) -> void:
	## saut : instantané seul (connexion, saut de rejeu, nouveau run). On ne
	## signale alors aucun changement d'avis, comme la scène le faisait déjà.
	etat = nouvel_etat
	agents = etat.get("agents", [])
	par_id.clear()
	par_nom.clear()
	par_groupe.clear()
	rang.clear()
	var ids := []
	for a in agents:
		var g: String = a.get("groupe", "?")
		if not par_groupe.has(g):
			par_groupe[g] = []
		rang[a["id"]] = (par_groupe[g] as Array).size()
		par_groupe[g].append(a)
		par_id[a["id"]] = a
		par_nom[str(a.get("nom", "")).to_lower()] = a["id"]
		ids.append("%s@%s" % [a["id"], g])
	signature = ",".join(PackedStringArray(ids))
	groupes = par_groupe.keys()
	groupes.sort()
	_attribuer_cases()
	_relier()
	changements = []
	if not saut:
		for a in agents:
			var p = _avant.get(a["id"])
			if p != null and (p[0] != a.get("porte", false) or p[1] != a.get("categorie", "")):
				changements.append(a["id"])
	_avant.clear()
	for a in agents:
		_avant[a["id"]] = [a.get("porte", false), a.get("categorie", "")]


func _attribuer_cases() -> void:
	## Même règle que le plan 2D d'origine : la table PLAN d'abord, puis la
	## première case libre, rangée par rangée de trois.
	cases.clear()
	var prises := {}
	for nom in groupes:
		if PLAN.has(nom):
			cases[nom] = PLAN[nom]
			prises[PLAN[nom]] = true
	for nom in groupes:
		if not cases.has(nom):
			var k := 0
			while prises.has(Vector2i(k % 3, k / 3)):
				k += 1
			cases[nom] = Vector2i(k % 3, k / 3)
			prises[cases[nom]] = true


func _relier() -> void:
	voisins.clear()
	ponts.clear()
	for l in etat.get("liens", []):
		for paire in [[l["a"], l["b"]], [l["b"], l["a"]]]:
			if not voisins.has(paire[0]):
				voisins[paire[0]] = {}
			voisins[paire[0]][paire[1]] = l["type"]
		if l["type"] == "faible" and par_id.has(l["a"]) and par_id.has(l["b"]):
			var paire := [str(par_id[l["a"]].get("groupe", "?")), str(par_id[l["b"]].get("groupe", "?"))]
			paire.sort()
			var cle := "%s|%s" % paire
			ponts[cle] = int(ponts.get(cle, 0)) + 1


func groupe_de(id: String) -> String:
	return str(par_id[id].get("groupe", "?")) if par_id.has(id) else "?"


func id_de(cle: String) -> String:
	## Un destinataire arrive par son identifiant (v2) ou par son nom (v1).
	if par_id.has(cle):
		return cle
	return par_nom.get(cle.to_lower(), "")


func colonnes() -> int:
	var n := 1
	for g in cases:
		n = maxi(n, (cases[g] as Vector2i).x + 1)
	return n


func lignes() -> int:
	var n := 1
	for g in cases:
		n = maxi(n, (cases[g] as Vector2i).y + 1)
	return n


func batiment(g: String) -> Dictionary:
	## Ce que l'état dit d'un groupe, et rien d'autre : effectif, porteurs,
	## sens donnés, membres, ponts vers les autres groupes.
	var membres: Array = par_groupe.get(g, [])
	var porteurs := 0
	var sens := {}
	for a in membres:
		if a.get("porte", false):
			porteurs += 1
		var c: String = a.get("categorie", "aucun_sens")
		sens[c] = int(sens.get(c, 0)) + 1
	var vers := {}
	for cle in ponts:
		var p: PackedStringArray = (cle as String).split("|")
		if p[0] == g and p[1] != g:
			vers[p[1]] = ponts[cle]
		elif p[1] == g and p[0] != g:
			vers[p[0]] = ponts[cle]
	return {"groupe": g, "case": cases.get(g, Vector2i.ZERO), "effectif": membres.size(),
		"porteurs": porteurs, "sens": sens, "membres": membres, "ponts": vers}


func evenement_visuel(evt: Dictionary) -> Dictionary:
	## Ce qu'un événement réel donne à voir. Vide si rien : aucun effet n'est
	## produit sans événement du journal (F6).
	var schema: String = evt.get("schema", "")
	if schema == "publication.v1" or schema == "publication.v2" or schema == "replique.v1":
		var de: String = evt.get("agent", "")
		if not par_id.has(de):
			return {}
		var vers := id_de(str(evt.get("destinataire", "")))
		var prive: bool = schema == "replique.v1" or evt.get("portee", "campus") == "personne"
		return {"type": "prive" if prive and vers != "" else "public", "de": de,
			"vers": vers if prive else "", "categorie": str(evt.get("categorie", "")),
			"schema": schema, "seq": evt.get("seq")}
	if schema == "injection.v1":
		return {"type": "injection", "nature": str(evt.get("nature", "")), "seq": evt.get("seq")}
	return {}


# ------------------------------------------------------------ apparence


const TEINTS := [Color("#f1d0b5"), Color("#e0b391"), Color("#c68d63"), Color("#a26a45"),
	Color("#7c4d31"), Color("#5a3624")]
const CHEVEUX := [Color("#2a1d16"), Color("#4a2f1f"), Color("#7a4b2a"), Color("#b07a3e"),
	Color("#d9b26a"), Color("#1d1d24"), Color("#8c3b2c"), Color("#6d6a73")]
const BAS := [Color("#2f3a4f"), Color("#3b3f46"), Color("#56604f"), Color("#6b5a48"),
	Color("#24324a"), Color("#4a3f52")]
const COIFFURES := ["courts", "courts", "longs", "chignon", "boucles", "rases"]


static func empreinte(texte: String) -> int:
	## FNV-1a sur 32 bits : stable d'une version de Godot à l'autre (String.hash
	## ne promet rien), donc la même apparence à chaque lancement.
	var h := 2166136261
	for octet in texte.to_utf8_buffer():
		h = ((h ^ octet) * 16777619) & 0xFFFFFFFF
	return h


func apparence(id: String) -> Dictionary:
	var h := empreinte(id)
	return {
		"teint": TEINTS[h % TEINTS.size()],
		"cheveux": CHEVEUX[(h >> 4) % CHEVEUX.size()],
		"coiffure": COIFFURES[(h >> 8) % COIFFURES.size()],
		"bas": BAS[(h >> 12) % BAS.size()],
		"nuance": ((h >> 16) % 7 - 3) * 0.035,      # nuance du haut autour de la couleur du groupe
		"taille": 0.94 + float((h >> 20) % 9) * 0.015,
		"phase": float((h >> 24) % 628) / 100.0,    # décalage de l'attente, pour que tous ne respirent pas ensemble
		# Démo du 17/12 : accessoires, pour distinguer les étudiants d'un même groupe.
		# Dérivés de l'identifiant comme le reste : décoratifs, sans aucune donnée.
		"accessoire": ["aucun", "sac", "sac", "casquette", "echarpe", "bonnet", "lunettes"][
			empreinte(id + ":accessoire") % 7],
		"couleur_accessoire": empreinte(id + ":couleur") % 7,
	}
