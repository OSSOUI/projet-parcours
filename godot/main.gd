extends Node2D
## Campus de Tessaline en direct.
## Les données arrivent de pont.py par WebSocket. Rien n'est calculé ici :
## la scène AFFICHE, elle ne simule pas.
##
## Clic sur un étudiant : sa mémoire et la justification de sa dernière
## décision (exigence D2). En v2, la justification est le détail du score
## (chaque terme, puis S) et les sources qui ont fait changer ses croyances.
## Sans sélection, le panneau montre ce que le ruban veut dire, groupe par
## groupe et jour par jour (exigence B1), puis le fil du réseau interne.
## Boutons en bas : injection d'un événement dans le monde en cours (D3).
##
## Ce qui bouge (exigence D1) : un message privé file le long du lien qui
## relie deux étudiants, une publication publique part en onde, un étudiant
## qui change de choix ou de sens s'éclaire un instant, et un bandeau
## s'allume quand une contre-tendance apparaît (le pont la repère).
##
## Le campus est un plan : chaque groupe est un bâtiment, et les ponts du
## réseau tracent les chemins entre bâtiments. Le modèle n'a pas d'autre
## espace (en v2, le "lieu" où l'on croise des gens est le groupe) : le plan
## ne montre aucun déplacement, il montre QUI A VU QUI ce jour-là, d'après
## perception.v2. Ces regards sont la seule rencontre que le modèle connaît.
## Le relief des bâtiments est un simple effet de dessin, en 2D.
##
## Deux représentations du même état (refonte du 12/12) :
##   - plan 2D : ce fichier, inchangé dans son dessin ;
##   - campus 3D stylisé (campus3d_stylise.gd) : personnages et bâtiments
##     construits en code, caméra hybride ;
##   - la 3D d'origine (campus3d.gd) reste disponible en secours (Maj+V).
## Les trois lisent le MÊME modèle de représentation (representation.gd),
## construit une fois par message du pont. Basculer ne reconstruit rien et ne
## touche pas à la simulation : le jour, la sélection, le Journal, La Criée et
## le récit sont dans cette scène, communs aux modes.
##
## Clavier : V bascule plan 2D / campus 3D, Maj+V la 3D d'origine (secours),
## P mode démonstration (3D : le campus prend toute la fenêtre), T replie ou
## rouvre le panneau latéral,
## L passe des regards du jour au réseau, Échap désélectionne,
## G bascule le rendu 3D entre haute qualité et léger.
## N passe d'un onglet du panneau au suivant (Récit, Journal, La Criée, Réseau
## interne, Groupes), H montre ou masque les hypothèses de l'observatrice
## (masquées par défaut). Caméra 3D : voir campus3d_stylise.gd (C vue
## d'ensemble, F suit, O orthographique ou perspective, I prénoms).
##
## Récit : les narrations arrivent du pont, lues dans leur fichier (jamais de
## Kafka, et rien ne repart vers la simulation). Le récit principal ne montre
## que les CONSTATS, calculés depuis le journal et vérifiés ; les hypothèses
## et incertitudes ne s'affichent qu'à part, annoncées comme telles.
##
## Mesure de la démonstration : EPHEMERE_TRACE=<fichier> note chaque message
## reçu (run#seq, narration), chaque demande d'injection de la scène (clic sur
## un bouton, ou appel du programme) et l'accusé du pont qui lui donne son
## commande_id ; EPHEMERE_CAPTURES=<dossier> enregistre une image du campus
## tous les cinq jours et au dernier jour. tests/verifier_clic_godot.py relie
## clic, accusé, injection.v1 du journal et réception par la scène.
##
## Mise en page (refonte visuelle du 17/12, REFONTE_VISUELLE_GODOT.md) :
##   bandeau : Éphémère, jour, effectif, statut du run, pont, indicateurs B2 ;
##   centre  : le campus (3D par défaut), environ 68 % de la largeur ;
##   droite  : panneau repliable (T) : état des tendances, légende, puis
##             Récit, Journal, La Criée, Réseau interne, Groupes ;
##   bas     : l'évolution dans le temps (courbe, jour, injections, rejeu) et
##             les boutons d'injection ;
##   P       : mode démonstration, le campus 3D occupe toute la fenêtre et
##             la scène n'écrit par-dessus que l'essentiel.
## Le campus 3D est dessiné SOUS cette scène (z_index -1) : le fond est la
## couleur d'effacement, et ce qui est écrit ici peut passer par-dessus le campus.
## En rejeu : espace met en pause, flèches gauche et droite changent de jour,
## un clic sur la courbe ou sur le tableau des groupes va à ce jour.

const URL := "ws://localhost:8765"
## Chaque message du pont porte l'état complet du campus : il dépasse 64 Kio vers le
## jour 24 d'un run de 25 jours (991e événement de exp_complet_llm_synchrone_01).
## Au-delà du tampon de réception (65 535 octets par défaut), Godot rejette le message
## et se reconnecte : les événements suivants n'arrivent plus un par un.
const TAMPON_RECEPTION := 16 * 1024 * 1024
const RAYON_MAX := 22.0
const DUREE_VOL := 0.9
const DUREE_ONDE := 1.1
const DUREE_ECLAT := 1.2
const DUREE_ALERTE := 5.0
const JOUR := 1440

# Une couleur par sens possible du ruban. C'est la lecture principale de
# la scène : la couleur dit ce que le ruban VEUT DIRE pour cet étudiant.
# Couleurs et formes : thème unique (theme_ephemere.gd), rien n'est défini ici.
const Charte := preload("res://theme_ephemere.gd")
var COULEURS: Dictionary = Charte.SENS.duplicate()
const LIBELLES := {
	"cercle_creatif": "cercle créatif", "tendance": "tendance",
	"suivre_la_foule": "suit la foule", "ringard": "ringard",
	"ironie": "ironie", "aucun_sens": "aucun sens",
}
const ORDRE_SENS := ["cercle_creatif", "tendance", "suivre_la_foule", "ironie",
	"ringard", "aucun_sens"]
const INJECTIONS := {
	"relais_massif": "relais", "tendance_rivale": "rivale",
	"message": "rumeur", "cloisonnement": "cloison",
}
# Les identifiants de la simulation restent sans accents (contrat
# d'événements) ; seul l'affichage les accentue.
const GROUPES := {
	"atelier_design": "atelier de design", "cafeteria": "cafétéria",
	"asso_sportive": "asso sportive", "residence_a": "résidence A",
	"club_humour": "club humour", "residence_b": "résidence B",
}
const PROFILS := {
	"pionnier": "pionnier", "figure_populaire": "figure populaire",
	"suiveur": "suiveur", "refractaire": "réfractaire", "ironique": "ironique",
}
const MOTS := [
	["atelier design", "atelier de design"], ["cafeteria", "cafétéria"],
	["residence", "résidence"], ["creatif", "créatif"], ["depasse", "dépassé"],
	["ca ne veut", "ça ne veut"], ["refractaire", "réfractaire"],
]
const PRENOMS := ["Ines:Inès", "Lea:Léa", "Theo:Théo", "Ismail:Ismaïl",
	"Said:Saïd", "Chaima:Chaïma"]

var FOND: Color = Charte.FOND
var ENCRE: Color = Charte.ENCRE
var DOUX: Color = Charte.DOUX
var TRAIT: Color = Charte.TRAIT
var ALERTE: Color = Charte.ALERTE
var VERT: Color = Charte.VERT
var SOL: Color = Charte.SOL_2D
var CHEMIN: Color = Charte.CHEMIN_2D
var RETIRE: Color = Charte.RETIRE   # a retiré le ruban (même teinte qu'en 3D)
# Mise en page (17/12), en pixels d'interface : la fenêtre logique fait 1320 × 780
# (project.godot, étirement canvas_items), quelle que soit la taille de l'écran.
const LARGEUR := 1320.0
const HAUTEUR := 780.0
const MARGE := 12.0
const HAUT_BANDEAU := 62.0
const HAUT_ETAT := 38.0           # bande d'état, sous l'en-tête, toujours visible
const LARGEUR_PANNEAU := 392.0
const HAUT_BAS := 176.0
const LARGEUR_COMMANDES := 340.0
const LARGEUR_COLONNE_PLEIN := 400.0   # plein écran : colonne de droite en surimpression
const HAUT_COURBE_PLEIN := 184.0
const PROFONDEUR := Vector2(12, -10)   # relief des bâtiments
# Place de chaque bâtiment sur le plan : representation.gd (PLAN), commune aux modes.
const Representation := preload("res://representation.gd")
const ECART := Vector2(52, 60)
const ONGLETS := ["recit", "journal", "criee", "reseau", "groupes"]
const TITRES_ONGLETS := {"recit": "Récit", "journal": "Journal", "criee": "Criée",
	"reseau": "Réseau", "groupes": "Groupes"}
const JOURNAL_MAX := 600
const CRIEE_MAX := 120

var ws := WebSocketPeer.new()
var connecte := false
var delai_reco := 0.0
var etat := {}
var positions := {}
var rayons := {}
var etiquettes := {}   # id -> lettres uniques dans le rond
var noms_sous := false # place pour écrire le prénom sous chaque rond
var zones := {}
var cases := {}
var ordre_groupes := []
var par_nom := {}
var voisins := {}
var selection := ""
var survol := ""
var voir_reseau := false   # faux : regards du jour ; vrai : réseau
var regards_age := 0.0
var regards_t = null
var police: Font
var police_forte: Font
var regles_prenoms := []
var boutons := []
var bouton_lecture := Rect2()
var rep = Representation.new()   # modèle de représentation commun (representation.gd)
var vue3d               # campus3d_stylise.gd : le campus 3D de la refonte
var vue3d_secours       # campus3d.gd : la 3D d'origine, gardée en secours
var en_3d := true
var secours := false    # vrai : la 3D affichée est celle d'origine
var panneaux_replies := false   # mode démonstration (P) : le campus 3D occupe la fenêtre
var panneau_replie := false     # panneau latéral replié (T) : le centre s'élargit
var boutons_entete := {}        # nom -> Rect2, pour les clics
var boutons_jours := {}         # rejeu : "avant", "apres" -> Rect2
var bilan_recu := false
var selection_batiment := ""   # groupe dont la fiche est ouverte (clic sur un bâtiment)
var tableau := {}      # géométrie du tableau B1, pour les clics
var onglet := "recit"
var rects_onglets := {}        # onglet -> Rect2, pour les clics
var rect_filtre := Rect2()     # Journal : bascule des perceptions
# Journal : les événements REÇUS par la scène, dans l'ordre, avec run#seq. Le
# journal de référence est runs/<run>.jsonl ; après une connexion tardive ou un
# saut de rejeu, la scène ne reçoit qu'un instantané : ce panneau le dit.
var journal := []
var journal_depuis := ""
var journal_perceptions := false   # perceptions et récupérations masquées par défaut
var journal_decalage := 0
# La Criée : publications publiques et articles injectés, à part des messages privés.
var criee := []
var criee_depuis := ""

# Animations, toutes en secondes restantes.
var vols := []      # {de, vers, couleur, reste}
var ondes := []     # {centre, couleur, reste}
var eclats := {}    # id -> reste
var bandeau := {"texte": "", "couleur": Color.BLACK, "reste": 0.0}
var contre_vues := 0
var alerte := 0.0

# Récit de l'observatrice (narratrice.py, via le pont).
var narrations := []         # canaux de chaque narration : constats, hypotheses, incertitudes
var vue_recit := true        # faux : le panneau montre le réseau interne
var voir_hypotheses := false
var trace: FileAccess = null
var captures := ""
# Demandes d'injection de la scène (A, 17/12). Chacune a une référence locale ;
# le pont répond à chaque demande d'injection par un accusé, dans l'ordre (il
# traite les messages d'un client un par un) : l'accusé donne son commande_id,
# que injection.v1 recopie dans le journal.
var demandes := []              # toutes les demandes de cette session, dans l'ordre
var en_attente_accuse := []     # demandes envoyées, sans accusé encore
var par_commande := {}          # commande_id -> demande
var n_demandes := 0
var champ_texte: LineEdit         # panneau d'injection : texte de l'article (facultatif)
var champ_auteur: LineEdit        # signature du message anonyme (Rumeur seulement)
var rect_incidents := Rect2()     # bande d'état : le compteur d'incidents, cliquable
var rect_legende := Rect2()       # légende posée sur le campus (plein écran, panneau replié)
var rect_legende_titre := Rect2() # son titre : un clic la replie ou la déplie
var legende_repliee := false
var rect_fiche_compacte := Rect2()
var journal_incidents := false    # Journal filtré sur les incidents (compteur de la bande d'état)
var rect_filtre_incidents := Rect2()
var rects_etiquettes := []        # étiquettes du campus posées à la dernière image (banc)


func _ready() -> void:
	police = _charger_police("res://polices/NotoSans-Regular.ttf")
	police_forte = _charger_police("res://polices/NotoSans-SemiBold.ttf")
	for paire in PRENOMS:
		var p: PackedStringArray = (paire as String).split(":")
		var re := RegEx.new()
		re.compile("\\b%s\\b" % p[0])
		regles_prenoms.append([re, p[1]])
	_poser_boutons()
	# Fond : la couleur d'effacement. Les vues 3D sont dessinées sous la scène.
	RenderingServer.set_default_clear_color(FOND)
	var centre := _rect_centre()
	vue3d = preload("res://campus3d_stylise.gd").new()
	vue3d.position = centre.position
	vue3d.size = centre.size
	vue3d.z_index = -1
	vue3d.couleurs = COULEURS
	vue3d.police = police_forte
	vue3d.groupes_lisibles = GROUPES
	vue3d.lisible = _prenom
	add_child(vue3d)
	vue3d.agent_clique.connect(_choisir)
	vue3d.batiment_clique.connect(_choisir_batiment)
	# Plein écran : la vue 3D couvre la fenêtre ; un clic sur l'interface posée
	# par-dessus revient à la scène au lieu de sélectionner dans le campus.
	vue3d.interface = _clic_interface
	vue3d_secours = preload("res://campus3d.gd").new()
	vue3d_secours.position = centre.position
	vue3d_secours.size = centre.size
	vue3d_secours.z_index = -1
	vue3d_secours.couleurs = COULEURS
	vue3d_secours.plan = Representation.PLAN
	vue3d_secours.police = police_forte
	vue3d_secours.groupes_lisibles = GROUPES
	vue3d_secours.lisible = _prenom
	vue3d_secours.visible = false
	add_child(vue3d_secours)
	vue3d_secours.agent_clique.connect(_choisir)
	var chemin_trace := OS.get_environment("EPHEMERE_TRACE")
	if chemin_trace != "":
		trace = FileAccess.open(chemin_trace, FileAccess.WRITE)
	captures = OS.get_environment("EPHEMERE_CAPTURES")
	champ_texte = _champ("texte de l'article (vide : texte par défaut du simulateur)", 200)
	champ_auteur = _champ("signature (Rumeur seulement)", 60)
	_connecter()


func _champ(indication: String, longueur: int) -> LineEdit:
	## Un champ du panneau d'injection. Posé à chaque image par _poser_champs.
	var c := LineEdit.new()
	c.placeholder_text = indication
	c.max_length = longueur
	c.add_theme_font_override("font", police)
	c.add_theme_font_size_override("font_size", 12)
	c.visible = false
	c.text_submitted.connect(func(_t): c.release_focus())
	var fond := StyleBoxFlat.new()
	fond.bg_color = Color.WHITE
	fond.border_color = TRAIT.darkened(0.15)
	fond.set_border_width_all(1)
	fond.content_margin_left = 6
	fond.content_margin_right = 6
	var actif := fond.duplicate()
	actif.border_color = ENCRE
	var inactif := fond.duplicate()
	inactif.bg_color = Color(TRAIT, 0.35)
	c.add_theme_stylebox_override("normal", fond)
	c.add_theme_stylebox_override("focus", actif)
	c.add_theme_stylebox_override("read_only", inactif)
	c.add_theme_color_override("font_color", ENCRE)
	c.add_theme_color_override("font_placeholder_color", DOUX)
	c.add_theme_color_override("font_uneditable_color", DOUX)
	c.add_theme_color_override("caret_color", ENCRE)
	add_child(c)
	return c


func _connecter() -> void:
	ws = WebSocketPeer.new()
	ws.inbound_buffer_size = TAMPON_RECEPTION
	ws.connect_to_url(URL)


func _choisir(id: String) -> void:
	selection = id
	if id != "":
		selection_batiment = ""


func _choisir_batiment(groupe: String) -> void:
	selection_batiment = groupe
	if groupe != "":
		selection = ""


func _vue3d_active():
	return vue3d_secours if secours else vue3d


func _charger_police(chemin: String) -> Font:
	## Police complète (accents compris), lue directement depuis le fichier :
	## pas besoin de l'importer dans l'éditeur. Repli sur la police par défaut.
	if FileAccess.file_exists(chemin):
		var f := FontFile.new()
		if f.load_dynamic_font(chemin) == OK:
			return f
	return ThemeDB.fallback_font


func _poser_boutons() -> void:
	var noms := [
		{"titre": "Relais massif", "nature": "relais_massif"},
		{"titre": "Tendance rivale", "nature": "tendance_rivale"},
		{"titre": "Rumeur", "nature": "message"},
		{"titre": "Cloisonner", "nature": "cloisonnement"},
	]
	for n in noms:
		# Le rectangle est posé au dessin (_commandes), selon la mise en page.
		boutons.append({"titre": n["titre"], "nature": n["nature"], "rect": Rect2()})


func _process(delta: float) -> void:
	ws.poll()
	var s := ws.get_ready_state()
	if s == WebSocketPeer.STATE_OPEN:
		connecte = true
		while ws.get_available_packet_count() > 0:
			_recevoir(ws.get_packet().get_string_from_utf8())
	elif s == WebSocketPeer.STATE_CLOSED:
		connecte = false
		delai_reco -= delta
		if delai_reco <= 0.0:
			delai_reco = 2.0
			_connecter()
	_vieillir(delta)
	for v in [vue3d, vue3d_secours]:
		v.selection = selection
		v.voir_reseau = voir_reseau
	vue3d.selection_batiment = selection_batiment
	survol = _vue3d_active().survol if en_3d else _agent_sous(get_global_mouse_position())
	_poser_champs()
	queue_redraw()


func _vieillir(delta: float) -> void:
	for v in vols:
		v["reste"] -= delta
	vols = vols.filter(func(v): return v["reste"] > 0.0)
	for o in ondes:
		o["reste"] -= delta
	ondes = ondes.filter(func(o): return o["reste"] > 0.0)
	for id in eclats.keys():
		eclats[id] -= delta
		if eclats[id] <= 0.0:
			eclats.erase(id)
	bandeau["reste"] = maxf(0.0, float(bandeau["reste"]) - delta)
	alerte = maxf(0.0, alerte - delta)
	regards_age += delta


# ------------------------------------------------------------ réception


func _recevoir(brut: String) -> void:
	var lu = JSON.parse_string(brut)
	if typeof(lu) != TYPE_DICTIONARY:
		return
	if lu.get("type", "") == "accuse":
		_annoncer(lu)
		return
	if lu.get("type", "") == "narration":
		_recevoir_narration(lu["narration"])
		return
	var run_avant: String = str(etat.get("run", ""))
	var jour_avant := _jour()
	if lu.has("etat"):
		etat = lu["etat"]
	elif lu.get("type", "") == "etat":
		etat = lu
	narrations = etat.get("narrations", narrations)
	_tracer(lu)
	var saut: bool = not lu.has("evenement")   # instantané seul : connexion ou saut de rejeu
	if str(etat.get("run", "")) != run_avant:
		selection = ""
		selection_batiment = ""
		saut = true
		bilan_recu = false
	if lu.has("evenement") and str(lu["evenement"].get("schema", "")) == "bilan.v1":
		bilan_recu = true
	var discontinu: bool = saut or absi(_jour() - jour_avant) > 1
	if discontinu:
		vols.clear()
		ondes.clear()
		eclats.clear()
		vue3d.vider_animations()
		vue3d_secours.vider_animations()
	rep.construire(etat, discontinu)
	_placer()
	vue3d.mettre_a_jour(rep)
	vue3d_secours.mettre_a_jour(etat, voisins)
	if discontinu:
		_reprendre_journal()
	if lu.has("evenement"):
		_noter(lu["evenement"])
	# Un nouveau jour de regards apparaît en fondu.
	if str(etat.get("regards_t")) != str(regards_t):
		regards_t = etat.get("regards_t")
		regards_age = 0.0
	# Un étudiant qui change de choix ou de sens s'éclaire un instant.
	for id in rep.changements:
		eclats[id] = DUREE_ECLAT
		vue3d.eclater(id)
		vue3d_secours.eclater(id)
	# Une contre-tendance nouvelle allume le bandeau ; après un saut, on
	# reprend le compte sans rien allumer.
	var n: int = etat.get("contre_tendances", []).size()
	if n > contre_vues and not saut:
		alerte = DUREE_ALERTE
	contre_vues = n
	if lu.has("evenement"):
		_animer(lu["evenement"])
		var e: Dictionary = lu["evenement"]
		if e.get("schema", "") == "indicateurs.v1" and captures != "":
			var j := int(e.get("t_sim", 0)) / JOUR
			if j > 0 and (j % 5 == 0 or j == _jours()):
				_capturer("%s/jour_%02d.png" % [captures, j])
		elif e.get("schema", "") == "bilan.v1" and captures != "":
			_capturer_final()


func _recevoir_narration(n: Dictionary) -> void:
	var garde := []
	for x in narrations:
		if x.get("narration", "") != n.get("narration", ""):
			garde.append(x)
	garde.append(n)
	narrations = garde
	if trace:
		trace.store_line(JSON.stringify({"ms": Time.get_ticks_msec(), "type": "narration",
			"run": etat.get("run", ""), "narration": n.get("narration", ""),
			"t_sim": n.get("t_sim", 0), "constats": n.get("constats", []).size(),
			"hypotheses": n.get("hypotheses", []).size(),
			"incertitudes": n.get("incertitudes", []).size()}))
		trace.flush()


func _tracer(lu: Dictionary) -> void:
	## Une ligne par message appliqué : c'est ce que la scène a reçu et affiché.
	if not trace:
		return
	var e: Dictionary = lu.get("evenement", {})
	var ligne := {"ms": Time.get_ticks_msec(),
		"type": "evenement" if lu.has("evenement") else "etat",
		"run": etat.get("run", ""), "seq": e.get("seq", null), "schema": e.get("schema", null),
		"vus": etat.get("indicateurs", {}).get("evenements_vus", 0),
		"narrations": narrations.size()}
	if e.get("schema", "") == "injection.v1":
		# A : l'injection reçue, reliée (ou non) à une demande de cette scène.
		var cid = e.get("commande_id")
		var d: Dictionary = par_commande.get(str(cid), {}) if cid != null else {}
		ligne.merge({"commande_id": cid, "source": e.get("source"), "nature": e.get("nature"),
			"ref": d.get("ref"), "origine": d.get("origine")})
	trace.store_line(JSON.stringify(ligne))
	trace.flush()


func _ecrire_trace(ligne: Dictionary) -> void:
	ligne["ms"] = Time.get_ticks_msec()
	if trace:
		trace.store_line(JSON.stringify(ligne))
		trace.flush()


func _capturer_final() -> void:
	## La dernière narration arrive après le bilan (le modèle met quelques secondes) :
	## l'image finale est prise 20 s plus tard, récit complet.
	await get_tree().create_timer(20.0).timeout
	_capturer("%s/final.png" % captures)


func _capturer(chemin: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	await RenderingServer.frame_post_draw
	var image := get_viewport().get_texture().get_image()
	if image:
		DirAccess.make_dir_recursive_absolute(chemin.get_base_dir())
		image.save_png(chemin)


func _animer(evt: Dictionary) -> void:
	## Un événement réel, une fois traduit par la représentation commune, anime
	## les deux rendus. Aucun effet sans événement.
	var ev: Dictionary = rep.evenement_visuel(evt)
	match ev.get("type", ""):
		"prive", "public":
			var de: String = ev["de"]
			if not positions.has(de):
				return
			# Sans catégorie transmise par le message : trait neutre, jamais un sens inventé.
			var couleur: Color = COULEURS.get(ev["categorie"], Charte.SANS_SENS)
			if ev["type"] == "prive":
				vols.append({"de": de, "vers": ev["vers"], "couleur": couleur, "reste": DUREE_VOL})
			else:
				ondes.append({"centre": positions[de], "couleur": couleur, "reste": DUREE_ONDE})
			vue3d.animer(ev, couleur)
			vue3d_secours.animer_message(de, ev["vers"], couleur)
		"injection":
			# Retour du panneau d'injection : la demande de cette scène est appliquée.
			var cid = evt.get("commande_id")
			if cid != null and par_commande.has(str(cid)):
				var dd = evt.get("details", {})
				par_commande[str(cid)]["injection"] = {"t_sim_lisible": evt.get("t_sim_lisible", ""),
					"seq": evt.get("seq"), "statut": evt.get("statut"),
					"agents_touches": dd.get("agents_touches") if dd is Dictionary else null}
			# B : le texte de l'article, tel que l'événement le porte, et d'où il vient.
			var d = evt.get("details", {})
			var texte: String = str(d.get("texte", "")) if d is Dictionary else ""
			var quoi := "injection : %s" % str(ev["nature"]).replace("_", " ")
			bandeau = {"texte": quoi + (" — « %s »" % _lisible(texte) if texte != "" else "")
				+ "  (%s)" % _provenance(evt), "couleur": ENCRE, "reste": 6.0}


func _annoncer(accuse: Dictionary) -> void:
	var nature: String = str(accuse.get("nature", "")).replace("_", " ")
	var ok: bool = accuse.get("ok", false)
	bandeau = {"texte": "%s : %s" % [nature, accuse.get("texte", "")],
		"couleur": VERT if ok else ALERTE, "reste": 4.0}
	if str(accuse.get("nature", "")) == "rejeu":
		return
	# Accusé d'une demande d'injection : le pont répond dans l'ordre des demandes.
	var demande: Dictionary = en_attente_accuse.pop_front() if not en_attente_accuse.is_empty() else {}
	var cid = accuse.get("commande_id")
	if not demande.is_empty():
		demande["accuse"] = {"ok": ok, "texte": str(accuse.get("texte", "")), "commande_id": cid}
		if cid != null:
			par_commande[str(cid)] = demande
	_ecrire_trace({"type": "accuse", "ref": demande.get("ref"), "origine": demande.get("origine"),
		"nature": accuse.get("nature", ""), "ok": ok, "texte": accuse.get("texte", ""),
		"commande_id": cid, "run": etat.get("run", "")})


func _id_de(cle: String) -> String:
	## v2 nomme le destinataire par son id, v1 par son nom.
	return rep.id_de(cle)


func _jour() -> int:
	## Jours simulés écoulés. Le relevé de t = 25 x 1440 s'écrit "J26 00:00",
	## mais c'est la FIN du jour 25 : le run de 25 jours ne dure pas 26 jours.
	return int(etat.get("indicateurs", {}).get("t_sim", 0)) / JOUR


func _jours() -> int:
	var r: Dictionary = etat.get("rejeu", {})
	if r.has("jours"):
		return int(r["jours"])
	if etat.get("jours") != null:
		return int(etat["jours"])
	return maxi(1, etat.get("historique", []).size() - 1)


func _placer() -> void:
	## Un bâtiment par groupe, les étudiants rangés en grille à l'intérieur.
	## La grille et la taille des ronds suivent l'effectif : 20, 50 ou 100.
	## Groupes, cases et voisins viennent de la représentation commune ; seule
	## la mise en page en pixels est propre au plan 2D.
	var par_groupe: Dictionary = rep.par_groupe
	par_nom = rep.par_nom
	var noms: Array = rep.groupes
	zones.clear()
	positions.clear()
	rayons.clear()
	cases = rep.cases
	ordre_groupes = noms.duplicate()
	ordre_groupes.sort_custom(_avant_sur_plan)
	var colonnes := 3
	var lignes := 1
	for nom in cases:
		lignes = maxi(lignes, (cases[nom] as Vector2i).y + 1)
	var zg := _zone_groupes()
	var largeur := (zg.size.x - ECART.x * (colonnes - 1)) / colonnes
	var hauteur := (zg.size.y - ECART.y * (lignes - 1)) / lignes
	noms_sous = true
	for nom in noms:
		var cell: Vector2i = cases[nom]
		var zone := Rect2(zg.position.x + cell.x * (largeur + ECART.x),
			zg.position.y + cell.y * (hauteur + ECART.y), largeur, hauteur)
		zones[nom] = zone
		var liste: Array = par_groupe[nom]
		var interieur := Rect2(zone.position + Vector2(12, 34), zone.size - Vector2(24, 40))
		var n := liste.size()
		var cols := clampi(ceili(sqrt(n * interieur.size.x / interieur.size.y)), 1, n)
		var rangs := ceili(float(n) / cols)
		var pas := Vector2(interieur.size.x / cols, interieur.size.y / rangs)
		if pas.x < 48.0 or pas.y < 48.0:
			noms_sous = false
		var r := clampf(minf(pas.x, pas.y) * 0.3, 6.0, RAYON_MAX)
		for j in n:
			var c := Vector2(j % cols + 0.5, j / cols + 0.5)
			# Un peu plus haut que le centre de la case : le prénom va dessous.
			positions[liste[j]["id"]] = interieur.position + c * pas - Vector2(0, pas.y * 0.1)
			rayons[liste[j]["id"]] = r
	_etiqueter()
	voisins = rep.voisins


func _avant_sur_plan(a, b) -> bool:
	## Ordre de lecture du plan : ligne par ligne, de gauche à droite.
	var ca: Vector2i = cases[a]
	var cb: Vector2i = cases[b]
	return ca.y * 10 + ca.x < cb.y * 10 + cb.x


func _etiqueter() -> void:
	## Les lettres dans chaque rond : le plus court début de prénom qui ne
	## désigne qu'un seul étudiant ("Ad" et "Ay", pas deux "A").
	etiquettes.clear()
	var prenoms := {}
	for a in etat.get("agents", []):
		prenoms[a["id"]] = _prenom(str(a.get("nom", "?")))
	for id in prenoms:
		var p: String = prenoms[id]
		var longueur := 1
		while longueur < 3:
			var unique := true
			for autre in prenoms:
				if autre != id and (prenoms[autre] as String).begins_with(p.substr(0, longueur)):
					unique = false
					break
			if unique:
				break
			longueur += 1
		var lettres := p.substr(0, longueur)
		var morceaux := p.split(" ")   # "Ines 2" à 100 agents
		if morceaux.size() > 1:
			lettres = p.substr(0, 1) + morceaux[1]
		etiquettes[id] = lettres


func _agent_sous(p: Vector2) -> String:
	for id in positions:
		if (positions[id] as Vector2).distance_to(p) <= float(rayons[id]) + 6:
			return id
	return ""


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed:
		if en_3d and not secours and vue3d.touche(event):
			return   # touche de caméra (campus3d_stylise.gd)
		if event.keycode == KEY_X:
			_basculer_decor(event.shift_pressed)
		elif event.keycode == KEY_L:
			voir_reseau = not voir_reseau
		elif event.keycode == KEY_ESCAPE:
			selection = ""
			selection_batiment = ""
		elif event.keycode == KEY_V and event.shift_pressed:
			_basculer_secours()
		elif event.keycode == KEY_V:
			_basculer_vue()
		elif event.keycode == KEY_P:
			_basculer_panneaux()
		elif event.keycode == KEY_T:
			_basculer_panneau_lateral()
		elif event.keycode == KEY_G:
			var haute: bool = not vue3d.haute_qualite
			vue3d.regler_qualite(haute)
			vue3d_secours.regler_qualite(haute)
			bandeau = {"texte": "rendu 3D " + ("haute qualité" if haute else "léger"),
				"couleur": ENCRE, "reste": 2.0}
		elif event.keycode == KEY_N:
			_choisir_onglet(ONGLETS[(ONGLETS.find(onglet) + 1) % ONGLETS.size()])
		elif event.keycode == KEY_H:
			voir_hypotheses = not voir_hypotheses
			bandeau = {"texte": "hypothèses " + ("affichées, à part" if voir_hypotheses else "masquées"),
				"couleur": ENCRE, "reste": 2.0}
		elif event.keycode == KEY_SPACE:
			_basculer_lecture()
		elif event.keycode == KEY_LEFT:
			_aller_a(_jour() - 1)
		elif event.keycode == KEY_RIGHT:
			_aller_a(_jour() + 1)
		return
	if not (event is InputEventMouseButton and event.pressed):
		return
	var p: Vector2 = event.position
	if _clic_interface(event, p):
		return
	if event.button_index != MOUSE_BUTTON_LEFT:
		return
	# En 3D, les clics sur le campus passent par la vue 3D (signaux agent_clique et
	# batiment_clique). En 2D : un étudiant, sinon le bâtiment sous le pointeur.
	if en_3d:
		selection = ""
		return
	var id := _agent_sous(p)
	if id != "":
		_choisir(id)
		return
	selection = ""
	selection_batiment = ""
	for nom in zones:
		if (zones[nom] as Rect2).has_point(p):
			_choisir_batiment(nom)
			return


func _sur_interface(p: Vector2) -> bool:
	## Vrai si le point est sur l'interface (en-tête, bande d'état, panneau, courbe,
	## commandes, légende posée sur le campus) et non sur le campus lui-même.
	if p.y < _haut():
		return true
	if not panneau_replie and _rect_panneau().has_point(p):
		return true
	for r in [_rect_courbe(), _rect_commandes(), rect_legende, rect_fiche_compacte]:
		if (r as Rect2).has_point(p):
			return true
	return false


func _clic_interface(event: InputEventMouseButton, p: Vector2) -> bool:
	## Un clic (ou la molette) sur l'interface. Rend vrai s'il lui revient : la vue
	## 3D l'appelle avant tout (en plein écran elle couvre la fenêtre), puis
	## _unhandled_input pour ce qui tombe hors de la vue.
	if not event.pressed:
		return _sur_interface(p)
	for c in [champ_texte, champ_auteur]:
		if c and c.has_focus() and not c.get_global_rect().has_point(p):
			c.release_focus()
	if event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		if onglet == "journal" and not panneau_replie and _rect_panneau().has_point(p) \
				and not _panneau_occupe():
			journal_decalage = maxi(0, journal_decalage
				+ (3 if event.button_index == MOUSE_BUTTON_WHEEL_UP else -3))
			return true
		return _sur_interface(p)
	if event.button_index != MOUSE_BUTTON_LEFT:
		return _sur_interface(p)
	for nom in boutons_entete:
		if (boutons_entete[nom] as Rect2).has_point(p):
			match nom:
				"vue":
					_basculer_vue()
				"panneau":
					_basculer_panneau_lateral()
				"plein":
					_basculer_panneaux()
				"decor":
					_basculer_decor(false)
			return true
	if rect_incidents.has_point(p):
		_montrer_incidents()
		return true
	if rect_legende_titre.has_point(p):
		legende_repliee = not legende_repliee
		return true
	if not panneau_replie and not _panneau_occupe():
		for o in rects_onglets:
			if (rects_onglets[o] as Rect2).has_point(p):
				_choisir_onglet(o)
				return true
		if onglet == "journal" and rect_filtre.has_point(p):
			journal_perceptions = not journal_perceptions
			journal_decalage = 0
			return true
		if onglet == "journal" and rect_filtre_incidents.has_point(p):
			journal_incidents = not journal_incidents
			journal_decalage = 0
			return true
	for b in boutons:
		if (b["rect"] as Rect2).has_point(p):
			# A : le seul chemin d'un clic de souris vers une injection.
			_injecter(b["nature"], "clic_souris", event, _details_injection(b["nature"]))
			return true
	if etat.has("rejeu"):
		if bouton_lecture.has_point(p):
			_basculer_lecture()
			return true
		if boutons_jours.get("avant", Rect2()).has_point(p):
			_aller_a(_jour() - 1)
			return true
		if boutons_jours.get("apres", Rect2()).has_point(p):
			_aller_a(_jour() + 1)
			return true
		var trace := _trace_courbe()
		if trace.grow(6).has_point(p):
			_aller_a(roundi((p.x - trace.position.x) / trace.size.x * _jours()))
			return true
		if not tableau.is_empty() and onglet == "groupes" and not panneau_replie \
				and (tableau["rect"] as Rect2).has_point(p):
			var r: Rect2 = tableau["rect"]
			_aller_a(int((p.x - r.position.x) / float(tableau["colonne"])))
			return true
	return _sur_interface(p)


func _montrer_incidents() -> void:
	## Le compteur d'incidents de la bande d'état mène au Journal, filtré sur eux.
	selection = ""
	selection_batiment = ""
	panneau_replie = false
	_choisir_onglet("journal")
	journal_incidents = true
	_montrer_vues()


func _basculer_decor(animations: bool) -> void:
	## X : le nœud « Decor » du campus 3D (végétation, mobilier, identité des lieux,
	## cœur du campus) ; Maj+X : ses seules micro-animations. Les données, les
	## étudiants et les animations d'événements ne changent pas.
	if animations:
		vue3d.animations_decor = not vue3d.animations_decor
		bandeau = {"texte": "animations décoratives " + ("actives" if vue3d.animations_decor else "arrêtées"),
			"couleur": ENCRE, "reste": 2.0}
	else:
		vue3d.decor_visible = not vue3d.decor_visible
		bandeau = {"texte": "décor " + ("affiché" if vue3d.decor_visible else "masqué : bâtiments, sol et étudiants seuls"),
			"couleur": ENCRE, "reste": 2.5}


func _basculer_vue() -> void:
	## Change de représentation, rien d'autre : l'état, la sélection, le Journal,
	## La Criée et le récit sont dans cette scène et restent tels quels.
	en_3d = not en_3d
	_montrer_vues()


func _basculer_secours() -> void:
	secours = not secours
	en_3d = true
	_montrer_vues()
	bandeau = {"texte": "3D d'origine (secours)" if secours else "campus 3D stylisé",
		"couleur": ENCRE, "reste": 2.5}


func _basculer_panneaux() -> void:
	## Mode démonstration (P) : le campus 3D stylisé occupe toute la fenêtre.
	if not en_3d or secours:
		bandeau = {"texte": "P : mode démonstration dans le campus 3D stylisé seulement",
			"couleur": DOUX, "reste": 2.5}
		return
	panneaux_replies = not panneaux_replies
	_montrer_vues()


func _basculer_panneau_lateral() -> void:
	## T : le panneau latéral se replie, le campus et la courbe s'élargissent.
	## En plein écran, seul le panneau de la colonne de droite disparaît.
	panneau_replie = not panneau_replie
	_montrer_vues()


func _montrer_vues() -> void:
	## La 3D d'origine garde sa taille (elle gère seule ses pixels réels) ;
	## le campus stylisé suit la mise en page : centre, centre élargi (T), ou
	## toute la fenêtre (P). Le plan 2D recalcule ses places dans sa zone.
	if secours:
		panneaux_replies = false
	var r := _rect_3d()
	vue3d.position = r.position
	vue3d.zone_utile = Rect2(_rect_campus_libre().position - r.position, _rect_campus_libre().size) \
		if _plein() else Rect2()
	vue3d.redimensionner(r.size)
	vue3d.visible = en_3d and not secours
	vue3d_secours.visible = en_3d and secours
	if not etat.is_empty():
		_placer()


# ------------------------------------------------------------ mise en page


func _haut() -> float:
	## Bas de l'en-tête et de la bande d'état : le contenu commence ici.
	return HAUT_BANDEAU + HAUT_ETAT


func _plein() -> bool:
	## Plein écran (P) : le campus 3D stylisé couvre la fenêtre, l'interface reste.
	return panneaux_replies and en_3d


func _rect_centre() -> Rect2:
	## Le campus : environ 68 % de la largeur ; plus large panneau replié.
	var l := LARGEUR - 2.0 * MARGE - (0.0 if panneau_replie else LARGEUR_PANNEAU + MARGE)
	return Rect2(MARGE, _haut() + 4.0, l, HAUTEUR - _haut() - HAUT_BAS - 2.0 * MARGE)


func _rect_3d() -> Rect2:
	if _plein():
		return Rect2(0, 0, LARGEUR, HAUTEUR)
	return _rect_centre()


func _rect_campus_libre() -> Rect2:
	## La part du campus que rien ne couvre, en coordonnées de la scène : le
	## centre, ou en plein écran la fenêtre moins l'en-tête et la colonne de droite.
	if _plein():
		return Rect2(0, _haut(), LARGEUR - LARGEUR_COLONNE_PLEIN - 2.0 * MARGE, HAUTEUR - _haut())
	return _rect_centre()


func _x_colonne() -> float:
	return LARGEUR - MARGE - LARGEUR_COLONNE_PLEIN


func _rect_bas() -> Rect2:
	var c := _rect_centre()
	return Rect2(MARGE, c.end.y + 8.0, c.size.x, HAUT_BAS)


func _rect_courbe() -> Rect2:
	if _plein():
		return Rect2(_x_colonne(), HAUTEUR - MARGE - HAUT_BAS - 8.0 - HAUT_COURBE_PLEIN,
			LARGEUR_COLONNE_PLEIN, HAUT_COURBE_PLEIN)
	var b := _rect_bas()
	return Rect2(b.position, Vector2(b.size.x - LARGEUR_COMMANDES - 8.0, b.size.y))


func _rect_commandes() -> Rect2:
	if _plein():
		return Rect2(_x_colonne(), HAUTEUR - MARGE - HAUT_BAS, LARGEUR_COLONNE_PLEIN, HAUT_BAS)
	var b := _rect_bas()
	return Rect2(b.end.x - LARGEUR_COMMANDES, b.position.y, LARGEUR_COMMANDES, b.size.y)


func _zone_groupes() -> Rect2:
	## Le plan 2D dans le centre : la même règle de grille qu'avant, à sa taille.
	var c := _rect_centre()
	return Rect2(c.position.x + 22.0, c.position.y + 44.0,
		c.size.x - 44.0 - PROFONDEUR.x, c.size.y - 58.0)


func _choisir_onglet(o: String) -> void:
	onglet = o
	vue_recit = o == "recit"
	journal_decalage = 0


func _rect_panneau() -> Rect2:
	if _plein():
		var y := _haut() + 8.0
		return Rect2(_x_colonne(), y, LARGEUR_COLONNE_PLEIN, _rect_courbe().position.y - 8.0 - y)
	return Rect2(LARGEUR - MARGE - LARGEUR_PANNEAU, _haut() + 4.0, LARGEUR_PANNEAU,
		HAUTEUR - _haut() - 4.0 - MARGE)


func _panneau_occupe() -> bool:
	## Une fiche (étudiant ou bâtiment) remplace les onglets.
	return not _agent(selection).is_empty() or selection_batiment != ""


func _envoyer(message: Dictionary) -> bool:
	if ws.get_ready_state() != WebSocketPeer.STATE_OPEN:
		bandeau = {"texte": "pont absent", "couleur": ALERTE, "reste": 3.0}
		return false
	ws.send_text(JSON.stringify(message))
	return true


func _aller_a(jour: int) -> void:
	## En rejeu seulement : le pont reconstruit l'état à la fin de ce jour.
	if etat.has("rejeu"):
		_envoyer({"type": "rejeu", "action": "aller_a", "jour": clampi(jour, 0, _jours())})


func _basculer_lecture() -> void:
	if etat.has("rejeu"):
		var en_pause: bool = etat["rejeu"].get("pause", false)
		_envoyer({"type": "rejeu", "action": "lecture" if en_pause else "pause"})


func _injections_possibles() -> bool:
	## Le modèle v2 ne lit pas encore les commandes (étape 7 de la migration).
	return connecte and etat.get("modele_social", "v1") != "v2" and not etat.has("rejeu")


func _injecter(nature: String, origine := "programme", evenement: InputEvent = null,
		details := {}) -> Dictionary:
	## Demande au pont de bousculer le monde. La scène ne décide de rien :
	## elle demande, le pont publie, la simulation applique. Le pont répond
	## par un accusé, affiché dans le bandeau.
	##
	## A (17/12) : chaque demande est tracée AU MOMENT où elle part, avec son
	## origine. "clic_souris" n'est passé que par _unhandled_input, sur un bouton
	## d'injection. Un clic n'est dit humain ("clic_humain") que si le moteur
	## d'entrées de Godot voit lui-même le bouton gauche enfoncé, dans une vraie
	## fenêtre : un événement fabriqué par un test et remis directement à la
	## scène est noté "clic_simule". Un appel du programme est "demande_programme".
	## Le message envoyé au pont ne change pas (même contrat qu'avant).
	n_demandes += 1
	var type := "demande_programme"
	var ligne := {"ref": "scene-%d-%d" % [Time.get_ticks_msec(), n_demandes], "nature": nature,
		"origine": origine, "run": str(etat.get("run", "")),
		"t_sim_affiche": int(etat.get("indicateurs", {}).get("t_sim", 0)),
		"t_sim_lisible": str(etat.get("indicateurs", {}).get("t_sim_lisible", "")),
		"heure": Time.get_datetime_string_from_system(false, true)}
	if origine == "clic_souris":
		var enfonce := Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)
		var fenetre := DisplayServer.get_name() != "headless"
		type = "clic_humain" if enfonce and fenetre else "clic_simule"
		ligne["input_bouton_enfonce"] = enfonce
		ligne["affichage"] = DisplayServer.get_name()
		if evenement is InputEventMouseButton:
			var b := evenement as InputEventMouseButton
			ligne["position"] = [snappedf(b.position.x, 0.1), snappedf(b.position.y, 0.1)]
			ligne["appareil"] = b.device
	ligne["type"] = type
	ligne["details"] = details.duplicate()
	ligne["envoyee"] = _envoyer({"type": "injection", "nature": nature, "details": details})
	if ligne["envoyee"] and not details.is_empty():
		champ_texte.clear()
		champ_auteur.clear()
	if ligne["envoyee"]:
		en_attente_accuse.append(ligne)
	demandes.append(ligne)
	_ecrire_trace(ligne.duplicate())
	print("[scene] %s : %s (ref %s, %s)" % [type.replace("_", " "), nature, ligne["ref"],
		"envoyée au pont" if ligne["envoyee"] else "pont absent, rien envoyé"])
	return ligne


func _provenance(evt: Dictionary) -> String:
	## D'où vient une injection, d'après l'événement et ce que la scène a demandé.
	var source := str(evt.get("source", "source inconnue"))
	var cid = evt.get("commande_id")
	if cid == null:
		return "source %s, sans commande_id" % source
	var d: Dictionary = par_commande.get(str(cid), {})
	if d.is_empty():
		return "source %s, commande %s : demandée hors de cette scène" % [source, str(cid).left(8)]
	var qui: String = {"clic_humain": "clic sur ce poste", "clic_simule": "clic simulé (test)",
		"demande_programme": "demande du programme"}.get(str(d.get("type", "")), "demande")
	return "source %s, commande %s : %s à %s" % [source, str(cid).left(8), qui,
		str(d.get("heure", "")).substr(11, 8)]


# ------------------------------------------------------------------ texte


func _lisible(texte: String) -> String:
	## Accents des textes venus de la simulation, pour l'affichage seulement.
	for m in MOTS:
		texte = texte.replace(m[0], m[1])
	for r in regles_prenoms:
		texte = (r[0] as RegEx).sub(texte, r[1], true)
	return texte


func _prenom(nom: String) -> String:
	return _lisible(nom)


func _groupe(g: String) -> String:
	return GROUPES.get(g, g.replace("_", " "))


func _txt(pos: Vector2, texte: String, taille := 14, couleur := ENCRE, forte := false) -> void:
	draw_string(police_forte if forte else police, pos, texte, HORIZONTAL_ALIGNMENT_LEFT,
		-1, taille, couleur)


func _largeur(texte: String, taille: int, forte := false) -> float:
	var f: Font = police_forte if forte else police
	return f.get_string_size(texte, HORIZONTAL_ALIGNMENT_LEFT, -1, taille).x


func _pastille(centre: Vector2, texte: String, taille := 12, couleur := DOUX) -> Rect2:
	## Une étiquette sur fond clair, lisible au-dessus des chemins et des toits.
	var l := _largeur(texte, taille) + 10.0
	var r := Rect2(centre - Vector2(l / 2.0, taille * 0.8), Vector2(l, taille * 1.6))
	draw_rect(r, Color(FOND, 0.94))
	draw_rect(r, Color(couleur, 0.5), false, 1.0)
	_txt(Vector2(r.position.x + 5, centre.y + taille * 0.36), texte, taille, couleur)
	return r


# ------------------------------------------------------------------ dessin


func _draw() -> void:
	## Le fond est la couleur d'effacement : le campus 3D, dessiné sous la scène,
	## reste visible là où elle n'écrit rien. En plein écran (P), il couvre la
	## fenêtre et l'interface entière est posée par-dessus : rien n'est retiré.
	rect_legende = Rect2()
	rect_legende_titre = Rect2()
	rect_fiche_compacte = Rect2()
	var plein := _plein()
	if not en_3d:
		_groupes()
	elif not plein:
		draw_rect(_rect_centre(), TRAIT.darkened(0.1), false, 1.0)
	if en_3d and not secours:
		_etiquettes_campus()
	var libre := _rect_campus_libre()
	if plein:
		_legende_compacte(libre.position + Vector2(12, libre.size.y - 12), true)
	_courbe()
	_commandes()
	if panneau_replie:
		if not plein:
			_legende_compacte(libre.position + Vector2(12, libre.size.y - 12), false)
		_fiche_compacte(Vector2(libre.end.x - 316, libre.position.y + 12))
	else:
		_panneau()
	if not en_3d:
		_infobulle()
	_entete()
	_bande_etat()
	_toast(libre)


func _etiquettes_campus() -> void:
	## Les noms des bâtiments et des étudiants du campus 3D, dessinés ici, en 2D,
	## sur un fond sombre semi-opaque : contraste constant quel que soit le décor,
	## et jamais coupés, car chaque étiquette est ramenée dans la zone visible du
	## campus (sous l'en-tête et la bande d'état). Les positions viennent de la
	## caméra (vue3d.etiquettes_ecran) ; le texte, de l'état reçu : effectif,
	## porteurs, et le sens le plus fréquent du groupe (« indéterminé » à égalité).
	var zone := _rect_campus_libre().grow(-4.0)
	if not vue3d.visible:
		rects_etiquettes = []
		return
	var poses := []   # étiquettes déjà posées : une nouvelle ne les recouvre jamais
	rects_etiquettes = poses
	var liste: Array = vue3d.etiquettes_ecran()
	liste.sort_custom(func(a, b): return a["pos"].y < b["pos"].y)
	for e in liste:
		var g: String = e["groupe"]
		var b := rep.batiment(g)
		var nom := _groupe(g)
		var compte := "%d/%d portent" % [int(b["porteurs"]), int(b["effectif"])]
		var sens := _texte_plus_frequent(b["sens"])
		var ligne2 := compte + " · " + str(sens["texte"])
		var l := maxf(_largeur(nom, 15, true), _largeur(ligne2, 12) + 16.0) + 20.0
		var r := Rect2(e["pos"] - Vector2(l / 2.0, 44.0), Vector2(l, 42.0))
		r.position = r.position.clamp(zone.position, zone.end - r.size)
		r = _sans_chevauchement(r, poses, zone)
		poses.append(r)
		var choisi: bool = g == selection_batiment
		draw_rect(r, Color(Charte.ETIQUETTE, 0.84))
		draw_rect(r, Color.WHITE if choisi else Color(1, 1, 1, 0.18), false, 2.0 if choisi else 1.0)
		_txt(r.position + Vector2((l - _largeur(nom, 15, true)) / 2.0, 18), nom, 15, Color.WHITE, true)
		var x2 := r.position.x + (l - _largeur(ligne2, 12) - 16.0) / 2.0
		_txt(Vector2(x2, r.position.y + 35), compte + " · ", 12, Charte.SUR_SOMBRE_DOUX)
		var xs := x2 + _largeur(compte + " · ", 12)
		if sens["cle"] != "":
			_forme_sens(Vector2(xs + 5, r.position.y + 31), sens["cle"], 5.0)
		_txt(Vector2(xs + 14, r.position.y + 35), str(sens["texte"]), 12, Color.WHITE, sens["cle"] != "")
	for e in vue3d.noms_ecran():
		var t := _prenom(str(e["nom"]))
		var l := _largeur(t, 13, true) + 14.0
		var r := Rect2(e["pos"] - Vector2(l / 2.0, 22.0), Vector2(l, 20.0))
		r.position = r.position.clamp(zone.position, zone.end - r.size)
		draw_rect(r, Color(Charte.ETIQUETTE, 0.86))
		_txt(r.position + Vector2(7, 15), t, 13, Color.WHITE, true)


func _sans_chevauchement(r: Rect2, poses: Array, zone: Rect2) -> Rect2:
	## Décale une étiquette verticalement (vers le bas d'abord, la plus proche
	## de son ancre) tant qu'elle recouvre une étiquette déjà posée.
	for _essai in 8:
		var gene = null
		for q in poses:
			if (q as Rect2).grow(2.0).intersects(r):
				gene = q
				break
		if gene == null:
			return r
		var dessous := r
		dessous.position.y = (gene as Rect2).end.y + 3.0
		var dessus := r
		dessus.position.y = (gene as Rect2).position.y - r.size.y - 3.0
		r = dessous if dessous.end.y <= zone.end.y else dessus
		r.position = r.position.clamp(zone.position, zone.end - r.size)
	return r


func _bouton(r: Rect2, texte: String, actif := false) -> void:
	var dedans := r.has_point(get_global_mouse_position())
	draw_rect(r, ENCRE if actif else Color(1, 1, 1, 1.0 if dedans else 0.92))
	draw_rect(r, ENCRE if dedans or actif else TRAIT.darkened(0.15), false, 1.0)
	_txt(r.position + Vector2((r.size.x - _largeur(texte, 13)) / 2.0, r.size.y / 2.0 + 5), texte, 13,
		Color.WHITE if actif else ENCRE)


func _boutons_en_tete(droite: float) -> float:
	## Les bascules de la scène, à droite du bandeau. Rend le x de leur bord gauche.
	boutons_entete.clear()
	var liste := [["vue", "plan 2D (V)" if en_3d else "vue 3D (V)", false],
		["panneau", "panneau (T)", not panneau_replie]]
	if en_3d and not secours:
		liste.insert(0, ["decor", "décor (X)", vue3d.decor_visible])
		liste.append(["plein", "plein écran (P)", _plein()])
	var x := droite
	for i in range(liste.size() - 1, -1, -1):
		var b: Array = liste[i]
		var l := _largeur(b[1], 13) + 22.0
		x -= l
		var r := Rect2(x, 16, l, 30)
		boutons_entete[b[0]] = r
		_bouton(r, b[1], b[2])
		x -= 8.0
	return x


func _texte_jour() -> String:
	var ind: Dictionary = etat.get("indicateurs", {})
	if ind.is_empty():
		return "en attente"
	var t := int(ind.get("t_sim", 0))
	if t % JOUR == 0:
		return "Jour %d / %d" % [t / JOUR, _jours()]
	return "Jour %d / %d · %s" % [t / JOUR + 1, _jours(), str(ind.get("t_sim_lisible", "")).substr(4)]


func _texte_effectif() -> String:
	## Qui est simulé, d'après l'état : rien n'est compté ailleurs.
	var agents: Array = etat.get("agents", [])
	if agents.is_empty():
		return "aucun étudiant reçu"
	var regles := 0
	for a in agents:
		if str(a.get("moteur", "")) == "regles":
			regles += 1
	var t := "%d étudiants" % agents.size()
	if regles > 0 and regles < agents.size():
		t += " (%d LLM, %d à règles)" % [agents.size() - regles, regles]
	elif regles == agents.size():
		t += " (à règles)"
	return t + " · modèle %s%s" % [str(etat.get("modele_social", "v1")),
		", cloisonné" if etat.get("cloisonne", false) else ""]


func _statut_simulation() -> Dictionary:
	## Ce que la scène sait du run : rejeu, terminé (bilan reçu), en cours, ou rien.
	if etat.is_empty() or etat.get("indicateurs", {}).is_empty():
		return {"texte": "en attente d'un run", "couleur": DOUX}
	if etat.has("rejeu"):
		var pause: bool = etat["rejeu"].get("pause", false)
		return {"texte": "rejeu en pause" if pause else "rejeu en lecture",
			"couleur": DOUX if pause else VERT}
	var em = etat.get("indicateurs", {}).get("emergence")
	if bilan_recu or (em is Dictionary and em.get("final") != null):
		return {"texte": "run terminé (bilan reçu)", "couleur": ENCRE}
	if connecte:
		return {"texte": "simulation en cours", "couleur": VERT}
	return {"texte": "dernier état reçu", "couleur": ALERTE}


func _point_etat(pos: Vector2, texte: String, couleur: Color, taille := 14) -> float:
	draw_circle(pos + Vector2(5, -taille * 0.36), 5.0, couleur)
	_txt(pos + Vector2(15, 0), texte, taille, couleur if couleur != DOUX else DOUX, true)
	return 15.0 + _largeur(texte, taille, true)


func _entete() -> void:
	## Quatre colonnes : le nom ; le jour et le statut du run ; les indicateurs B2
	## (adoption, accord exprimé, ΔA) ; le sens le plus fréquent. Bascules à droite.
	## Chaque colonne prend la largeur de son texte ; ce qui ne tient pas est
	## raccourci avec « … », jamais coupé par un autre bloc.
	draw_rect(Rect2(0, 0, LARGEUR, HAUT_BANDEAU), Color(1, 1, 1, 0.97))
	_txt(Vector2(16, 33), "Éphémère", 26, ENCRE, true)
	_txt(Vector2(16, 54), "campus de Tessaline", 13, DOUX)
	var droite := _boutons_en_tete(LARGEUR - 14.0)
	var x := 162.0
	var jour := _texte_jour()
	_txt(Vector2(x, 31), jour, 20, ENCRE, true)
	var st := _statut_simulation()
	var l2 := _point_etat(Vector2(x, 53), st["texte"], st["couleur"], 13)
	x += maxf(_largeur(jour, 20, true), l2) + 26.0
	var ind: Dictionary = etat.get("indicateurs", {})
	if ind.is_empty():
		return
	# B2 : trois grandeurs distinctes, chacune sous son nom et son périmètre.
	var textes := _textes_indicateurs(ind)
	var sens := _texte_plus_frequent(ind.get("repartition_sens", {}))
	var l_sens := maxf(_largeur("sens le plus fréquent", 12), _largeur(sens["texte"], 15, true) + 16.0)
	var fin_ind := droite - 18.0 - (l_sens + 18.0)
	if fin_ind - x < 300.0:
		fin_ind = droite - 10.0   # fenêtre étroite : le sens reste dans la bande d'état
		l_sens = 0.0
	_txt(Vector2(x, 30), _tronquer(textes["adoption"], 18, fin_ind - x), 18, ENCRE, true)
	var xa := x + _largeur(textes["adoption"], 18, true) + 16.0
	if xa < fin_ind - 40.0:
		_txt(Vector2(xa, 30), _tronquer(textes["accord"], 15, fin_ind - xa), 15, ENCRE, true)
	_txt(Vector2(x, 53), _tronquer(textes["delta"], 13, fin_ind - x), 13,
		ALERTE if textes["statut"] == "non_calculable" else DOUX)
	if l_sens > 0.0:
		var xs := droite - 18.0 - l_sens
		draw_line(Vector2(xs - 12, 14), Vector2(xs - 12, 50), TRAIT, 1.0)
		_txt(Vector2(xs, 28), "sens le plus fréquent", 12, DOUX)
		draw_circle(Vector2(xs + 6, 47), 6.0, COULEURS.get(sens["cle"], DOUX))
		_txt(Vector2(xs + 16, 52), sens["texte"], 15, ENCRE, true)


func _texte_plus_frequent(compte: Dictionary) -> Dictionary:
	## Le sens le plus fréquent d'un comptage {sens: effectif}, « aucun sens » compris
	## (même périmètre que l'indicateur du pont). Égalité en tête ou aucun effectif :
	## « indéterminé », jamais un choix arbitraire. Fonction pure.
	var cle := _plus_frequent(compte)
	if cle == "":
		return {"cle": "", "texte": "indéterminé"}
	var total := 0
	for k in compte:
		total += int(compte[k])
	return {"cle": cle, "texte": "%s · %d %%" % [LIBELLES.get(cle, cle),
		roundi(100.0 * int(compte[cle]) / maxf(1.0, total))]}


func _plus_frequent(compte: Dictionary) -> String:
	var meilleur := ""
	var n_max := 0
	var egalite := false
	for k in compte:
		var n := int(compte[k])
		if n > n_max:
			meilleur = k
			n_max = n
			egalite = false
		elif n == n_max and n > 0:
			egalite = true
	return "" if egalite or n_max == 0 else meilleur


# ------------------------------------------------------------ bande d'état


func _libelle_moteur(moteur: String) -> String:
	## « à règles », ou le modèle LLM que l'en-tête du run associe à ce moteur,
	## réduit à sa taille (« LLM 7B ») ; le nom du moteur si l'en-tête ne dit rien.
	if moteur == "regles":
		return "à règles"
	var modele = etat.get("execution", {}).get("modeles", {}).get(moteur)
	if modele == null:
		return moteur.replace("_", " ") + " (modèle N/D)"
	var re := RegEx.new()
	re.compile("(\\d+(?:\\.\\d+)?)\\s*b\\b")
	var m := re.search(str(modele).to_lower())
	return "LLM %sB" % m.get_string(1) if m else "LLM " + str(modele)


func _modele_de(moteur: String) -> String:
	var modele = etat.get("execution", {}).get("modeles", {}).get(moteur)
	return "" if modele == null else str(modele)


func _duree(secondes) -> String:
	if secondes == null:
		return "N/D"
	var s := int(round(float(secondes)))
	if s < 60:
		return "%d s" % s
	if s < 3600:
		return "%d min %02d s" % [s / 60, s % 60]
	return "%d h %02d min" % [s / 3600, (s % 3600) / 60]


func _virgule(x: float, decimales := 1) -> String:
	return (("%." + str(decimales) + "f") % x).replace(".", ",")


func _segments_etat() -> Array:
	## La bande d'état, en deux lignes de segments [libellé, valeur, clé]. Fonction
	## pure : tout vient de l'état reçu ; ce qui n'y est pas s'écrit « N/D ».
	var ex: Dictionary = etat.get("execution", {}) if etat.get("execution") is Dictionary else {}
	var ind: Dictionary = etat.get("indicateurs", {})
	var agents: Array = etat.get("agents", [])
	# Ligne 1 : qui est simulé, comment, et les deux horloges.
	var par_moteur := {}
	var ordre := []
	for a in agents:
		var m := str(a.get("moteur", "?"))
		if not par_moteur.has(m):
			ordre.append(m)
		par_moteur[m] = int(par_moteur.get(m, 0)) + 1
	ordre.sort_custom(func(a, b): return ("~" if a == "regles" else a) < ("~" if b == "regles" else b))
	var moteurs := []
	for m in ordre:
		moteurs.append("%d %s" % [par_moteur[m], _libelle_moteur(m)])
	var effectif := "%d étudiants" % agents.size() if not agents.is_empty() else "aucun étudiant reçu"
	if not moteurs.is_empty():
		effectif += " : " + " · ".join(PackedStringArray(moteurs))
	effectif += " · modèle %s%s" % [str(etat.get("modele_social", "v1")),
		", cloisonné" if etat.get("cloisonne", false) else ""]
	var mode = ex.get("mode")
	var pont := "connecté" if connecte else "absent"
	if not ind.is_empty():
		pont += " · %d reçus" % int(ind.get("evenements_vus", 0))
		var rejetes := int(ind.get("evenements_rejetes", 0))
		if rejetes > 0:
			pont += " · %d rejeté%s" % [rejetes, "s" if rejetes > 1 else ""]
	var ligne1 := [["", effectif, "effectif"],
		["mode", str(mode) if mode != null else "N/D", "mode"],
		["horloge simulée", str(ind.get("t_sim_lisible", "N/D")) if not ind.is_empty() else "N/D", "simule"],
		["temps réel du run", _duree(ex.get("duree_reelle_s")), "reel"],
		["pont", pont, "pont"]]
	# Ligne 2 : appels, latences, incidents.
	var bilan = ex.get("bilan")
	var appels := "N/D avant le bilan"
	var latence := "N/D avant le bilan"
	if bilan is Dictionary:
		var tailles := []
		var lat := []
		for k in (bilan.get("par_taille", {}) as Dictionary):
			var t: Dictionary = bilan["par_taille"][k]
			var nom := _libelle_moteur(k).replace("LLM ", "")
			tailles.append("%s %s" % [nom, str(t.get("appels", "?"))])
			if t.get("latence_moy_s") != null:
				lat.append("%s %s s (max %s)" % [nom, _virgule(float(t["latence_moy_s"])),
					_virgule(float(t.get("latence_max_s", 0.0)))])
		appels = str(bilan.get("appels", "N/D")) + (" (%s)" % ", ".join(PackedStringArray(tailles)) if not tailles.is_empty() else "")
		latence = "moy. " + " · ".join(PackedStringArray(lat)) if not lat.is_empty() else "N/D"
	var dec: Dictionary = ex.get("decisions", {})
	if not (bilan is Dictionary) and not dec.is_empty():
		appels += " · %d décisions LLM reçues" % int(dec.get("llm", 0))
	var delai = ind.get("delai_traitement_ms")
	var traite = ex.get("traitement_pont_ms")
	var pont_ms := "N/D (rejeu ou aucun horodatage)"
	if delai is Dictionary:
		pont_ms = "émission → pont médian %s ms" % _virgule(float(delai.get("median", 0.0)), 0)
		if traite is Dictionary:
			pont_ms += ", traitement %s ms" % _virgule(float(traite.get("median", 0.0)))
	var incidents: Dictionary = ind.get("incidents", {})
	var n_inc := 0
	var natures := []
	for k in incidents:
		n_inc += int(incidents[k])
		natures.append("%s %d" % [str(k).replace("_", " "), int(incidents[k])])
	var inc := str(n_inc) + (" : " + " · ".join(PackedStringArray(natures)) if n_inc > 0 else "")
	var ligne2 := [["appels LLM", appels, "appels"], ["latence LLM", latence, "latence"],
		["délais", pont_ms, "delais"], ["incidents", inc, "incidents"]]
	return [ligne1, ligne2]


func _bande_etat() -> void:
	## Toujours visible, plein écran compris : mode, horloges, appels LLM,
	## incidents, latences. Fond sombre, texte clair ; « N/D » si le flux ne dit rien.
	var y0 := HAUT_BANDEAU
	draw_rect(Rect2(0, y0, LARGEUR, HAUT_ETAT), Charte.ETIQUETTE)
	rect_incidents = Rect2()
	var lignes := _segments_etat()
	for i in lignes.size():
		var x := 16.0
		var y := y0 + 15.0 + i * 17.0
		var segs: Array = lignes[i]
		for j in segs.size():
			var seg: Array = segs[j]
			var reste := LARGEUR - 16.0 - x
			if reste < 60.0:
				break
			var debut := x
			if seg[0] != "":
				var lib := str(seg[0]) + " "
				_txt(Vector2(x, y), lib, 12, Charte.SUR_SOMBRE_DOUX)
				x += _largeur(lib, 12)
			var dernier: bool = j == segs.size() - 1
			var valeur := _tronquer(str(seg[1]), 12, (LARGEUR - 16.0 - x) if dernier else minf(LARGEUR - 16.0 - x, 420.0))
			var c: Color = Charte.SUR_SOMBRE
			if str(seg[1]).begins_with("N/D"):
				c = Charte.ND
			if (seg[2] == "incidents" and not str(seg[1]).begins_with("0")) \
					or (seg[2] == "pont" and not connecte):
				c = ALERTE.lightened(0.35)
			_txt(Vector2(x, y), valeur, 12, c, true)
			x += _largeur(valeur, 12, true)
			if seg[2] == "incidents":
				rect_incidents = Rect2(debut - 4, y - 13, x - debut + 8, 17)
				if not str(seg[1]).begins_with("0"):
					draw_line(Vector2(debut, y + 2), Vector2(x, y + 2), Color(c, 0.6), 1.0)
			x += 10.0
			if not dernier:
				draw_circle(Vector2(x - 1, y - 4), 1.6, DOUX)
				x += 10.0


func _toast(zone: Rect2) -> void:
	## Le bandeau : accusé du pont, article injecté, bascule. En haut du campus,
	## sur fond franc, assez grand pour un vidéoprojecteur.
	if float(bandeau["reste"]) <= 0.0 or str(bandeau["texte"]) == "":
		return
	var a := clampf(float(bandeau["reste"]), 0.0, 1.0)
	var texte := _tronquer(str(bandeau["texte"]), 15, zone.size.x - 60.0)
	var l := _largeur(texte, 15, true) + 28.0
	var r := Rect2(zone.position.x + (zone.size.x - l) / 2.0, zone.position.y + 10.0, l, 34)
	var c: Color = bandeau["couleur"]
	draw_rect(r, Color(c, 0.92 * a))
	_txt(r.position + Vector2(14, 23), texte, 15, Color(1, 1, 1, a), true)


func _etat_tendances(x: float, y: float, l: float) -> float:
	## Ce que le ruban veut dire, maintenant, pour tout le campus : une barre
	## empilée de l'état reçu (indicateurs). Ce n'est pas l'indicateur
	## d'émergence (accord exprimé des agents LLM), donné dans le bandeau.
	_txt(Vector2(x, y), "État des tendances", 16, ENCRE, true)
	y += 10.0
	var ind: Dictionary = etat.get("indicateurs", {})
	var repartition: Dictionary = ind.get("repartition_sens", {})
	var total := 0
	for cle in repartition:
		total += int(repartition[cle])
	if total == 0:
		return _bloc(x, y + 16.0, l, "aucun état reçu pour l'instant.", 9999.0, 1, DOUX, 13)
	var curseur := x
	for cle in ORDRE_SENS:
		var n := int(repartition.get(cle, 0))
		if n == 0:
			continue
		var large: float = l * float(n) / float(total)
		draw_rect(Rect2(curseur, y, large, 22), COULEURS.get(cle, DOUX))
		var etiquette := str(n)
		if large > _largeur(etiquette, 13, true) + 8:
			_txt(Vector2(curseur + 5, y + 16), etiquette, 13, Color(1, 1, 1, 0.97), true)
		curseur += large
	y += 40.0
	var textes := _textes_indicateurs(ind)
	y = _bloc(x, y, l, "répartition sur tout le campus ; " + textes["plus_frequent"], 9999.0, 2, DOUX, 13)
	if textes["perimetre"] != "":
		y = _bloc(x, y, l, textes["perimetre"], 9999.0, 1, DOUX, 13)
	var run := str(etat.get("run", ""))
	if run != "" and run != "<null>":
		y = _bloc(x, y, l, "run " + run, 9999.0, 1, DOUX, 13)
	return y


func _cles_etat() -> Array:
	## Les états d'un étudiant, tels que chaque rendu les dessine.
	if not en_3d:
		return [["plein", "porte le ruban"], ["vide", "ne le porte pas"],
			["retire", "l'a retiré"], ["alerte", "réponse inexploitable"]]
	if secours:
		return [["plein", "corps franc + anneau : porte"], ["pale", "pâle : ne porte pas"]]
	return [["disque", "disque + repère : porte"], ["neutre", "terne : ne porte pas"],
		["retire", "anneau gris : l'a retiré"], ["alerte", "cercle rouge : invalide"],
		["echange", "trait : message privé reçu"]]


func _symbole(c: Vector2, forme: String, couleur: Color, r := 6.0) -> void:
	match forme:
		"plein", "disque":
			draw_circle(c, r, couleur)
		"vide":
			draw_circle(c, r, Color.WHITE)
			draw_arc(c, r, 0, TAU, 20, couleur, 1.8)
		"neutre", "pale":
			draw_circle(c, r, Charte.NEUTRE)
		"retire":
			draw_arc(c, r, 0, TAU, 20, RETIRE, 2.5)
		"alerte":
			draw_arc(c, r, 0, TAU, 20, ALERTE, 2.0)
		"echange":
			draw_line(c - Vector2(r, -r * 0.4), c + Vector2(r, -r * 0.4), Charte.SANS_SENS, 2.5)


func _legende_panneau(x: float, y: float, l: float) -> float:
	## La clé de lecture (exigence D1), en deux blocs : ce que le ruban veut dire
	## (couleur ET forme), puis l'état de l'étudiant. Un clic sur le titre la replie.
	var titre := "Légende %s" % ("▸" if legende_repliee else "▾")
	_txt(Vector2(x, y), titre, 16, ENCRE, true)
	rect_legende_titre = Rect2(x - 4, y - 18, _largeur(titre, 16, true) + 8, 24)
	if legende_repliee:
		return y + 10.0
	_txt(Vector2(x + _largeur(titre, 16, true) + 12, y), "le ruban veut dire", 12, DOUX)
	y += 22.0
	var demi := l / 2.0
	for i in ORDRE_SENS.size():
		var cle: String = ORDRE_SENS[i]
		var p := Vector2(x + (i % 2) * demi, y + (i / 2) * 20.0)
		_forme_sens(p + Vector2(6, -5), cle, 6.0)
		_txt(p + Vector2(18, 0), LIBELLES[cle], 13, ENCRE)
	y += 3 * 20.0
	draw_line(Vector2(x, y - 8), Vector2(x + l, y - 8), Color(TRAIT, 0.8), 1.0)
	_txt(Vector2(x, y + 6), "état", 12, DOUX)
	y += 22.0
	var cles := _cles_etat()
	for i in cles.size():
		var p := Vector2(x + (i % 2) * demi, y + (i / 2) * 20.0)
		_symbole(p + Vector2(6, -5), cles[i][0], DOUX)
		_txt(p + Vector2(18, 0), _tronquer(cles[i][1], 13, demi - 22.0), 13, DOUX)
	y += ceili(cles.size() / 2.0) * 20.0
	if not etat.get("liens", []).is_empty():
		_txt(Vector2(x, y), "traits : %s (L)" % ("réseau" if voir_reseau else "regards du jour"), 13, DOUX)
		y += 18.0
	return y


func _legende_compacte(bas_gauche: Vector2, grande: bool) -> void:
	## La légende posée sur le campus (panneau replié, plein écran), en deux blocs :
	## ce que le ruban veut dire (couleur et forme), puis l'état de l'étudiant.
	## Un clic sur son titre la replie.
	var t := 14 if grande else 13
	var pas := 20.0 if grande else 18.0
	var titre := "Légende %s" % ("▸" if legende_repliee else "▾")
	if legende_repliee:
		var rr := Rect2(bas_gauche - Vector2(0, 30), Vector2(_largeur(titre, t, true) + 20.0, 30))
		draw_rect(rr, Color(1, 1, 1, 0.92))
		draw_rect(rr, TRAIT, false, 1.0)
		_txt(rr.position + Vector2(10, 20), titre, t, ENCRE, true)
		rect_legende = rr
		rect_legende_titre = rr
		return
	var cles := _cles_etat()
	var col := 0.0
	for cle in ORDRE_SENS:
		col = maxf(col, _largeur(LIBELLES[cle], t))
	col += 30.0
	var col_etat := 0.0
	for c in cles:
		col_etat = maxf(col_etat, _largeur(c[1], t))
	col_etat += 30.0
	var l := 2.0 * col + 24.0 + col_etat + 20.0
	var h := 30.0 + 3.0 * pas + 8.0
	h = maxf(h, 30.0 + cles.size() * pas + 8.0)
	var r := Rect2(bas_gauche - Vector2(0, h), Vector2(l, h))
	rect_legende = r
	draw_rect(r, Color(1, 1, 1, 0.92))
	draw_rect(r, TRAIT, false, 1.0)
	_txt(r.position + Vector2(10, 21), titre, t, ENCRE, true)
	rect_legende_titre = Rect2(r.position, Vector2(_largeur(titre, t, true) + 20.0, 28))
	_txt(r.position + Vector2(10 + _largeur(titre, t, true) + 14, 21), "le ruban veut dire", t - 1, DOUX)
	for i in ORDRE_SENS.size():
		var p := r.position + Vector2(10 + (i % 2) * col, 26 + pas + (i / 2) * pas)
		_forme_sens(p + Vector2(6, -5), ORDRE_SENS[i], 6.5)
		_txt(p + Vector2(18, 0), LIBELLES[ORDRE_SENS[i]], t, ENCRE)
	var xe := r.position.x + 2.0 * col + 18.0
	draw_line(Vector2(xe - 8, r.position.y + 30), Vector2(xe - 8, r.end.y - 8), TRAIT, 1.0)
	_txt(Vector2(xe, r.position.y + 21), "état", t - 1, DOUX)
	for i in cles.size():
		var p := Vector2(xe, r.position.y + 26 + pas + i * pas)
		_symbole(p + Vector2(6, -5), cles[i][0], DOUX)
		_txt(p + Vector2(18, 0), cles[i][1], t, DOUX)


func _fiche_compacte(coin: Vector2) -> void:
	## Panneau replié : l'essentiel de l'étudiant sélectionné (T rouvre la fiche).
	var a := _agent(selection)
	if a.is_empty():
		return
	var cat: String = a.get("categorie", "aucun_sens")
	var porte: bool = a.get("porte", false)
	var id := _identite_agent(a)
	var lignes := [id["moteur"], id["etat"]]
	if a.get("abandon") != null and not porte:
		lignes.append("a retiré le ruban (%s)" % str(a["abandon"]).substr(0, 9))
	lignes.append("T : panneau, pour sa mémoire et sa décision")
	var r := Rect2(coin, Vector2(304, 62 + 18 * lignes.size()))
	rect_fiche_compacte = r
	draw_rect(r, Color(1, 1, 1, 0.94))
	draw_rect(r, ENCRE, false, 1.0)
	var prenom := _prenom(str(a.get("nom", "")))
	_txt(r.position + Vector2(12, 24), prenom, 17, ENCRE, true)
	_txt(r.position + Vector2(20 + _largeur(prenom, 17, true), 24),
		PROFILS.get(a.get("profil", ""), str(a.get("profil", ""))), 13, DOUX)
	_txt(r.position + Vector2(12, 46), ("porte le ruban" if porte else "ne le porte pas")
		+ " · " + LIBELLES.get(cat, cat), 15, COULEURS.get(cat, ENCRE) if porte else ENCRE, true)
	for i in lignes.size():
		_txt(r.position + Vector2(12, 66 + 18 * i), _tronquer(lignes[i], 13, 280.0), 13, DOUX)


# ------------------------------------------------------------------ plan


func _ponts_par_paire() -> Dictionary:
	## "groupe_a|groupe_b" -> nombre de ponts du réseau entre les deux groupes.
	var groupe := {}
	for a in etat.get("agents", []):
		groupe[a["id"]] = a.get("groupe", "?")
	var ponts := {}
	for l in etat.get("liens", []):
		if l["type"] != "faible" or not (groupe.has(l["a"]) and groupe.has(l["b"])):
			continue
		var paire := [groupe[l["a"]], groupe[l["b"]]]
		paire.sort()
		var cle := "%s|%s" % paire
		ponts[cle] = int(ponts.get(cle, 0)) + 1
	return ponts


func _voisins_sur_plan(g1: String, g2: String) -> bool:
	var d: Vector2i = (cases[g1] as Vector2i) - (cases[g2] as Vector2i)
	return absi(d.x) + absi(d.y) == 1


func _arc(a: Vector2, b: Vector2) -> PackedVector2Array:
	## Un arc entre deux bâtiments éloignés, bombé vers l'extérieur du plan.
	var milieu := a.lerp(b, 0.5)
	var normale := Vector2(-(b - a).y, (b - a).x).normalized()
	var dehors := milieu - _zone_groupes().get_center()
	if normale.dot(dehors) < 0.0 or (absf(normale.dot(dehors)) < 1.0 and normale.y > 0.0):
		normale = -normale
	var controle := milieu + normale * minf(a.distance_to(b) * 0.3, 90.0)
	var points := PackedVector2Array()
	for i in 25:
		var t := i / 24.0
		points.append(a.lerp(controle, t).lerp(controle.lerp(b, t), t))
	return points


func _chemins(au_dessus: bool) -> void:
	## Un chemin par paire de groupes reliée par des ponts, d'autant plus épais
	## qu'il y a de ponts. Entre bâtiments voisins, un chemin droit sous les
	## bâtiments ; entre bâtiments éloignés, un arc tracé par-dessus le plan,
	## pour que son étiquette ne passe sous aucun bâtiment. Cloisonné : rien.
	var ponts := _ponts_par_paire()
	var places := []
	for cle in ponts:
		var g: PackedStringArray = (cle as String).split("|")
		if not (zones.has(g[0]) and zones.has(g[1])):
			continue
		var droit := _voisins_sur_plan(g[0], g[1])
		if droit == au_dessus:
			continue
		var a: Vector2 = (zones[g[0]] as Rect2).get_center()
		var b: Vector2 = (zones[g[1]] as Rect2).get_center()
		var n := int(ponts[cle])
		var lieu: Vector2
		if droit:
			draw_line(a, b, CHEMIN, clampf(2.0 + 1.5 * n, 3.0, 8.0), true)
			# Le milieu d'un chemin droit tombe entre les deux bâtiments.
			var bord_a := (zones[g[0]] as Rect2)
			var bord_b := (zones[g[1]] as Rect2)
			lieu = (bord_a.get_center().lerp(bord_b.get_center(), 0.5))
		else:
			var points := _arc(a, b)
			draw_polyline(points, Color(CHEMIN.darkened(0.2), 0.75), clampf(1.0 + 0.6 * n, 1.5, 4.0), true)
			lieu = points[12]
		for deja in places:
			if (deja as Vector2).distance_to(lieu) < 18.0:
				lieu.y += 18.0
		places.append(lieu)
		_pastille(lieu, "%d pont%s" % [n, "s" if n > 1 else ""])


func _batiment(nom: String) -> void:
	## Un bâtiment en léger relief : ombre au sol, façade, toit et flanc.
	var z: Rect2 = zones[nom]
	var d := PROFONDEUR
	var hg := z.position
	var hd := Vector2(z.end.x, z.position.y)
	var bd := z.end
	var bg := Vector2(z.position.x, z.end.y)
	draw_colored_polygon(PackedVector2Array([bg + Vector2(6, 0), bd + Vector2(6, 0),
		bd + Vector2(14, 8), bg + Vector2(14, 8)]), Color(0, 0, 0, 0.06))
	draw_colored_polygon(PackedVector2Array([hg, hd, hd + d, hg + d]), TRAIT.darkened(0.04))
	draw_colored_polygon(PackedVector2Array([hd, bd, bd + d, hd + d]), TRAIT.darkened(0.16))
	draw_rect(z, Color(1, 1, 1, 0.97))
	draw_rect(Rect2(z.position, Vector2(z.size.x, 28)), Color(TRAIT, 0.6))
	draw_rect(z, TRAIT.darkened(0.12), false, 1.2)
	var porteurs := 0
	var total := 0
	for a in etat.get("agents", []):
		if a.get("groupe", "") == nom:
			total += 1
			if a.get("porte", false):
				porteurs += 1
	_txt(z.position + Vector2(10, 20), _groupe(nom), 15, ENCRE, true)
	var compte := "%d/%d portent" % [porteurs, total]
	_txt(z.position + Vector2(z.size.x - 10 - _largeur(compte, 13), 20), compte, 13, DOUX)


func _groupes() -> void:
	if zones.is_empty():
		return
	var zg := _zone_groupes()
	draw_rect(Rect2(zg.position - Vector2(10, 22), zg.size + Vector2(20 + PROFONDEUR.x, 30)), SOL)
	_chemins(false)
	for nom in ordre_groupes:
		_batiment(nom)
	_chemins(true)
	if voir_reseau:
		_reseau()
	else:
		_regards()
	_messages()
	for a in etat.get("agents", []):
		_etudiant(a)


func _reseau() -> void:
	## Liens forts dans le groupe en trait plein, ponts faibles en pointillé.
	## Avec un étudiant sélectionné, seuls ses liens restent nets : on voit
	## qui il observe et à qui il peut écrire.
	for l in etat.get("liens", []):
		var a: String = l["a"]
		var b: String = l["b"]
		if not (positions.has(a) and positions.has(b)):
			continue
		var fort: bool = l["type"] == "fort"
		var a_lui := selection != "" and (a == selection or b == selection)
		var couleur := Color(0.39, 0.38, 0.48, 0.30 if fort else 0.16)
		if selection != "" and not a_lui:
			couleur.a *= 0.35
		elif a_lui:
			couleur = Color(ENCRE, 0.8 if fort else 0.55)
		var largeur := (2.0 if a_lui else 1.2) if fort else (1.5 if a_lui else 1.0)
		if fort:
			draw_line(positions[a], positions[b], couleur, largeur, true)
		else:
			draw_dashed_line(positions[a], positions[b], couleur, largeur, 6.0)


func _regards() -> void:
	## Qui a vu qui aujourd'hui (perception.v2). Un regard vers quelqu'un qui
	## porte le ruban prend la couleur de son sens ; vers quelqu'un qui ne le
	## porte pas, il reste gris et discret. Le jour nouveau apparaît en fondu.
	var categorie := {}
	for a in etat.get("agents", []):
		categorie[a["id"]] = a.get("categorie", "aucun_sens")
	var fondu := clampf(regards_age / 0.6, 0.0, 1.0)
	for r in etat.get("regards", []):
		var voit: String = r[0]
		var qui: String = r[1]
		if not (positions.has(voit) and positions.has(qui)):
			continue
		var porte: bool = r[3]
		var c: Color = COULEURS.get(categorie.get(qui, ""), DOUX) if porte else DOUX
		var alpha := 0.32 if porte else 0.12
		var largeur := 1.2
		if selection != "":
			if voit == selection:
				alpha = 0.9
				largeur = 2.0
			else:
				alpha *= 0.3
		var de: Vector2 = positions[voit]
		var vers: Vector2 = positions[qui]
		draw_line(de, vers, Color(c, alpha * fondu), largeur, true)
		draw_circle(de.lerp(vers, 0.85), 2.5 if largeur > 1.5 else 1.8, Color(c, alpha * fondu))


func _messages() -> void:
	for v in vols:
		if not (positions.has(v["de"]) and positions.has(v["vers"])):
			continue
		var de: Vector2 = positions[v["de"]]
		var vers: Vector2 = positions[v["vers"]]
		var avance := 1.0 - float(v["reste"]) / DUREE_VOL
		var c: Color = v["couleur"]
		draw_line(de, de.lerp(vers, avance), Color(c, 0.5), 2.0, true)
		draw_circle(de.lerp(vers, avance), 5.0, c)
	for o in ondes:
		var avance := 1.0 - float(o["reste"]) / DUREE_ONDE
		var c: Color = o["couleur"]
		draw_arc(o["centre"], 14.0 + avance * 70.0, 0, TAU, 40,
			Color(c, 0.7 * (1.0 - avance)), 2.5)


func _etudiant(a: Dictionary) -> void:
	var id: String = a["id"]
	if not positions.has(id):
		return
	var centre: Vector2 = positions[id]
	var r: float = rayons[id]
	var cat: String = a.get("categorie", "aucun_sens")
	var couleur: Color = COULEURS.get(cat, DOUX)
	var estompe: bool = selection != "" and id != selection and not voisins.get(selection, {}).has(id)
	if eclats.has(id):
		var e: float = eclats[id] / DUREE_ECLAT
		draw_circle(centre, r + 4 + 10 * e, Color(couleur, 0.35 * e))
	if estompe:
		couleur = couleur.lerp(FOND, 0.55)
	draw_circle(centre + Vector2(2, 3), r, Color(0, 0, 0, 0.07))   # ombre
	if a.get("porte", false):
		draw_circle(centre, r, couleur)
		# Le ruban : un arc autour du poignet, de la couleur du sens.
		draw_arc(centre, r + 4, 0.6, 2.54, 24, couleur.darkened(0.25), 3.0)
	else:
		draw_circle(centre, r, Color(1, 1, 1, 1))
		draw_arc(centre, r, 0, TAU, 28, couleur, 2.0)
	if a.get("abandon") != null and not a.get("porte", false):
		# A retiré le ruban qu'il portait (état reçu du pont) : anneau gris en tirets.
		for k in 10:
			draw_arc(centre, r + 4, k * TAU / 10.0, k * TAU / 10.0 + TAU / 20.0, 6,
				RETIRE.lerp(FOND, 0.5) if estompe else RETIRE, 2.5)
	if not a.get("valide", true):
		# Agent dont la dernière réponse était inexploitable (exigence A4).
		draw_arc(centre, r + 8, 0, TAU, 28, ALERTE, 1.5)
	if id == selection:
		draw_arc(centre, r + 11, 0, TAU, 32, ENCRE, 2.0)
	var lettres: String = etiquettes.get(id, "?")
	var taille := int(clampf(r * 0.62, 10, 14))
	var encre: Color = Color(1, 1, 1) if a.get("porte", false) else ENCRE
	if estompe:
		encre = encre.lerp(FOND, 0.5)
	if r >= 9.0:
		_txt(centre + Vector2(-_largeur(lettres, taille, true) / 2.0, taille * 0.36), lettres,
			taille, encre, true)
	if noms_sous:
		var prenom := _prenom(str(a.get("nom", "")))
		_txt(centre + Vector2(-_largeur(prenom, 13) / 2.0, r + 17), prenom, 13,
			DOUX.lerp(FOND, 0.5) if estompe else ENCRE)


func _infobulle() -> void:
	if survol == "" or not positions.has(survol):
		return
	var a := _agent(survol)
	if a.is_empty():
		return
	var cat: String = a.get("categorie", "aucun_sens")
	var texte := "%s, %s, %s" % [_prenom(str(a.get("nom", ""))),
		PROFILS.get(a.get("profil", ""), a.get("profil", "")), LIBELLES.get(cat, cat)]
	var p: Vector2 = positions[survol] + Vector2(float(rayons[survol]) + 8, -float(rayons[survol]) - 4)
	var l := _largeur(texte, 14) + 16
	p.x = minf(p.x, _rect_centre().end.x - l - 4)
	draw_rect(Rect2(p - Vector2(0, 17), Vector2(l, 24)), Color(ENCRE, 0.92))
	_txt(p + Vector2(8, 0), texte, 14, Color.WHITE)


# ------------------------------------------------------------------ courbe


func _trace_courbe() -> Rect2:
	## La zone où la courbe est tracée : x = jour, y = adoption.
	## Une ligne de plus en haut quand une contre-tendance est affichée.
	var c := _rect_courbe()
	var h := 26.0 if not etat.get("contre_tendances", []).is_empty() else 0.0
	# Marge droite : le dernier libellé de jour (J25) tient dans le cadre.
	return Rect2(c.position.x + 52, c.position.y + 44 + h, c.size.x - 52 - 26, c.size.y - 74 - h)


func _courbe_etroite() -> bool:
	return _rect_courbe().size.x < 600.0


func _x_du_jour(t_sim: float) -> float:
	var trace := _trace_courbe()
	return trace.position.x + clampf(t_sim / float(maxi(1, _jours()) * JOUR), 0.0, 1.0) * trace.size.x


func _courbe() -> void:
	## L'évolution du phénomène, sur l'axe du run entier : la part grisée est le
	## temps déjà écoulé, le trait vertical le jour affiché. La courbe pleine est
	## l'adoption (tous les étudiants), chaque point de la couleur du sens le plus
	## donné ce jour-là ; les pointillés, l'accord exprimé des agents LLM (B2).
	## Injections et contre-tendances y sont repérées. Rien n'est tracé sans
	## relevé reçu. En rejeu, un clic sur la courbe va à ce jour.
	var cadre := _rect_courbe()
	var x := cadre.position.x
	var y := cadre.position.y
	draw_rect(cadre, Color(1, 1, 1, 0.94))
	draw_rect(cadre, TRAIT, false, 1.0)
	var titre := "Évolution de la tendance" if not _courbe_etroite() else "Évolution"
	_txt(Vector2(x + 14, y + 24), titre, 16, ENCRE, true)
	var lx := x + 26 + _largeur(titre, 16, true)
	draw_line(Vector2(lx, y + 19), Vector2(lx + 20, y + 19), DOUX, 2.5)
	_txt(Vector2(lx + 26, y + 24), "adoption", 13, DOUX)
	lx += 34 + _largeur("adoption", 13)
	draw_dashed_line(Vector2(lx, y + 19), Vector2(lx + 20, y + 19), ENCRE, 1.5, 3.0)
	_txt(Vector2(lx + 26, y + 24), _tronquer("accord exprimé (LLM)", 13, cadre.end.x - lx - 30), 13, DOUX)
	_contre_tendance(Vector2(x + 14, y + 34), cadre.size.x - 28)

	var hist: Array = etat.get("historique", [])
	var trace := _trace_courbe()
	var bas := trace.end.y
	var haut := trace.position.y
	if hist.size() < 2:
		_txt(Vector2(x + 14, y + 80), "en attente des relevés : la courbe ne trace que des relevés reçus.",
			14, DOUX)
		return
	# Temps écoulé, puis le jour affiché.
	var cx := _x_du_jour(float(etat.get("indicateurs", {}).get("t_sim", 0)))
	draw_rect(Rect2(trace.position.x, haut, cx - trace.position.x, bas - haut), Color(TRAIT, 0.28))
	for part in [0.0, 0.5, 1.0]:
		var yy: float = bas - part * (bas - haut)
		draw_line(Vector2(trace.position.x - 2, yy), Vector2(trace.end.x, yy), TRAIT, 1.0)
		_txt(Vector2(x + 10, yy + 5), "%d %%" % int(part * 100), 13, DOUX)
	var pas := 5 if _jours() > 12 else 1
	var j := 0
	while j <= _jours():
		var jx := _x_du_jour(j * JOUR)
		var nom: String = "J%d" % j
		draw_line(Vector2(jx, bas), Vector2(jx, bas + 4), DOUX, 1.0)
		_txt(Vector2(jx - _largeur(nom, 13) / 2.0, bas + 18), nom, 13, DOUX)
		j += pas

	var points := PackedVector2Array()
	var pic := 0
	for i in hist.size():
		var t: float = float(hist[i].get("taux_adoption", 0.0))
		points.append(Vector2(_x_du_jour(float(hist[i].get("t_sim", 0))), bas - t * (bas - haut)))
		if t > float(hist[pic].get("taux_adoption", 0.0)):
			pic = i

	for inj in etat.get("injections", []):
		var ix := _x_du_jour(float(inj.get("t_sim", 0)))
		draw_dashed_line(Vector2(ix, haut - 4), Vector2(ix, bas), ALERTE, 1.5, 4.0)
		var nom: String = INJECTIONS.get(str(inj.get("nature", "")), str(inj.get("nature", "")))
		_txt(Vector2(ix + 4, haut + 10), nom, 13, ALERTE, true)
	for ct in etat.get("contre_tendances", []):
		var ctx := _x_du_jour(float(ct.get("t_sim", 0)))
		var c: Color = COULEURS["ironie"] if ct.get("nature", "") == "ironie" else ALERTE
		draw_colored_polygon(PackedVector2Array([Vector2(ctx - 6, haut - 9),
			Vector2(ctx + 6, haut - 9), Vector2(ctx, haut - 1)]), c)

	draw_polyline(points, DOUX, 2.5, true)
	# B2 : l'accord exprimé des agents LLM, en pointillés, sur la même échelle.
	var precedent := Vector2.INF
	for i in hist.size():
		var a = hist[i].get("accord_exprime")
		if a == null:
			precedent = Vector2.INF
			continue
		var pa := Vector2(_x_du_jour(float(hist[i].get("t_sim", 0))), bas - float(a) * (bas - haut))
		if precedent != Vector2.INF:
			draw_dashed_line(precedent, pa, ENCRE, 1.5, 3.0)
		precedent = pa
	var rayon_point := clampf(300.0 / hist.size(), 2.5, 4.5)
	for i in hist.size():
		var dom: String = hist[i].get("sens_dominant", "aucun_sens")
		draw_circle(points[i], rayon_point, COULEURS.get(dom, DOUX))
	# Le pic, que la définition du cycle compare à la fin du run.
	var taux_pic: float = hist[pic].get("taux_adoption", 0.0)
	if taux_pic > 0.0:
		draw_arc(points[pic], rayon_point + 3, 0, TAU, 20, ENCRE, 1.5)
		_txt(points[pic] + Vector2(7, -7), "pic %d %%" % int(round(taux_pic * 100)), 13, ENCRE, true)
	draw_line(Vector2(cx, haut - 6), Vector2(cx, bas), Color(ENCRE, 0.75), 2.0)
	var ici := "J%d" % _jour()
	draw_rect(Rect2(cx - _largeur(ici, 13, true) / 2.0 - 5, bas + 4, _largeur(ici, 13, true) + 10, 18), ENCRE)
	_txt(Vector2(cx - _largeur(ici, 13, true) / 2.0, bas + 18), ici, 13, Color.WHITE, true)


func _contre_tendance(coin: Vector2, largeur: float) -> void:
	## Le bandeau de contre-tendance : la dernière repérée par le pont (au
	## moins 15 % du campus le même jour, qui passe à l'ironie ou abandonne).
	## Il s'allume quand elle apparaît, puis reste affiché en plus discret.
	var liste: Array = etat.get("contre_tendances", [])
	if liste.is_empty() or largeur < 80.0:
		return
	var ct: Dictionary = liste[liste.size() - 1]
	var noms: Array = ct.get("qui", [])
	var qui := ", ".join(PackedStringArray(noms.slice(0, 3).map(func(n): return _prenom(str(n)))))
	if noms.size() > 3:
		qui += " +%d" % (noms.size() - 3)
	var quoi: String = "passent à l'ironie" if ct.get("nature", "") == "ironie" else "abandonnent ensemble"
	var t := int(ct.get("t_sim", 0))
	var texte := _tronquer("contre-tendance J%d : %d %s (%s)" % [t / JOUR, noms.size(), quoi, qui],
		13, largeur - 16.0)
	var c: Color = COULEURS["ironie"] if ct.get("nature", "") == "ironie" else ALERTE
	var vif := alerte / DUREE_ALERTE
	var r := Rect2(coin, Vector2(_largeur(texte, 13, true) + 16.0, 22))
	draw_rect(r, Color(c, 0.12 + 0.8 * vif))
	draw_rect(r, c, false, 1.0)
	_txt(r.position + Vector2(8, 16), texte, 13, c.lerp(Color.WHITE, vif), true)


const NATURES_TEXTE := ["relais_massif", "tendance_rivale", "message"]   # commandes.appliquer


func _commandes() -> void:
	## Bousculer le monde (D3) : ce que le simulateur sait appliquer, et rien de
	## plus. commandes.appliquer lit details.texte (relais massif, tendance rivale,
	## rumeur) et details.auteur (rumeur) ; le cloisonnement n'a pas de paramètre.
	## Ni le moment ni l'intensité ne se règlent : l'injection s'applique au
	## prochain pas simulé, telle quelle. Le suivi de la dernière demande (accusé
	## du pont, puis injection.v1 reçue) s'affiche en bas. En rejeu : la lecture.
	var r := _rect_commandes()
	draw_rect(r, Color(1, 1, 1, 0.94))
	draw_rect(r, TRAIT, false, 1.0)
	var x := r.position.x + 12.0
	var y := r.position.y
	var possible := _injections_possibles()
	var rejeu := etat.has("rejeu")
	_txt(Vector2(x, y + 21), "Bousculer le monde", 15, ENCRE, true)
	if rejeu:
		var lb := (r.size.x - 34.0) / 2.0
		for i in boutons.size():
			var b: Dictionary = boutons[i]
			var br := Rect2(x + (i % 2) * (lb + 10.0), y + 34.0 + (i / 2) * 36.0, lb, 30)
			b["rect"] = br
			_bouton_injection(br, b["titre"], false)
		_txt(Vector2(x, y + 124), _tronquer("rejeu : un run enregistré ne se bouscule pas", 13, r.size.x - 24.0), 13, DOUX)
		_lecture(Vector2(x, y + 138), r.size.x - 24.0)
		return
	_txt(Vector2(x, y + 36), _tronquer("au prochain pas simulé · moment et intensité non réglables",
		11, r.size.x - 24.0), 11, DOUX)
	# Les champs (LineEdit) sont posés par _poser_champs aux mêmes coordonnées.
	var l := (r.size.x - 34.0) / 2.0
	for i in boutons.size():
		var b: Dictionary = boutons[i]
		var br := Rect2(x + (i % 2) * (l + 10.0), y + 98.0 + (i / 2) * 32.0, l, 28)
		b["rect"] = br
		_bouton_injection(br, b["titre"] + (" (sans texte)" if b["nature"] == "cloisonnement" else ""), possible)
	var suivi := _suivi_injection()
	var note := ""
	if etat.get("modele_social", "v1") == "v2":
		note = "modèle v2 : injections prévues à l'étape 7"
	elif not connecte:
		note = "pont absent : rien ne peut partir"
	var texte_bas: String = note if note != "" else suivi["texte"]
	_txt(Vector2(x, y + 170), _tronquer(texte_bas, 12, r.size.x - 24.0), 12,
		DOUX if note != "" else suivi["couleur"], note == "")


func _bouton_injection(br: Rect2, titre: String, possible: bool) -> void:
	var dedans := br.has_point(get_global_mouse_position())
	draw_rect(br, Color(1, 1, 1) if not (possible and dedans) else Color(TRAIT, 0.5))
	draw_rect(br, ENCRE if possible and dedans else (DOUX if possible else TRAIT), false, 1.2)
	var t := _tronquer(titre, 13, br.size.x - 8.0)
	_txt(br.position + Vector2((br.size.x - _largeur(t, 13, true)) / 2.0, 19), t, 13,
		ENCRE if possible else TRAIT.darkened(0.2), true)


func _poser_champs() -> void:
	## Les deux champs du panneau d'injection suivent la mise en page (normale ou
	## plein écran) ; cachés en rejeu, désactivés quand rien ne peut partir.
	if champ_texte == null:
		return
	var r := _rect_commandes()
	var montrer := not etat.has("rejeu")
	var possible := _injections_possibles()
	var x := r.position.x + 12.0
	champ_texte.position = Vector2(x, r.position.y + 42.0)
	champ_texte.size = Vector2(r.size.x - 24.0, 24.0)
	champ_auteur.position = Vector2(x, r.position.y + 70.0)
	champ_auteur.size = Vector2(r.size.x - 24.0, 24.0)
	for c in [champ_texte, champ_auteur]:
		c.visible = montrer
		c.editable = possible
		if not possible and c.has_focus():
			c.release_focus()


func _details_injection(nature: String) -> Dictionary:
	## Les details d'une demande, d'après les champs : seulement ceux que
	## commandes.appliquer lit pour cette nature. Champs vides : {} (ancien contrat).
	var d := {}
	var t := champ_texte.text.strip_edges() if champ_texte else ""
	var a := champ_auteur.text.strip_edges() if champ_auteur else ""
	if nature in NATURES_TEXTE and t != "":
		d["texte"] = t
	if nature == "message" and a != "":
		d["auteur"] = a
	return d


func _suivi_injection() -> Dictionary:
	## Le retour de la dernière demande de cette scène : envoyée, accusée (ou
	## refusée) par le pont, puis appliquée (injection.v1 reçue, reliée par
	## commande_id), avec le jour simulé et les agents touchés quand l'événement
	## les donne. Fonction pure.
	if demandes.is_empty():
		return {"texte": "aucune demande envoyée depuis cette scène", "couleur": DOUX}
	var d: Dictionary = demandes[-1]
	var quoi := str(d.get("nature", "")).replace("_", " ")
	for b in boutons:
		if b["nature"] == d.get("nature", ""):
			quoi = b["titre"]
	if not d.get("envoyee", false):
		return {"texte": "%s : pas envoyée, pont absent" % quoi, "couleur": ALERTE}
	var acc = d.get("accuse")
	if acc == null:
		return {"texte": "%s : envoyée, en attente de l'accusé du pont" % quoi, "couleur": DOUX}
	if not acc.get("ok", false):
		return {"texte": "%s : refusée, %s" % [quoi, _lisible(str(acc.get("texte", "")))], "couleur": ALERTE}
	var inj = d.get("injection")
	if inj == null:
		return {"texte": "%s : accusé reçu (%s), en attente d'application" % [quoi,
			_lisible(str(acc.get("texte", "")))], "couleur": ENCRE}
	var t := "%s : appliquée à %s" % [quoi, str(inj.get("t_sim_lisible", "?"))]
	if inj.get("agents_touches") != null:
		t += " · %d agents touchés" % int(inj["agents_touches"])
	if inj.get("statut") != null:
		t += " · %s" % str(inj["statut"])
	return {"texte": t, "couleur": VERT}


func _lecture(coin: Vector2, largeur: float) -> void:
	## Le contrôle du rejeu : jour précédent, pause ou lecture, jour suivant.
	bouton_lecture = Rect2()
	boutons_jours.clear()
	if not etat.has("rejeu"):
		return
	var r: Dictionary = etat["rejeu"]
	var en_pause: bool = r.get("pause", false)
	var avant := Rect2(coin, Vector2(30, 26))
	var b := Rect2(coin + Vector2(36, 0), Vector2(30, 26))
	var apres := Rect2(coin + Vector2(72, 0), Vector2(30, 26))
	bouton_lecture = b
	boutons_jours = {"avant": avant, "apres": apres}
	for k in [avant, b, apres]:
		draw_rect(k, Color(1, 1, 1))
		draw_rect(k, DOUX, false, 1.0)
	var c := b.get_center()
	if en_pause:
		draw_colored_polygon(PackedVector2Array([c + Vector2(-4, -7), c + Vector2(7, 0),
			c + Vector2(-4, 7)]), ENCRE)
	else:
		draw_rect(Rect2(c + Vector2(-6, -7), Vector2(4, 14)), ENCRE)
		draw_rect(Rect2(c + Vector2(2, -7), Vector2(4, 14)), ENCRE)
	var ca := avant.get_center()
	draw_colored_polygon(PackedVector2Array([ca + Vector2(5, -7), ca + Vector2(-6, 0), ca + Vector2(5, 7)]), ENCRE)
	var cp := apres.get_center()
	draw_colored_polygon(PackedVector2Array([cp + Vector2(-5, -7), cp + Vector2(6, 0), cp + Vector2(-5, 7)]), ENCRE)
	var texte := "jour %d/%d%s" % [_jour(), int(r.get("jours", 0)), ", pause" if en_pause else ""]
	_txt(Vector2(coin.x + 112, coin.y + 19), _tronquer(texte, 13, largeur - 112.0), 13, DOUX)


# ------------------------------------------------------------------ panneau


func _agent(id: String) -> Dictionary:
	for a in etat.get("agents", []):
		if a["id"] == id:
			return a
	return {}


func _tronquer(texte: String, taille: int, largeur: float) -> String:
	## Coupe un libellé trop long pour sa place, avec « … » : l'en-tête ne déborde
	## jamais sur le panneau. Le texte complet reste dans l'état reçu.
	if _largeur(texte, taille) <= largeur:
		return texte
	while texte.length() > 1 and _largeur(texte + "…", taille) > largeur:
		texte = texte.left(texte.length() - 1)
	return texte + "…"


func _textes_indicateurs(ind: Dictionary) -> Dictionary:
	## Libellés de l'en-tête (exigence B2). Fonction pure : vérifiée sans dessin.
	##   adoption        porteurs / tous les agents (indicateurs.v1, recalculée en direct) ;
	##   accord exprimé  agents LLM qui expriment un sens autre qu'« aucun sens »
	##                   (emergence.py), non défini sous 3 agents ;
	##   ΔA              provisoire pendant le run, validé au bilan avec son seuil.
	## Le sens le plus fréquent de tout le campus garde son propre libellé.
	var t := {"adoption": "adoption %d %%" % roundi(float(ind.get("taux_adoption", 0.0)) * 100),
		"accord": "accord exprimé : non défini", "delta": "", "statut": "", "perimetre": ""}
	var dom := str(ind.get("sens_dominant", ""))
	t["plus_frequent"] = "sens le plus fréquent : %s, %d %% du campus (« aucun sens » compris)" % [
		LIBELLES.get(dom, dom), roundi(float(ind.get("part_sens_dominant", 0.0)) * 100)]
	var em = ind.get("emergence")
	if typeof(em) != TYPE_DICTIONARY:
		t["delta"] = "ΔA : non transmis par le pont"
		t["statut"] = "absent"
		return t
	var statut := str(em.get("statut", ""))
	t["statut"] = statut
	var lecture: Dictionary = em.get("lectures", {}).get(str(em.get("lecture_principale", "six_sens")), {})
	var per: Dictionary = em.get("perimetre", {})
	if int(per.get("agents_llm", 0)) > 0:
		t["perimetre"] = "accord : %d agents LLM sur %d expriment un sens" % [
			int(per.get("expriment_un_sens", 0)), int(per.get("agents_llm", 0))]
	if lecture.get("accord_exprime") != null:
		t["accord"] = "accord exprimé %d %%" % roundi(float(lecture["accord_exprime"]) * 100)
	match statut:
		"non_calculable":
			t["delta"] = "ΔA non calculable : %s" % str(em.get("raison", ""))
		"en_attente":
			t["delta"] = "ΔA : en attente du premier relevé"
		"provisoire":
			if lecture.get("delta_a") == null:
				t["delta"] = "ΔA provisoire : moins de 3 relevés définis"
			else:
				t["delta"] = "ΔA provisoire %+d pts (A0 %d %%), seuil au bilan" % [
					roundi(float(lecture["delta_a"]) * 100), roundi(float(lecture["a0"]) * 100)]
		"valide", "interrompu":
			var f: Dictionary = em.get("final", {}).get("seuil_persistance", {}).get(
				str(em.get("lecture_principale", "six_sens")), {})
			var quoi := "validé" if statut == "valide" else "run interrompu"
			if f.has("erreur") or f.get("delta_a") == null:
				t["delta"] = "ΔA %s : %s" % [quoi, str(f.get("erreur", "non mesurable"))]
			else:
				t["delta"] = "ΔA %s %+d pts, seuil %d pts : %s" % [quoi,
					roundi(float(f["delta_a"]) * 100), roundi(float(f["seuil"]) * 100),
					"émergent" if f.get("emergent", false) else "non émergent"]
	return t


func _panneau() -> void:
	## Panneau latéral (T le replie) : état des tendances et légende, puis la
	## narratrice, les événements reçus, La Criée, le réseau interne et les
	## groupes, en onglets. Une fiche (étudiant ou bâtiment) remplace le tout.
	var cadre := _rect_panneau()
	var x := cadre.position.x
	var y := cadre.position.y
	var l := cadre.size.x
	var bas := cadre.end.y - 8.0
	draw_rect(cadre, Color(1, 1, 1, 0.94))
	draw_rect(cadre, TRAIT, false, 1.0)
	tableau = {}
	rects_onglets.clear()
	rect_filtre = Rect2()
	var agent := _agent(selection)
	if agent.is_empty() and selection_batiment != "":
		_fiche_batiment(selection_batiment, x + 16, y + 28, l - 32, bas)
		return
	if agent.is_empty():
		if _plein():
			# Plein écran : tendances dans l'en-tête et la courbe, légende sur le campus.
			y = _onglets(x + 12, y + 10, l - 24) - 6.0
		else:
			y = _etat_tendances(x + 16, y + 26, l - 32)
			y = _legende_panneau(x + 16, y + 14, l - 32)
			y = _onglets(x + 12, y + 8, l - 24)
		match onglet:
			"recit":
				_recit(x + 16, y + 22, l - 32, bas)
			"journal":
				_journal(x + 16, y + 22, l - 32, bas)
			"criee":
				_criee(x + 16, y + 22, l - 32, bas)
			"groupes":
				_sens_par_groupe(x + 16, y + 22, l - 32)
			_:
				_fil(x + 16, y + 22, l - 32, bas)
		return
	y = _fiche_agent(agent, x + 16, y + 30, l - 32, bas)
	y += 10
	for section in _lignes_memoire(agent):
		if y > bas - 40:
			break
		_txt(Vector2(x + 16, y), section["titre"], 13,
			ALERTE if section.get("alerte", false) else DOUX, true)
		y += 18
		for ligne in section["lignes"]:
			if y > bas - 20:
				break
			y = _bloc(x + 16, y, l - 32, _lisible(str(ligne)), bas, section.get("max_lignes", 2),
				ALERTE if section.get("alerte", false) else ENCRE)
			y += 2
		y += 6


func _identite_agent(a: Dictionary) -> Dictionary:
	## Ce que la fiche dit d'un étudiant, d'après l'état reçu seulement. Fonction
	## pure (vérifiée sans dessin) : rien n'est complété quand le flux ne dit rien.
	var moteur := str(a.get("moteur", "?"))
	var libelle := _libelle_moteur(moteur)
	var modele := _modele_de(moteur)
	var t_moteur := "moteur : " + libelle
	if moteur != "regles" and modele != "" and not libelle.contains(modele):
		t_moteur += " (%s)" % modele
	var maj = a.get("derniere_maj")
	var t_etat := "état : aucune décision reçue"
	if not a.get("valide", true):
		t_etat = "état : dernière réponse inexploitable (incident)"
	elif maj != null:
		t_etat = "état : décision valide du %s" % str(maj)
	var cat := str(a.get("categorie", "aucun_sens"))
	var sens_texte := _lisible(str(a.get("sens", "")))
	var raison := _lisible(str(a.get("raison", "")))
	var regles := moteur == "regles"
	return {"id": "id %s · %s" % [str(a.get("id", "?")), _groupe(str(a.get("groupe", "")))],
		"moteur": t_moteur, "etat": t_etat,
		"ruban": "porte le ruban" if a.get("porte", false) else "ne le porte pas",
		"sens": "sens personnel : " + LIBELLES.get(cat, cat),
		"formule": ("« %s »" % sens_texte) if sens_texte != "" else
			("aucune formulation reçue" if maj != null else ""),
		"titre_decision": "dernière décision : règle appliquée et adoption perçue" if regles
			else "dernière décision : justification donnée par le modèle",
		"raison": raison if raison != "" else ("aucune justification fournie par le moteur"
			if maj != null else "aucune décision reçue pour l'instant")}


func _fiche_agent(agent: Dictionary, x: float, y: float, l: float, bas: float) -> float:
	## La fiche d'inspection (onglet Agent) : identité, moteur réel (règles, ou
	## LLM 3B / 7B d'après l'en-tête du run), état, ruban, sens personnel, dernière
	## décision et sa justification ; la mémoire suit (_lignes_memoire).
	var id := _identite_agent(agent)
	var prenom := _prenom(str(agent.get("nom", "")))
	_txt(Vector2(x, y), prenom, 19, ENCRE, true)
	var profil: String = PROFILS.get(agent.get("profil", ""), str(agent.get("profil", "")))
	_txt(Vector2(x + 10 + _largeur(prenom, 19, true), y), profil, 14, DOUX)
	y += 21
	var vs: Dictionary = voisins.get(selection, {})
	var details: String = id["id"]
	if not vs.is_empty():
		var forts := 0
		for v in vs:
			if vs[v] == "fort":
				forts += 1
		details += " · %d proches, %d ponts" % [forts, vs.size() - forts]
	_txt(Vector2(x, y), _tronquer(details, 13, l), 13, DOUX)
	y += 18
	_txt(Vector2(x, y), _tronquer(id["moteur"], 13, l), 13, ENCRE, true)
	y += 18
	_txt(Vector2(x, y), _tronquer(id["etat"], 13, l), 13,
		ALERTE if not agent.get("valide", true) else DOUX)
	if en_3d and not secours and not _plein():
		# Décision du 12/12 : dire que la place 3D n'est pas une position simulée.
		y = _bloc(x, y + 17, l,
			"place attribuée devant son bâtiment : le moteur ne simule pas l'espace", 9999.0, 2, DOUX, 12) - 16
	y += 24
	var cat: String = agent.get("categorie", "aucun_sens")
	var porte: bool = agent.get("porte", false)
	_forme_sens(Vector2(x + 6, y - 5), cat, 6.5)
	_txt(Vector2(x + 18, y), "%s · %s" % [id["ruban"], id["sens"]], 14,
		COULEURS.get(cat, ENCRE) if porte else ENCRE, true)
	if agent.get("abandon") != null and not porte:
		y += 18
		_txt(Vector2(x, y), "a retiré le ruban porté jusque-là (%s)" % str(agent["abandon"]).substr(0, 9),
			13, RETIRE, true)
	y += 6
	if agent.get("termes") != null:
		y = _croyances(agent, x, y + 18, l)
		y = _score(agent["termes"], x, y + 14, l)
		y = _vu(agent, x, y + 8, l)
		y = _sources(agent, x, y + 6, l, bas)
		return y
	if id["formule"] != "":
		y += 14
		y = _bloc(x, y, l, id["formule"], bas, 3)
	y += 6
	_txt(Vector2(x, y), id["titre_decision"], 13, DOUX)
	y += 18
	y = _bloc(x, y, l, id["raison"], bas, 4,
		DOUX if id["raison"].begins_with("aucune") else ENCRE)
	return y


func _forme_sens(c: Vector2, cle: String, r := 6.0) -> void:
	## Le sens, en couleur ET en forme (lisible sans les couleurs) : la même
	## forme que le repère 3D au-dessus d'un porteur (Charte.FORMES).
	var col: Color = COULEURS.get(cle, DOUX)
	match str(Charte.FORMES.get(cle, "rond")):
		"losange":
			draw_colored_polygon(PackedVector2Array([c + Vector2(0, -r * 1.25), c + Vector2(r, 0),
				c + Vector2(0, r * 1.25), c + Vector2(-r, 0)]), col)
		"triangle":
			draw_colored_polygon(PackedVector2Array([c + Vector2(0, -r * 1.15), c + Vector2(r * 1.1, r * 0.85),
				c + Vector2(-r * 1.1, r * 0.85)]), col)
		"carre":
			draw_rect(Rect2(c - Vector2(r, r) * 0.88, Vector2(r, r) * 1.76), col)
		"anneau":
			draw_arc(c, r * 0.78, 0, TAU, 24, col, r * 0.55)
		"tiret":
			draw_rect(Rect2(c - Vector2(r, r * 0.38), Vector2(r * 2.0, r * 0.76)), col)
		_:
			draw_circle(c, r, col)


func _lignes_memoire(agent: Dictionary) -> Array:
	## Ce que le panneau montre sous la décision (exigence D2), en sections
	## {titre, lignes, alerte, max_lignes}. Fonction pure : vérifiée sans dessin.
	##   agent LLM v1  : la mémoire RÉELLEMENT injectée dans son dernier prompt,
	##                   lignes envoyées par le pont telles que le prompt les a lues ;
	##   agent à règles : sa règle et son seuil, puis ses décisions récentes,
	##                   dites reconstruites (il n'a pas de mémoire injectée) ;
	##   modèle v2, ou agent LLM sans perception reçue : la mémoire reconstruite
	##                   depuis le journal, comme avant, et dite telle en v1.
	var sections: Array = []
	var reconstruite: Array = []
	var memoire: Array = agent.get("memoire", [])
	for i in range(memoire.size() - 1, -1, -1):
		var m: Dictionary = memoire[i]
		reconstruite.append("%s  %s" % [m.get("t_sim_lisible", ""), str(m.get("fait", ""))])
	if agent.get("termes") != null:
		sections.append({"titre": "mémoire", "lignes": reconstruite})
		return sections
	var injectee = agent.get("memoire_injectee")
	if typeof(injectee) == TYPE_DICTIONARY:
		var titre := "mémoire injectée (décision du %s)" % str(injectee.get("t_sim_lisible", ""))
		sections.append({"titre": titre, "lignes": injectee.get("lignes", []), "max_lignes": 3})
		if not injectee.get("complet", true):
			sections.append({"titre": "raison introuvable dans le flux reçu", "alerte": true,
				"lignes": ["souvenir(s) du %s affiché(s) sans leur raison"
					% ", ".join(PackedStringArray(injectee.get("raisons_introuvables", [])))]})
		return sections
	if str(agent.get("moteur", "")) == "regles":
		var regle = agent.get("regle")
		var seuil = agent.get("seuil")
		var lignes: Array = [str(regle) if regle != null else "règle inconnue pour ce profil"]
		if seuil != null:
			lignes.append("seuil personnel : %d %%" % int(round(float(seuil) * 100)))
		sections.append({"titre": "agent à règles", "lignes": lignes, "max_lignes": 4})
		sections.append({"titre": "décisions récentes (reconstruites depuis le journal)",
			"lignes": reconstruite})
		return sections
	sections.append({"titre": "mémoire (reconstruite depuis le journal)", "lignes": reconstruite})
	return sections


func _sens_par_groupe(x: float, y: float, l: float) -> float:
	## Ce que le ruban veut dire dans chaque groupe, jour par jour (exigence
	## B1) : une ligne par groupe, une colonne par relevé, la couleur du sens
	## dominant du groupe, d'autant plus franche qu'il y est majoritaire. On
	## voit un groupe garder son sens pendant qu'un autre bascule.
	_txt(Vector2(x, y), "Le ruban, groupe par groupe", 15, ENCRE, true)
	y += 12
	var releves: Array = etat.get("sens_groupes", [])
	var colonnes := maxi(_jours() + 1, releves.size())
	var etiquette := 112.0
	var largeur := l - etiquette
	var colonne := largeur / colonnes
	var hauteur := 20.0
	var origine := Vector2(x + etiquette, y)
	for i in ordre_groupes.size():
		var g: String = ordre_groupes[i]
		var ly := y + i * (hauteur + 3)
		_txt(Vector2(x, ly + 15), _groupe(g), 13, DOUX)
		draw_rect(Rect2(origine.x, ly, largeur, hauteur), Color(TRAIT, 0.35))
		for k in releves.size():
			var gr: Dictionary = releves[k].get("groupes", {}).get(g, {})
			if gr.is_empty():
				continue
			var k_jour := int(releves[k].get("t_sim", 0)) / JOUR
			var c: Color = COULEURS.get(gr.get("dominant", ""), DOUX)
			var part: float = gr.get("part", 0.0)
			draw_rect(Rect2(origine.x + k_jour * colonne, ly, maxf(colonne - 0.5, 1.0), hauteur),
				Color(c, 0.3 + 0.7 * part))
	var bas := y + ordre_groupes.size() * (hauteur + 3)
	tableau = {"rect": Rect2(origine, Vector2(largeur, bas - y)), "colonne": colonne}
	if not releves.is_empty():
		var cx := origine.x + (_jour() + 0.5) * colonne
		draw_line(Vector2(cx, y - 3), Vector2(cx, bas), Color(ENCRE, 0.7), 1.2)
	for j in [0, _jours() / 2, _jours()]:
		var nom: String = "J%d" % int(j)
		var jx: float = origine.x + (j + 0.5) * colonne
		_txt(Vector2(clampf(jx - _largeur(nom, 13) / 2.0, origine.x, x + l - 18), bas + 15),
			nom, 13, DOUX)
	y = bas + 34
	var aide := "Chaque case : le sens le plus donné dans le groupe ce jour-là, plus franc s'il y est majoritaire. En rejeu, un clic va à ce jour. Cliquez sur un étudiant pour voir ce qu'il a vu et pourquoi il a choisi."
	return _bloc(x, y, l, aide, 9999.0, 5, DOUX, 13)


func _croyances(agent: Dictionary, x: float, y: float, l: float) -> float:
	## Les deux croyances du modèle v2 : ce que le ruban veut dire pour lui,
	## et ce qu'il croit que le campus en pense. Plus la confiance est haute,
	## moins il change d'avis en entendant ses proches.
	var percu: String = agent.get("sens_percu", "aucun_sens")
	var question := "croit que le campus le lit comme :"
	_txt(Vector2(x, y), question, 13, DOUX)
	_txt(Vector2(x + 6 + _largeur(question, 13), y), LIBELLES.get(percu, percu), 13,
		COULEURS.get(percu, ENCRE), true)
	y += 18
	var confiance: float = float(agent.get("confiance", 0.0))
	_txt(Vector2(x, y), "confiance en son sens", 13, DOUX)
	var barre := Rect2(x + 150, y - 9, l - 190, 8)
	draw_rect(barre, TRAIT)
	draw_rect(Rect2(barre.position, Vector2(barre.size.x * confiance, barre.size.y)), DOUX)
	_txt(Vector2(barre.end.x + 6, y), "%.2f" % confiance, 12, DOUX)
	return y


func _score(termes: Dictionary, x: float, y: float, l: float) -> float:
	## La règle appliquée, terme par terme (exigence D2 pour un agent à
	## règles) : chaque barre part de zéro, à droite ce qui pousse à porter,
	## à gauche ce qui retient. Il porte demain si S > 0.
	_txt(Vector2(x, y), "pourquoi : porte demain si S > 0", 13, DOUX)
	y += 8
	var lignes := [
		["appartenance", "a × E", 1.0], ["nouveaute", "nouveauté", 1.0],
		["distinction", "distinction", -1.0], ["lassitude", "lassitude", -1.0],
		["seuil", "seuil", -1.0], ["bruit", "bruit", 1.0], ["S", "S", 1.0],
	]
	var axe := x + 92.0 + (l - 150.0) / 2.0
	var echelle := (l - 150.0) / 2.0  # une barre pleine = 1
	for ligne in lignes:
		var v: float = float(termes.get(ligne[0], 0.0)) * float(ligne[2])
		y += 17
		var est_s: bool = ligne[0] == "S"
		if est_s:
			draw_line(Vector2(x, y - 13), Vector2(x + l, y - 13), TRAIT, 1.0)
			y += 2
		_txt(Vector2(x, y), ligne[1], 13, ENCRE if est_s else DOUX, est_s)
		var c := VERT if v > 0 else ALERTE
		if absf(v) < 1e-6:
			c = TRAIT
		var w := clampf(v, -1.0, 1.0) * echelle
		var epaisseur := 10.0 if est_s else 8.0
		draw_rect(Rect2(minf(axe, axe + w), y - 10.0, absf(w), epaisseur), c)
		_txt(Vector2(x + l - 44, y), "%+.2f" % v, 12, ENCRE if est_s else DOUX, est_s)
	draw_line(Vector2(axe, y - 17 * lignes.size() - 2), Vector2(axe, y + 2), DOUX, 1.0)
	y += 16
	var e: float = float(termes.get("E", 0.0))
	_txt(Vector2(x, y), "E %.2f (part vue portant le ruban)   R %.2f   P %.0f"
		% [e, float(termes.get("R", 0.0)), float(termes.get("P", 0.0))], 11, DOUX)
	return y


func _vu(agent: Dictionary, x: float, y: float, l: float) -> float:
	var vu = agent.get("vu")
	if typeof(vu) != TYPE_DICTIONARY:
		return y
	y += 10
	var noms: Array = vu.get("porteurs_noms", [])
	var texte := "a vu %d personnes, %d avec le ruban" % [int(vu.get("personnes", 0)),
		int(vu.get("porteurs", 0))]
	if not noms.is_empty():
		texte += " (%s)" % ", ".join(PackedStringArray(noms.slice(0, 4)))
	texte += ", lu %d messages et %d publications" % [int(vu.get("messages", 0)),
		int(vu.get("publications", 0))]
	return _bloc(x, y, l, _lisible(texte), 700.0, 2) - 4


func _sources(agent: Dictionary, x: float, y: float, l: float, bas: float) -> float:
	## Ce qui a fait changer ses croyances la dernière fois, cité par id.
	var sources: Array = agent.get("sources", [])
	if sources.is_empty():
		return y
	y += 12
	_txt(Vector2(x, y), "%s, a changé d'avis à cause de" % agent.get("sources_quand", ""),
		12, DOUX)
	y += 16
	for i in mini(3, sources.size()):
		var s: Dictionary = sources[i]
		y = _bloc(x, y, l, "%s  %s" % [s.get("id", ""), _lisible(str(s.get("texte", "")))], bas, 2)
	if sources.size() > 3:
		_txt(Vector2(x, y), "et %d autres" % (sources.size() - 3), 12, DOUX)
		y += 14
	return y


func _fil(x: float, y: float, l: float, bas: float) -> void:
	## Le fil des derniers messages, du plus récent au plus ancien. Le pont
	## regroupe les messages identiques : "c'est dépassé ×12, J24 à J26".
	_txt(Vector2(x, y), "Réseau interne : le fil", 15, ENCRE, true)
	y += 22
	var fil: Array = etat.get("fil", [])
	if fil.is_empty():
		_txt(Vector2(x, y), "personne n'a encore parlé.", 13, DOUX)
	for i in range(fil.size() - 1, -1, -1):
		if y > bas - 20:
			break
		var m: Dictionary = fil[i]
		if m.get("injection") is Dictionary:
			y = _article_injecte(m, x, y, l, bas)
			continue
		var n := int(m.get("n", 1))
		var auteurs: Array = m.get("auteurs", [m.get("auteur", "")])
		var qui := ", ".join(PackedStringArray(auteurs.slice(0, 2).map(func(a): return _prenom(str(a)))))
		if auteurs.size() > 2:
			qui += " +%d" % (auteurs.size() - 2)
		if n == 1 and m.get("portee", "campus") == "personne" and m.get("destinataire") != null:
			qui += " à %s" % _prenom(str(m["destinataire"]))
		var quand := str(m.get("t_sim_lisible", "")).substr(0, 3)
		if n > 1:
			quand = "×%d, %s à %s" % [n, str(m.get("premier", "")).substr(0, 3), quand]
		var cat := str(m.get("categorie", ""))
		if COULEURS.has(cat):
			draw_rect(Rect2(x - 8, y - 12, 3, 32), COULEURS[cat])
		_txt(Vector2(x, y), "%s   %s" % [quand, qui], 13, DOUX)
		y += 17
		y = _bloc(x, y, l, _lisible(str(m.get("texte", ""))), bas, 2)
		y += 6


func _article_injecte(m: Dictionary, x: float, y: float, l: float, bas: float) -> float:
	## B (17/12) : un article injecté dans le fil, à sa place chronologique, avec
	## son texte exact, sa signature, son origine et ses identifiants. C'est la
	## même injection.v1, lue par le pont : rien n'est republié pour l'affichage.
	var inj: Dictionary = m["injection"]
	var haut := y - 14.0
	var nature := str(inj.get("nature", "")).replace("_", " ")
	_txt(Vector2(x, y), "%s   ARTICLE INJECTÉ (%s)" % [str(m.get("t_sim_lisible", "")).substr(0, 9), nature],
		13, ALERTE, true)
	y += 17
	_txt(Vector2(x, y), _tronquer(_lisible(str(m.get("auteur", ""))), 13, l), 13, ENCRE, true)
	y += 17
	y = _bloc(x, y, l, "« %s »" % _lisible(str(m.get("texte", ""))), bas, 3, ENCRE, 14)
	var ref := "source %s · %s#%s" % [str(inj.get("source", "?")), str(etat.get("run", "")),
		str(int(inj.get("seq"))) if inj.get("seq") != null else "?"]
	var cid = inj.get("commande_id")
	if cid != null:
		ref += " · commande %s" % str(cid).left(8)
		var d: Dictionary = par_commande.get(str(cid), {})
		if not d.is_empty():
			ref += " · " + {"clic_humain": "clic sur ce poste", "clic_simule": "clic simulé (test)",
				"demande_programme": "demande du programme"}.get(str(d.get("type", "")), "demande de ce poste")
	y = _bloc(x, y, l, ref, bas, 2, DOUX, 13)
	draw_rect(Rect2(x - 8, haut, 3, y - haut - 4), ALERTE)
	return y + 8


func _recit(x: float, y: float, l: float, bas: float) -> void:
	## Le récit de l'observatrice, du plus récent au plus ancien. Constats seuls,
	## sauf si H : hypothèses et incertitudes suivent, à part et en gris.
	_txt(Vector2(x, y), "Narratrice : constats vérifiés", 15, ENCRE, true)
	y += 18
	y = _bloc(x, y, l, "un résumé, pas la source : le Journal fait foi. H : hypothèses (%s)"
		% ("affichées" if voir_hypotheses else "masquées"), 9999.0, 2, DOUX, 13) + 4
	if narrations.is_empty():
		_txt(Vector2(x, y), "aucune narration reçue pour ce run.", 13, DOUX)
		return
	for i in range(narrations.size() - 1, -1, -1):
		if y > bas - 20:
			break
		var n: Dictionary = narrations[i]
		var f: Dictionary = n.get("fenetre", {})
		_txt(Vector2(x, y), "%s → %s" % [str(f.get("debut", "")).substr(0, 3),
			str(f.get("fin", "")).substr(0, 3)], 13, DOUX, true)
		y += 17
		var constats: Array = n.get("constats", [])
		if constats.is_empty():
			y = _bloc(x, y, l, "aucun constat vérifié pour cette fenêtre", bas, 1, DOUX, 13)
		for c in constats:
			# Un constat d'injection (fait attesté, tiré de injection.v1) est signalé.
			var t := _lisible(str(c.get("texte", "")))
			var injection := t.begins_with("Injection a ") or t.begins_with("Injection à ")
			if injection:
				draw_rect(Rect2(x - 8, y - 12, 3, 30), ALERTE)
			y = _bloc(x, y, l, t, bas, 6 if injection else 3, ALERTE if injection else ENCRE, 13)
		if voir_hypotheses:
			for h in n.get("hypotheses", []):
				y = _bloc(x, y, l, "hypothèse, non vérifiée : " + _lisible(str(h.get("texte", ""))),
					bas, 3, DOUX, 13)
			for h in n.get("incertitudes", []):
				y = _bloc(x, y, l, "incertitude : " + _lisible(str(h.get("texte", ""))),
					bas, 3, DOUX, 13)
		y += 6


# ------------------------------------------------------------ onglets


func _onglets(x: float, y: float, l: float) -> float:
	## Récit, Journal, La Criée, Réseau interne : un clic, ou N pour le suivant.
	var pas := l / ONGLETS.size()
	for i in ONGLETS.size():
		var o: String = ONGLETS[i]
		var r := Rect2(x + i * pas, y, pas - 4, 28)
		rects_onglets[o] = r
		var actif := o == onglet
		draw_rect(r, ENCRE if actif else Color(TRAIT, 0.5))
		var t: String = TITRES_ONGLETS[o]
		_txt(r.position + Vector2((r.size.x - _largeur(t, 13, true)) / 2.0, 19), t, 13,
			Color.WHITE if actif else ENCRE, true)
	return y + 28


func _fiche_batiment(g: String, x: float, y: float, l: float, bas: float) -> void:
	## Ce que l'état dit du groupe : rien d'inventé (representation.batiment).
	var b: Dictionary = rep.batiment(g)
	_txt(Vector2(x, y), _groupe(g), 19, ENCRE, true)
	y += 20
	y = _bloc(x, y, l, "bâtiment du groupe : le lieu où ses membres se croisent", 9999.0, 2, DOUX, 13) + 6
	_txt(Vector2(x, y), "%d membres, %d portent le ruban" % [b["effectif"], b["porteurs"]], 15, ENCRE, true)
	y += 22
	var sens: Dictionary = b["sens"]
	var cles := sens.keys()
	cles.sort_custom(func(a, c): return int(sens[a]) > int(sens[c]))
	for c in cles:
		draw_circle(Vector2(x + 5, y - 4), 5.0, COULEURS.get(c, DOUX))
		_txt(Vector2(x + 16, y), "%s : %d" % [LIBELLES.get(c, c), int(sens[c])], 13, ENCRE)
		y += 18
	y += 8
	var ponts: Dictionary = b["ponts"]
	if not ponts.is_empty():
		_txt(Vector2(x, y), "ponts du réseau vers", 13, DOUX)
		y += 18
		for autre in ponts:
			_txt(Vector2(x + 8, y), "%s : %d" % [_groupe(autre), int(ponts[autre])], 13, ENCRE)
			y += 17
		y += 8
	_txt(Vector2(x, y), "membres (clic pour la fiche en 3D ou sur le plan)", 13, DOUX)
	y += 19
	for a in b["membres"]:
		if y > bas - 12:
			break
		var cat: String = a.get("categorie", "aucun_sens")
		var c: Color = COULEURS.get(cat, DOUX)
		if a.get("porte", false):
			draw_circle(Vector2(x + 5, y - 4), 5.0, c)
		else:
			draw_arc(Vector2(x + 5, y - 4), 5.0, 0, TAU, 16, c, 1.5)
		_txt(Vector2(x + 16, y), "%s, %s" % [_prenom(str(a.get("nom", ""))),
			PROFILS.get(a.get("profil", ""), a.get("profil", ""))], 13, ENCRE)
		y += 18


func _journal(x: float, y: float, l: float, bas: float) -> void:
	## Les événements reçus, du plus récent au plus ancien, avec run#seq. La
	## nature dit d'où vient la ligne : observé, publié, calculé.
	_txt(Vector2(x, y), "Journal : événements reçus", 15, ENCRE, true)
	var cache := "perceptions : %s" % ("oui" if journal_perceptions else "non")
	rect_filtre = Rect2(x + l - _largeur(cache, 13) - 13, y - 14, _largeur(cache, 13) + 13, 20)
	draw_rect(rect_filtre, TRAIT, false, 1.0)
	_txt(rect_filtre.position + Vector2(6, 15), cache, 13, DOUX)
	y += 18
	# Filtre « incidents » : ouvert par le compteur de la bande d'état.
	var filtre := "incidents seulement : %s" % ("oui" if journal_incidents else "non")
	rect_filtre_incidents = Rect2(x + l - _largeur(filtre, 13) - 13, y - 13, _largeur(filtre, 13) + 13, 20)
	draw_rect(rect_filtre_incidents, ALERTE if journal_incidents else TRAIT, false, 1.0)
	_txt(rect_filtre_incidents.position + Vector2(6, 15), filtre, 13, ALERTE if journal_incidents else DOUX)
	y += 14
	y = _y_note(x, y, l, journal_depuis) + 2
	var lignes := []
	var masquees := 0
	for e in journal:
		if journal_incidents:
			if e["schema"] == "incident.v1":
				lignes.append(e)
			continue
		if not journal_perceptions and e["nature"] == "perception":
			masquees += 1
			continue
		lignes.append(e)
	if masquees > 0:
		_txt(Vector2(x, y), "%d perceptions et consultations masquées" % masquees, 13, DOUX)
		y += 17
	var debut := lignes.size() - 1 - journal_decalage
	for i in range(debut, -1, -1):
		if y > bas - 16:
			break
		var e: Dictionary = lignes[i]
		var ref := "%s#%s" % [e["run"], str(e["seq"]) if e["seq"] != null else "?"]
		_txt(Vector2(x, y), _tronquer("%s   %s   %s" % [e["quand"], e["nature"], ref], 13, l), 13,
			ALERTE if e["schema"] == "injection.v1" else DOUX)
		y += 16
		y = _bloc(x, y, l, e["texte"], bas, 2, ENCRE, 13)
		y += 4
	if journal.is_empty():
		_txt(Vector2(x, y), "aucun événement reçu depuis la connexion.", 13, DOUX)
	elif journal_incidents and lignes.is_empty():
		_txt(Vector2(x, y), "aucun incident dans le Journal reçu.", 13, DOUX)


func _criee(x: float, y: float, l: float, bas: float) -> void:
	## Ce qui a été rendu public : publications des étudiants à tout le campus,
	## articles injectés. Les messages privés sont dans « Réseau interne ».
	_txt(Vector2(x, y), "La Criée : publications publiques", 15, ENCRE, true)
	y += 18
	y = _y_note(x, y, l, criee_depuis + "  Documents du corpus : non transmis à la scène.") + 4
	if criee.is_empty():
		_txt(Vector2(x, y), "aucune publication publique reçue.", 13, DOUX)
	for i in range(criee.size() - 1, -1, -1):
		if y > bas - 20:
			break
		var m: Dictionary = criee[i]
		var cat := str(m.get("categorie", ""))
		if COULEURS.has(cat):
			draw_rect(Rect2(x - 8, y - 12, 3, 30), COULEURS[cat])
		elif m.get("injection", false):
			draw_rect(Rect2(x - 8, y - 12, 3, 30), ALERTE)
		var diffusion := str(m.get("diffusion", ""))
		if int(m.get("n", 1)) > 1:
			diffusion += ", repris ×%d" % int(m["n"])
		_txt(Vector2(x, y), _tronquer("%s   %s   %s" % [m.get("quand", ""), m.get("auteur", ""), diffusion], 13, l),
			13, ALERTE if m.get("injection", false) else DOUX)
		y += 16
		y = _bloc(x, y, l, _lisible(str(m.get("texte", ""))), bas, 3)
		if m.get("provenance", "") != "":
			y = _bloc(x, y, l, str(m["provenance"]), bas, 2, DOUX, 13)
		y += 6


func _y_note(x: float, y: float, l: float, texte: String) -> float:
	## Note d'en-tête, coupée à la largeur du panneau ; rend le y suivant.
	return _bloc(x, y, l, texte, 9999.0, 3, DOUX, 13)


# ------------------------------------------------------- Journal et Criée


func _reprendre_journal() -> void:
	## Instantané seul (connexion, saut de rejeu, nouveau run) : la scène ne
	## connaît pas les événements d'avant. On le dit, et La Criée repart de ce
	## que l'instantané contient (le fil, les injections).
	journal.clear()
	journal_decalage = 0
	var quand := str(etat.get("indicateurs", {}).get("t_sim_lisible", ""))
	journal_depuis = "depuis %s (instantané) ; le journal complet : runs/%s.jsonl" \
		% [quand if quand != "" else "la connexion", etat.get("run", "?")]
	criee.clear()
	criee_depuis = "Repris de l'instantané à %s." % (quand if quand != "" else "la connexion")
	for m in etat.get("fil", []):
		if m.get("injection") is Dictionary:
			continue   # repris ci-dessous, depuis la liste des injections
		if m.get("portee", "campus") != "personne":
			var auteurs: Array = m.get("auteurs", [m.get("auteur", "")])
			criee.append({"quand": str(m.get("t_sim_lisible", "")).substr(0, 9),
				"auteur": ", ".join(PackedStringArray(auteurs.map(func(a): return _prenom(str(a))))),
				"texte": m.get("texte", ""), "categorie": m.get("categorie", ""),
				"diffusion": _diffusion(str(m.get("portee", "campus"))), "n": int(m.get("n", 1))})
	for inj in etat.get("injections", []):
		var texte = inj.get("texte")
		criee.append({"quand": str(inj.get("t_sim_lisible", "")).substr(0, 9),
			"auteur": "injection (%s)" % str(inj.get("source", "?")),
			"texte": str(texte) if texte != null and str(texte) != "" else "(%s : sans texte dans l'événement)"
			% str(inj.get("nature", "")).replace("_", " "), "categorie": "", "diffusion": "à tout le campus",
			"n": 1, "injection": true, "provenance": _provenance(inj)})


func _diffusion(portee: String) -> String:
	match portee:
		"campus":
			return "à tout le campus"
		"groupe":
			return "à son groupe"
		_:
			return portee


func _noter(e: Dictionary) -> void:
	var schema: String = e.get("schema", "")
	var nature := "événement"
	if schema.begins_with("perception") or schema.begins_with("recuperation"):
		nature = "perception"
	elif schema.begins_with("decision"):
		nature = "décision"
	elif schema.begins_with("publication"):
		nature = "message privé" if e.get("portee", "campus") == "personne" else "publication"
	elif schema == "replique.v1":
		nature = "message privé"
	elif schema == "indicateurs.v1":
		nature = "relevé calculé"
	elif schema in ["injection.v1", "incident.v1"]:
		nature = schema.split(".")[0]
	journal.append({"run": str(e.get("run", etat.get("run", ""))), "seq": e.get("seq"), "schema": schema,
		"quand": str(e.get("t_sim_lisible", "")).substr(0, 9), "nature": nature,
		"texte": _resume(e)})
	if journal.size() > JOURNAL_MAX:
		journal = journal.slice(journal.size() - JOURNAL_MAX)
	if nature == "publication" or schema == "injection.v1":
		var auteur := _nom_de(str(e.get("agent", "")))
		var texte := str(e.get("texte", ""))
		var diffusion := _diffusion(str(e.get("portee", "campus")))
		if schema == "injection.v1":
			auteur = "injection (%s)" % str(e.get("source", "?"))
			texte = str(e.get("details", {}).get("texte", "")) if e.get("details") is Dictionary else ""
			if texte == "":
				texte = "(%s : sans texte dans l'événement)" % str(e.get("nature", "")).replace("_", " ")
			diffusion = "à tout le campus"
		for m in criee:
			if m["texte"] == texte and texte != "" and schema != "injection.v1":
				m["n"] = int(m["n"]) + 1
				if not str(m["auteur"]).contains(auteur):
					m["auteur"] = "%s, %s" % [m["auteur"], auteur]
				criee.erase(m)
				criee.append(m)
				return
		var entree := {"quand": str(e.get("t_sim_lisible", "")).substr(0, 9), "auteur": auteur,
			"texte": texte, "categorie": str(e.get("categorie", "")), "diffusion": diffusion, "n": 1}
		if schema == "injection.v1":
			entree["injection"] = true
			entree["provenance"] = _provenance(e)
		criee.append(entree)
		if criee.size() > CRIEE_MAX:
			criee = criee.slice(criee.size() - CRIEE_MAX)


func _nom_de(id: String) -> String:
	var a: Dictionary = rep.par_id.get(id, {})
	return _prenom(str(a.get("nom", id))) if not a.is_empty() else id


func _resume(e: Dictionary) -> String:
	## Une ligne lisible, tirée des champs de l'événement, sans rien y ajouter.
	var qui := _nom_de(str(e.get("agent", "")))
	match str(e.get("schema", "")):
		"decision.v1", "decision.v2":
			var cat := str(e.get("categorie", ""))
			var s := "%s %s, pour lui : %s" % [qui, "porte le ruban" if e.get("porte", false)
				else "ne le porte pas", LIBELLES.get(cat, cat)]
			if not e.get("valide", true):
				s += " (réponse inexploitable)"
			return s
		"perception.v1", "perception.v2":
			var n_obs: int = (e.get("observations", []) as Array).size() if e.get("observations") is Array else 0
			return "%s perçoit : %d messages, %d documents%s" % [qui,
				(e.get("messages", []) as Array).size() if e.get("messages") is Array else 0,
				(e.get("documents", []) as Array).size() if e.get("documents") is Array else 0,
				", %d personnes observées" % n_obs if n_obs > 0 else ""]
		"recuperation.v1":
			return "%s consulte sa mémoire : %d résultats" % [qui, int(e.get("nb_resultats", 0))]
		"publication.v1", "publication.v2":
			if e.get("portee", "campus") == "personne":
				return "%s écrit à %s : « %s »" % [qui, _nom_de(_id_de(str(e.get("destinataire", "")))),
					_lisible(str(e.get("texte", "")))]
			return "%s publie : « %s »" % [qui, _lisible(str(e.get("texte", "")))]
		"replique.v1":
			return "%s répond à %s : « %s »" % [qui, _nom_de(_id_de(str(e.get("destinataire", "")))),
				_lisible(str(e.get("texte", "")))]
		"indicateurs.v1":
			var dom := str(e.get("sens_dominant", ""))
			return "adoption %d %%, sens le plus fréquent %s (%d %% du campus)" % [roundi(float(e.get("taux_adoption", 0)) * 100),
				LIBELLES.get(dom, dom), roundi(float(e.get("part_sens_dominant", 0)) * 100)]
		"injection.v1":
			var d = e.get("details", {})
			var texte: String = str(d.get("texte", "")) if d is Dictionary else ""
			return "injection %s (%s)%s" % [str(e.get("nature", "")).replace("_", " "), _provenance(e),
				" : « %s »" % _lisible(texte) if texte != "" else ""]
		"incident.v1":
			return "incident %s : %s" % [e.get("nature", "?"), qui]
		"run.v2":
			return "début du run %s (modèle %s, %s jours)" % [e.get("run", ""), e.get("modele_social", "v1"),
				str(e.get("jours", "?"))]
		"population.v1", "population.v2":
			return "population : %d étudiants" % (e.get("agents", []) as Array).size()
		"reseau.v1":
			return "réseau : %d liens" % (e.get("liens", []) as Array).size()
		"coherence.v1":
			var v = e.get("violations")
			return "contrôle de cohérence : %d violation(s)" % ((v as Array).size() if v is Array else int(v if v != null else 0))
		"bilan.v1":
			return "fin du run : %s appels au modèle" % str(e.get("appels", 0))
		"energie.v1":
			return "énergie estimée : %s kWh" % str(e.get("kwh", "?"))
	return str(e.get("schema", "?"))


func _bloc(x: float, y: float, largeur: float, texte: String, bas := 9999.0,
		max_lignes := 4, couleur := ENCRE, taille := 13) -> float:
	## Texte coupé en lignes à la largeur réelle de la police.
	if texte == "":
		return y
	var mots := texte.split(" ")
	var ligne := ""
	var lignes := 0
	var pas := taille + 4
	for mot in mots:
		var essai: String = mot if ligne == "" else ligne + " " + mot
		if _largeur(essai, taille) > largeur and ligne != "":
			if lignes == max_lignes - 1:
				ligne += "…"
				break
			_txt(Vector2(x, y), ligne, taille, couleur)
			y += pas
			lignes += 1
			if y > bas:
				return y
			ligne = mot
		else:
			ligne = essai
	if ligne != "" and y <= bas:
		_txt(Vector2(x, y), ligne, taille, couleur)
		y += pas
	return y
