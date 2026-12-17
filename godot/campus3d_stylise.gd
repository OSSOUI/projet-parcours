extends SubViewportContainer
## Campus 3D stylisé (refonte du 12/12), posé à la place du plan 2D.
##
## Mêmes règles que le plan et que la 3D d'origine (campus3d.gd, gardée en
## secours) : la vue AFFICHE le modèle de représentation commun
## (representation.gd), construit depuis l'état reçu du pont. Elle ne simule rien.
##
## Ce qui vient des données : qui existe, son groupe, son choix (porter ou non),
## le sens qu'il donne au ruban, sa dernière réponse inexploitable, le réseau
## (chemins entre bâtiments, traits du réseau), les regards du jour (traits), et
## les événements réels qui animent la scène :
##   - message privé (publication privée, réplique) : l'expéditeur va voir le
##     destinataire par les rues, ils échangent le temps de la conversation,
##     puis il revient à sa place ; s'il est déjà occupé, une bille file ;
##   - publication publique : une onde au pied de l'auteur ;
##   - changement de choix ou de sens : un petit saut.
## Ce qui N'EST PAS une donnée, et n'en montre aucune :
##   - la place de chaque étudiant (le modèle n'a pas d'espace : le lieu où l'on
##     se croise est le groupe) : elle est ATTRIBUÉE devant le bâtiment de son
##     groupe, dans l'ordre de l'état ;
##   - les bâtiments, les rues, la végétation, le mobilier : un décor ;
##   - l'apparence des étudiants (dérivée de l'identifiant) et leur animation
##     d'attente, décorative. Aucun trajet ni geste sans événement (F6).
##
## Caméra (souris) : glisser pour tourner, glisser avec le bouton droit ou du
## milieu pour se déplacer, molette pour zoomer, clic pour inspecter un étudiant
## ou un bâtiment.
## Caméra (clavier, touches physiques : ZQSD en AZERTY, WASD en QWERTY) :
##   ZQSD / WASD : se déplacer      A / E (Q / E en QWERTY) : tourner
##   Page préc. / Page suiv. : incliner      + / - : zoomer
##   C : vue d'ensemble (recentrer et cadrer le campus)
##   F : suivre l'étudiant sélectionné (F de nouveau : arrêter)
##   O : caméra orthographique (isométrique, par défaut) ou en perspective
##   I : prénoms de tous les étudiants affichés ou non
##
## Refonte visuelle du 17/12 (documentation/godot/REFONTE_VISUELLE_GODOT.md) :
## caméra orthographique cadrée sur l'emprise utile du campus, étudiants ×1,45,
## disque au sol de la couleur du sens pour les porteurs, anneau pour un retrait,
## sol beige clair, végétation réduite. Rien de tout cela n'est une donnée de plus :
## seule la lecture de l'état reçu change.

signal agent_clique(id: String)
signal batiment_clique(groupe: String)

const Personnage := preload("res://personnage3d.gd")
const Charte := preload("res://theme_ephemere.gd")
const Representation := preload("res://representation.gd")

const COLONNE := 13.0        # écart entre centres de bâtiments, en mètres (15 avant le 17/12)
const RANG := 17.0           # 20 avant le 17/12 : un campus plus resserré, mieux cadré
const LARGEUR_PLACE := 12.0  # la place du campus, à l'ouest (démo du 17/12 soir)
const PROFONDEUR := 5.5      # profondeur commune : les façades sont alignées
const PARVIS := 6.0
const LARGEUR_RUE := 2.6
const LARGEUR_ALLEE := 2.2
const PAS_AGENT := 1.55       # étudiants agrandis : un écart à leur mesure
const RANG_AGENT := 1.7
const VITESSE_MARCHE := 5.0
const DUREE_ECHANGE := 2.2
const ACCELERATION := 1.2       # mètres de mise en marche et d'arrêt (interpolation)
const DUREE_VOL := 0.9
const DUREE_ONDE := 1.2
const DUREE_SAUT := 0.6
const HAUTEUR_TRAIT := 3.0     # à hauteur des têtes (étudiants agrandis)
# Étiquettes à taille fixe : en orthographique, Godot les dimensionne d'après la
# hauteur du champ comme pour un champ de 90° ; notre champ fait 34°. Ce facteur
# leur rend la taille qu'elles ont en perspective.
const FACTEUR_ORTHO := 3.27
# Caméra de la refonte : orthographique, plongée de 40°, orientée à 18° ; le
# campus 3×2 occupe ainsi la largeur d'une vue 16/9 (mesures dans le rapport).
const LACET := 18.0
const TANGAGE := 40.0

# Couleurs : thème unique (theme_ephemere.gd). Vêtements par groupe en tons
# sourds, impossibles à confondre avec les couleurs franches des sens du ruban ;
# sol en pelouse, circulation en bitume, chemins en dalles (démo du 17/12 soir).
const HABITS := Charte.HABITS
const HABITS_AUTRES := Charte.HABITS_AUTRES
const SOL := Charte.PELOUSE
const HORS_CAMPUS := Charte.PRAIRIE
const PELOUSE := Charte.PELOUSE_CLAIRE
const PAVE := Charte.DALLE
const RUE := Charte.BITUME
const ENCRE := Charte.ENCRE

var couleurs := {}
var police: Font
var groupes_lisibles := {}
var lisible := Callable()

var selection := "":
	set(v):
		if v != selection:
			selection = v
			if v == "":
				_suivi = false
			_reveiller()
var selection_batiment := "":
	set(v):
		if v != selection_batiment:
			selection_batiment = v
			_reveiller()
var voir_reseau := false:
	set(v):
		if v != voir_reseau:
			voir_reseau = v
			if _chemins:
				_chemins.visible = v   # sentiers entre groupes : vue réseau seulement
			_reveiller()
var survol := ""
var haute_qualite := true
var orthographique := true
var tous_les_noms := false   # tous les prénoms affichés (I) ; sinon au survol et à la sélection
## Clic sur l'interface posée par-dessus la vue (plein écran) : main.gd le traite
## et rend vrai ; la vue ne sélectionne alors rien. Callable(event, position) -> bool.
var interface := Callable()
## Part de la vue que l'interface ne couvre pas (coordonnées locales, pixels
## logiques) ; vide : toute la vue. Le cadrage y loge le campus et ses étiquettes.
var zone_utile := Rect2()

var _rep = null
var _vp: SubViewport
var _monde: Node3D
var _env: Environment
var _soleil: DirectionalLight3D
var _camera: Camera3D
var _decor: Node3D       # le sol : terrain, rues, allées, pelouses (structure, sans donnée)
var _ornements: Node3D   # nœud « Decor » : végétation, mobilier, identité des lieux, cœur du campus
var _batiments: Node3D
var _chemins: Node3D
var _agents: Node3D
var _effets: Node3D
var _traits: MeshInstance3D
var _trait_mesh: ImmediateMesh
var _trait_mat: StandardMaterial3D
var _anneau_selection: MeshInstance3D
var _cadre_batiment: MeshInstance3D

var _perso := {}          # id -> Personnage
var _places := {}         # id -> Vector3 (pieds), place attribuée
var _centres := {}        # groupe -> Vector3 (centre au sol du bâtiment)
var _boites := {}         # groupe -> AABB, pour le clic
var _comptes := {}        # groupe -> Label3D
var _rues := {}           # rangée -> z de la rue devant elle
var _allees: Array = []   # x des allées entre colonnes
var _campus := AABB()
var _place := Rect2()     # emprise au sol (x, z) de la place du campus
var _hors_champ := {}
var _vu := {}             # id -> dernier aspect appliqué
var _sig_agents := ""
var _sig_plan := ""
var _sig_ponts := ""
var _sale := true
var _t := 0.0

var _marches := {}        # id -> {chemin, vers, t, longueur, pause, retour}
var _echanges := {}       # id du destinataire -> {avec, reste}
var _vols := []
var _ondes := []
var _sauts := {}

# Caméra : valeurs visées et valeurs affichées (lissées, jamais de saut brusque).
var _cible := Vector3.ZERO
var _lacet := deg_to_rad(LACET)
var _tangage := deg_to_rad(TANGAGE)
var _distance := 40.0
var _c_cible := Vector3.ZERO
var _c_lacet := 0.0
var _c_tangage := 0.0
var _c_distance := 40.0
var _suivi := false
var _glisse := false
var _depart_clic := Vector2.ZERO
var _echelle := 1.0
var _taille_affichee := Vector2.ZERO
var _a_cadrer := true      # cadrer dès que la vue a sa taille définitive
var _premier_cadrage := true
var _appui_interface := false   # bouton enfoncé sur l'interface : ni glisser ni cliquer
var _decalage := Vector2.ZERO    # décalage du cadre (fraction de la hauteur vue), zone utile
var _c_decalage := Vector2.ZERO
var _noms := []                  # ids dont le prénom est affiché (dessiné par main.gd)
const HAUT_ETIQUETTE := 48.0     # place réservée au-dessus des toits (étiquette 2D)
# Ce que la vue a montré, pour les tests : chaque effet vient d'un événement.
var compteurs := {"marches": 0, "billes": 0, "ondes": 0, "prolongees": 0, "hors_champ": 0, "sauts": 0,
	"traits": 0}
## Décor (touche X) : le nœud « Decor » se masque sans rien changer aux données,
## aux étudiants ni aux animations d'événements. Micro-animations du décor
## (drapeau, fontaine), décoratives et déclarées comme telles : Maj+X.
var decor_visible := true:
	set(v):
		decor_visible = v
		if _ornements:
			_ornements.visible = v
		_reveiller()
var animations_decor := true
var _animes := []        # [{noeud, type, base}] : éléments du décor animés (sans donnée)
var _liens := []         # traits d'échange des messages privés réels : {de, vers, couleur, reste, duree, bulle}
var _liens_mesh: ImmediateMesh
var _liens_mat: StandardMaterial3D
const DUREE_TRAIT := 3.2


func _ready() -> void:
	stretch = true
	mouse_filter = Control.MOUSE_FILTER_STOP
	_vp = SubViewport.new()
	_vp.own_world_3d = true
	_vp.msaa_3d = Viewport.MSAA_4X
	_vp.use_debanding = true
	_vp.handle_input_locally = false
	add_child(_vp)
	_taille_affichee = size
	get_tree().root.size_changed.connect(_ajuster_resolution)
	_ajuster_resolution.call_deferred()
	_monde = Node3D.new()
	_vp.add_child(_monde)
	_env = _environnement()
	var we := WorldEnvironment.new()
	we.environment = _env
	_monde.add_child(we)
	_soleil = DirectionalLight3D.new()
	_soleil.rotation_degrees = Vector3(Charte.SOLEIL_ELEVATION, Charte.SOLEIL_AZIMUT, 0)
	_soleil.light_energy = Charte.SOLEIL_ENERGIE
	_soleil.light_color = Charte.SOLEIL
	_soleil.shadow_enabled = true
	_soleil.shadow_opacity = 0.92
	_soleil.light_angular_distance = 0.6
	_soleil.shadow_blur = 1.0
	_soleil.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	_soleil.directional_shadow_max_distance = 120.0
	_soleil.directional_shadow_blend_splits = true
	_monde.add_child(_soleil)
	_camera = Camera3D.new()
	_camera.fov = 34.0
	_camera.far = 600.0
	_camera.projection = Camera3D.PROJECTION_ORTHOGONAL if orthographique \
		else Camera3D.PROJECTION_PERSPECTIVE
	_monde.add_child(_camera)
	_decor = Node3D.new()
	_decor.name = "Sol"
	_ornements = Node3D.new()
	_ornements.name = "Decor"
	_batiments = Node3D.new()
	_chemins = Node3D.new()
	_agents = Node3D.new()
	_effets = Node3D.new()
	for n in [_decor, _ornements, _batiments, _chemins, _agents, _effets]:
		_monde.add_child(n)
	# Traits d'échange (messages privés réels) : un ruban en arc, sans lumière.
	_liens_mesh = ImmediateMesh.new()
	var liens := MeshInstance3D.new()
	liens.mesh = _liens_mesh
	liens.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_liens_mat = StandardMaterial3D.new()
	_liens_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_liens_mat.vertex_color_use_as_albedo = true
	_liens_mat.vertex_color_is_srgb = true
	_liens_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_liens_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_liens_mat.no_depth_test = true
	_monde.add_child(liens)
	_chemins.visible = voir_reseau
	_trait_mesh = ImmediateMesh.new()
	_traits = MeshInstance3D.new()
	_traits.mesh = _trait_mesh
	_traits.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_traits.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	_trait_mat = StandardMaterial3D.new()
	_trait_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_trait_mat.vertex_color_use_as_albedo = true
	_trait_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_trait_mat.vertex_color_is_srgb = true
	_monde.add_child(_traits)
	_anneau_selection = MeshInstance3D.new()
	var t := TorusMesh.new()
	t.inner_radius = 0.8
	t.outer_radius = 0.96
	_anneau_selection.mesh = t
	_anneau_selection.material_override = Personnage.matiere(ENCRE, 0.0, 1.0, true)
	_anneau_selection.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_anneau_selection.visible = false
	_monde.add_child(_anneau_selection)
	_cadre_batiment = MeshInstance3D.new()
	var cadre := BoxMesh.new()
	cadre.size = Vector3(1, 0.03, 1)
	_cadre_batiment.mesh = cadre
	_cadre_batiment.material_override = Personnage.matiere(Color(ENCRE, 1.0), 0.0, 1.0, true)
	_cadre_batiment.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_cadre_batiment.visible = false
	_monde.add_child(_cadre_batiment)
	regler_qualite(haute_qualite)
	_placer_camera()
	set_process(false)


# ------------------------------------------------------------ rendu, qualité


func _environnement() -> Environment:
	## Ambiance de fin d'après-midi (démo du 17/12) : ciel en dégradé, lumière
	## ambiante réduite pour que les ombres portent, ACES, SSAO, glow limité aux
	## seules surfaces lumineuses (seuil > 1). Plus de SDFGI ni de brouillard
	## volumétrique : coûteux, et ils blanchissaient la scène. SSIL en haute qualité.
	var env := Environment.new()
	var ciel := ProceduralSkyMaterial.new()
	ciel.sky_top_color = Charte.CIEL_HAUT
	ciel.sky_horizon_color = Charte.CIEL_HORIZON
	ciel.sky_curve = 0.12
	ciel.ground_bottom_color = Charte.CIEL_SOL
	ciel.ground_horizon_color = Charte.CIEL_HORIZON
	ciel.sun_angle_max = 20.0
	var sky := Sky.new()
	sky.sky_material = ciel
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = Charte.AMBIANCE
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.0
	env.tonemap_white = 6.0
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.08
	env.adjustment_saturation = 1.12
	env.sdfgi_enabled = false
	env.volumetric_fog_enabled = false
	# Pas de brouillard : la caméra orthographique est à 150 m, il voilait tout.
	env.fog_enabled = false
	env.ssao_enabled = true
	env.ssao_radius = 0.9
	env.ssao_intensity = 2.0
	env.ssil_radius = 4.0
	env.ssil_intensity = 0.5
	env.glow_enabled = true
	env.glow_intensity = 0.25
	env.glow_bloom = 0.0
	env.glow_hdr_threshold = 1.2
	return env


func regler_qualite(haute: bool) -> void:
	## Haute : SSIL, MSAA 4x, pixels réels (SDFGI retiré le 17/12 au soir).
	## Légère : SSAO et glow seulement, pixels d'interface (touche G).
	haute_qualite = haute
	if _env == null:
		return
	_env.ssil_enabled = haute
	_vp.msaa_3d = Viewport.MSAA_4X if haute else Viewport.MSAA_2X
	_ajuster_resolution()


func redimensionner(taille: Vector2) -> void:
	## Panneaux repliés ou rouverts : la vue change de taille, la caméra recadre.
	_taille_affichee = taille
	_ajuster_resolution()
	if not _suivi:
		_a_cadrer = true
		_reveiller()


func _ajuster_resolution() -> void:
	if _vp == null or not is_inside_tree():
		return
	_echelle = maxf(1.0, get_viewport().get_final_transform().get_scale().x) \
		if haute_qualite else 1.0
	scale = Vector2.ONE / _echelle
	size = (_taille_affichee * _echelle).round()


func _notification(what: int) -> void:
	if what == NOTIFICATION_VISIBILITY_CHANGED and _vp != null:
		if is_visible_in_tree():
			_vp.render_target_update_mode = SubViewport.UPDATE_WHEN_VISIBLE
			_reveiller()
		else:
			_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
			vider_animations()
			set_process(false)
	elif what == NOTIFICATION_MOUSE_EXIT and survol != "":
		survol = ""
		_reveiller()


func _reveiller() -> void:
	_sale = true
	if is_inside_tree() and is_visible_in_tree():
		set_process(true)


# ------------------------------------------------------------------ données


func mettre_a_jour(rep) -> void:
	## Appelé à chaque message du pont, avec le modèle de représentation commun.
	## Le décor ne se reconstruit que si les groupes changent (nouveau run), les
	## personnages que si les agents changent ; sinon seules les couleurs bougent.
	_rep = rep
	var plan := ""
	for g in rep.groupes:
		plan += "%s=%s;" % [g, rep.cases[g]]
	if plan != _sig_plan:
		_sig_plan = plan
		_construire_decor()
		_a_cadrer = true
		_premier_cadrage = true
		_sig_agents = ""
	if rep.signature != _sig_agents:
		_sig_agents = rep.signature
		_construire_agents()
	var ponts := str(rep.ponts) + str(rep.etat.get("run", ""))
	if ponts != _sig_ponts:
		_sig_ponts = ponts
		_construire_chemins()
	_reveiller()


func _centre(g: String) -> Vector3:
	var c: Vector2i = _rep.cases.get(g, Vector2i.ZERO)
	return Vector3((c.x - (_rep.colonnes() - 1) / 2.0) * COLONNE, 0,
		(c.y - (_rep.lignes() - 1) / 2.0) * RANG)


func _avant(g: String) -> float:
	## z de la façade du bâtiment (toutes alignées sur la même profondeur).
	return _centre(g).z + PROFONDEUR / 2.0


func _construire_agents() -> void:
	for c in _agents.get_children():
		c.queue_free()
	_perso.clear()
	_places.clear()
	_hors_champ.clear()
	_vu.clear()
	_marches.clear()
	_echanges.clear()
	_sauts.clear()
	for g in _rep.groupes:
		var membres: Array = _rep.par_groupe[g]
		var n := membres.size()
		var cols := mini(n, 6)
		var habit: Color = HABITS.get(g, HABITS_AUTRES[_rep.groupes.find(g) % HABITS_AUTRES.size()])
		for j in n:
			var a: Dictionary = membres[j]
			var id: String = a["id"]
			var rang := j / cols
			var col := j % cols
			var decal := PAS_AGENT / 2.0 if rang % 2 == 1 and cols > 1 else 0.0
			var x := (col - (cols - 1) / 2.0) * PAS_AGENT + decal
			_places[id] = _centre(g) + Vector3(x, 0, PROFONDEUR / 2.0 + 1.4 + rang * RANG_AGENT)
			var app: Dictionary = _rep.apparence(id)
			var p = Personnage.new()
			var prenom := str(a.get("nom", id))
			if lisible.is_valid():
				prenom = lisible.call(prenom)
			p.construire(app, habit.lightened(app["nuance"]) if app["nuance"] > 0
				else habit.darkened(-app["nuance"]), prenom, police)
			p.position = _places[id]
			p.rotation.y = _regard(id)
			_agents.add_child(p)
			var champ := VisibleOnScreenNotifier3D.new()
			champ.aabb = AABB(Vector3(-0.5, 0.0, -0.5), Vector3(1.0, 2.3, 1.0))
			champ.screen_exited.connect(_sortir.bind(id, p))
			champ.screen_entered.connect(_entrer.bind(id, p))
			p.add_child(champ)
			_perso[id] = p
	_ajuster_etiquettes()


func _sortir(id: String, p) -> void:
	if _perso.get(id) == p:
		_hors_champ[id] = true


func _entrer(id: String, p) -> void:
	if _perso.get(id) == p:
		_hors_champ.erase(id)
		_vu.erase(id)       # sa couleur a pu changer hors champ
		_reveiller()


# ------------------------------------------------------------------ décor


func _mat(c: Color, rugosite := 0.85, emission := 0.0) -> StandardMaterial3D:
	return Personnage.matiere(c, emission, rugosite)


func _boite(parent: Node3D, taille: Vector3, pos: Vector3, mat: Material, rot := Vector3.ZERO) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = taille
	m.mesh = b
	m.position = pos
	m.rotation = rot
	m.material_override = mat
	parent.add_child(m)
	return m


func _prisme(parent: Node3D, taille: Vector3, pos: Vector3, mat: Material, rot := Vector3.ZERO) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var p := PrismMesh.new()
	p.size = taille
	m.mesh = p
	m.position = pos
	m.rotation = rot
	m.material_override = mat
	parent.add_child(m)
	return m


func _cylindre(parent: Node3D, haut: float, bas: float, h: float, pos: Vector3, mat: Material,
		rot := Vector3.ZERO, segments := 16) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var c := CylinderMesh.new()
	c.top_radius = haut
	c.bottom_radius = bas
	c.height = h
	c.radial_segments = segments
	m.mesh = c
	m.position = pos
	m.rotation = rot
	m.material_override = mat
	parent.add_child(m)
	return m


func _multi(maillage: Mesh, mat: Material, poses: Array, ombre := true, parent: Node3D = null) -> void:
	## Un seul appel de dessin pour tous les exemplaires d'un élément de décor.
	if poses.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = maillage
	mm.instance_count = poses.size()
	for i in poses.size():
		mm.set_instance_transform(i, poses[i])
	var inst := MultiMeshInstance3D.new()
	inst.multimesh = mm
	inst.material_override = mat
	if not ombre:
		inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	(parent if parent else _ornements).add_child(inst)


func _construire_decor() -> void:
	for n in [_decor, _ornements, _batiments]:
		for c in n.get_children():
			c.queue_free()
	_animes.clear()
	_centres.clear()
	_boites.clear()
	_comptes.clear()
	_rues.clear()
	_allees.clear()
	var cols: int = _rep.colonnes()
	var lignes: int = _rep.lignes()
	var xmin := -(cols - 1) / 2.0 * COLONNE - COLONNE / 2.0
	var xmax := (cols - 1) / 2.0 * COLONNE + COLONNE / 2.0
	var zmin := -(lignes - 1) / 2.0 * RANG - PROFONDEUR / 2.0 - 5.0
	for r in lignes:
		_rues[r] = (r - (lignes - 1) / 2.0) * RANG + PROFONDEUR / 2.0 + PARVIS + 1.8
	var zmax: float = _rues[lignes - 1] + LARGEUR_RUE
	for k in cols + 1:
		_allees.append(xmin + k * COLONNE)
	# Emprise utile pour le cadrage (17/12) : des façades arrière à la dernière rue,
	# à hauteur d'étudiant ; les toits les plus hauts peuvent toucher le bord.
	# La dernière rue (vide) n'entre pas dans le cadre : elle reste visible au bord.
	# 17/12 soir : le cadre s'arrête au bord avant du dernier parvis (la rue vide
	# du bas n'est plus une surface morte au centre de l'image).
	var zcadre: float = _centre_rangee(lignes - 1) + PROFONDEUR / 2.0 + PARVIS + 0.8
	# La place du campus, à l'ouest des bâtiments : visible en entier (rien ne la
	# masque à cet angle de caméra, à la différence d'une cour entre les rangées) et
	# logée dans la largeur que le cadre, limité par la hauteur, laissait vide.
	var z_place := _centre_rangee(0) - PROFONDEUR / 2.0 - 0.5
	_place = Rect2(xmin - LARGEUR_ALLEE / 2.0 - 0.2 - LARGEUR_PLACE, z_place, LARGEUR_PLACE,
		float(_rues[lignes - 1]) + LARGEUR_RUE / 2.0 + 0.3 - z_place)
	_campus = AABB(Vector3(_place.position.x + 0.5, 0, zmin + 3.0),
		Vector3(xmax - 1.0 - _place.position.x - 0.5, 4.0, zcadre - zmin - 3.0))
	# Le terrain : une dalle épaisse (le SDFGI voit mieux un volume qu'un plan).
	var sol := _boite(_decor, Vector3(xmax - xmin + 40, 0.2, zmax - zmin + 34),
		Vector3((xmin + xmax) / 2.0, -0.1, (zmin + zmax) / 2.0), _mat(SOL, 1.0))
	sol.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Au-delà du campus, un sol neutre jusqu'à l'horizon : jamais de bord du monde.
	var prairie := MeshInstance3D.new()
	var plan_prairie := PlaneMesh.new()
	plan_prairie.size = Vector2(900, 900)
	prairie.mesh = plan_prairie
	prairie.position = Vector3((xmin + xmax) / 2.0, -0.21, (zmin + zmax) / 2.0)
	prairie.material_override = _mat(HORS_CAMPUS, 1.0)
	prairie.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_decor.add_child(prairie)
	# Rues devant chaque rangée et allées entre les colonnes : les étudiants
	# n'y marchent que pour aller voir quelqu'un (message privé réel).
	var bitume := _mat(RUE, 0.95)
	var bordure := _mat(Charte.BORDURE, 0.9)
	var marquage := []
	for r in _rues:
		var z: float = _rues[r]
		# La rue part de la place (à l'ouest) et sort du campus à l'est.
		var x0 := _place.end.x
		var x1 := xmax + 6.0
		_boite(_decor, Vector3(x1 - x0, 0.04, LARGEUR_RUE), Vector3((x0 + x1) / 2.0, 0.02, z), bitume)
		for cote in [-1.0, 1.0]:
			_boite(_decor, Vector3(x1 - x0, 0.07, 0.18),
				Vector3((x0 + x1) / 2.0, 0.035, z + cote * (LARGEUR_RUE / 2.0 + 0.09)), bordure)
		var xm := x0 + 1.0
		while xm < xmax + 5.0:
			marquage.append(Transform3D(Basis(), Vector3(xm, 0.045, z)))
			xm += 2.4
	for x in _allees:
		_boite(_decor, Vector3(LARGEUR_ALLEE, 0.035, zmax - zmin + 2), Vector3(x, 0.018, (zmin + zmax) / 2.0),
			_mat(PAVE, 0.92))
	var tiret := BoxMesh.new()
	tiret.size = Vector3(1.1, 0.01, 0.12)
	_multi(tiret, _mat(Charte.MARQUAGE, 0.9), marquage, false, _decor)
	for g in _rep.groupes:
		_centres[g] = _centre(g)
		_batiment(g, _centres[g])
		# Espace vert derrière le bâtiment (la première rangée : les suivantes
		# donnent sur le cœur du campus).
		if (_rep.cases[g] as Vector2i).y == 0 or lignes == 1:
			var pelouse := _boite(_decor, Vector3(COLONNE - LARGEUR_ALLEE - 1.0, 0.03, 3.4),
				_centres[g] + Vector3(0, 0.015, -PROFONDEUR / 2.0 - 2.2), _mat(PELOUSE, 1.0))
			pelouse.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_coeur_du_campus(xmin, xmax)
	for g in _rep.groupes:
		_identite(g, _centres[g])
	_vegetation_et_mobilier(xmin, xmax, zmin, zmax)
	_ajuster_etiquettes.call_deferred()   # étiquettes posées par _batiment


func _centre_rangee(r: int) -> float:
	return (r - (_rep.lignes() - 1) / 2.0) * RANG


func _coeur_du_campus(_xmin: float, _xmax: float) -> void:
	## La place du campus (décor, aucune donnée) : une pelouse bordée de dalles,
	## traversée par deux chemins en croix qui rejoignent les rues, une fontaine
	## au centre, le mât et son drapeau, un panneau d'affichage, des bancs. Le sol
	## (dalles, pelouse, chemins) est de la structure ; le reste dans « Decor ».
	if _place.size == Vector2.ZERO:
		return
	var cx := _place.get_center().x
	var cz := _place.get_center().y
	var dalle := _mat(Charte.DALLE, 0.92)
	var bord := _boite(_decor, Vector3(_place.size.x, 0.03, _place.size.y), Vector3(cx, 0.012, cz), dalle)
	bord.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var pelouse := _boite(_decor, Vector3(_place.size.x - 2.0, 0.04, _place.size.y - 2.0), Vector3(cx, 0.02, cz),
		_mat(Charte.PELOUSE_CLAIRE, 1.0))
	pelouse.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Chemins en croix : vers chaque rue (est), et d'un bout à l'autre de la place.
	for r in _rues:
		var zr: float = float(_rues[r])
		var c := _boite(_decor, Vector3(_place.end.x - cx, 0.05, 1.4), Vector3((cx + _place.end.x) / 2.0, 0.025, zr), dalle)
		c.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var axe := _boite(_decor, Vector3(1.4, 0.05, _place.size.y - 1.0), Vector3(cx, 0.025, cz), dalle)
	axe.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var rond := _cylindre(_decor, 3.2, 3.2, 0.05, Vector3(cx, 0.027, cz), dalle, Vector3.ZERO, 36)
	rond.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Fontaine : vasque de pierre, eau, colonne, jet (animé : décoratif).
	var pierre := _mat(Color("#bdb4a3"), 0.85)
	_cylindre(_ornements, 1.8, 1.9, 0.55, Vector3(cx, 0.28, cz), pierre, Vector3.ZERO, 28)
	var eau := Personnage.matiere(Charte.EAU, 0.15, 0.1)
	_cylindre(_ornements, 1.58, 1.58, 0.06, Vector3(cx, 0.52, cz), eau, Vector3.ZERO, 28)
	_cylindre(_ornements, 0.22, 0.3, 1.4, Vector3(cx, 0.95, cz), pierre, Vector3.ZERO, 12)
	_cylindre(_ornements, 0.65, 0.25, 0.22, Vector3(cx, 1.7, cz), pierre, Vector3.ZERO, 16)
	var jet_mat := StandardMaterial3D.new()
	jet_mat.albedo_color = Color(Charte.EAU.lightened(0.45), 0.6)
	jet_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	jet_mat.roughness = 0.1
	var jet := _cylindre(_ornements, 0.05, 0.13, 1.0, Vector3(cx, 2.3, cz), jet_mat, Vector3.ZERO, 8)
	jet.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_animes.append({"noeud": jet, "type": "jet", "base": jet.position})
	# Mât et drapeau (aux couleurs du campus, aucune couleur de sens).
	var mat_pos := Vector3(cx - 3.2, 0, cz - _place.size.y * 0.28)
	_cylindre(_ornements, 0.07, 0.09, 7.5, mat_pos + Vector3(0, 3.75, 0), _mat(Color("#d7d9dc"), 0.4), Vector3.ZERO, 8)
	_cylindre(_ornements, 0.32, 0.38, 0.28, mat_pos + Vector3(0, 0.14, 0), pierre, Vector3.ZERO, 10)
	var drapeau := Node3D.new()
	drapeau.position = mat_pos + Vector3(0.07, 6.85, 0)
	_ornements.add_child(drapeau)
	_boite(drapeau, Vector3(2.0, 1.2, 0.03), Vector3(1.0, 0, 0), _mat(Color("#27344d"), 0.8))
	_boite(drapeau, Vector3(2.0, 0.24, 0.035), Vector3(1.0, 0, 0), _mat(Color("#f1ead8"), 0.8))
	_animes.append({"noeud": drapeau, "type": "drapeau", "base": drapeau.rotation})
	# Panneau d'affichage, tourné vers les rues : liège et feuilles claires.
	var tableau := Vector3(cx + 2.4, 0, cz + _place.size.y * 0.3)
	var support := Node3D.new()
	support.position = tableau
	support.rotation.y = deg_to_rad(20)
	_ornements.add_child(support)
	for cote in [-1.0, 1.0]:
		_cylindre(support, 0.05, 0.05, 2.0, Vector3(cote * 1.0, 1.0, 0), _mat(Charte.METAL, 0.5), Vector3.ZERO, 6)
	_boite(support, Vector3(2.2, 1.2, 0.08), Vector3(0, 1.5, 0), _mat(Color("#a0714c"), 0.9))
	var feuilles := [Color("#f4f1e8"), Color("#efe4c8"), Color("#e9edf1"), Color("#f4f1e8")]
	for i in 4:
		_boite(support, Vector3(0.38, 0.46, 0.01), Vector3(-0.72 + i * 0.48, 1.5 + (0.14 if i % 2 else -0.1), 0.05),
			_mat(feuilles[i], 0.9), Vector3(0, 0, deg_to_rad(-4 + 3 * i)))
	# Bancs autour de la fontaine, tournés vers elle.
	for k in 4:
		var angle := PI / 4.0 + k * PI / 2.0
		_banc(Vector3(cx + cos(angle) * 4.1, 0, cz + sin(angle) * 4.1), -angle - PI / 2.0)


func _banc(p: Vector3, angle: float) -> void:
	var bois := _mat(Charte.BOIS, 0.8)
	var b := Node3D.new()
	b.position = p
	b.rotation.y = angle
	_ornements.add_child(b)
	_boite(b, Vector3(1.5, 0.08, 0.42), Vector3(0, 0.44, 0), bois)
	_boite(b, Vector3(1.5, 0.38, 0.06), Vector3(0, 0.7, -0.2), bois)
	for cote in [-1.0, 1.0]:
		_boite(b, Vector3(0.06, 0.44, 0.38), Vector3(cote * 0.65, 0.22, 0), _mat(Charte.METAL, 0.5))


func _identite(g: String, c: Vector3) -> void:
	## Ce qui fait reconnaître chaque lieu, dans le nœud « Decor » (aucune donnée) :
	## posé au bord du parvis ou sur la façade, hors des places des étudiants.
	var avant := c.z + PROFONDEUR / 2.0
	var bois := _mat(Charte.BOIS, 0.8)
	var metal := _mat(Charte.METAL, 0.5)
	match g:
		"atelier_design":
			for k in [[-4.75, 0.9, 25.0], [4.75, 1.2, -30.0]]:
				_chevalet(Vector3(c.x + k[0], 0, avant + k[1]), deg_to_rad(k[2]))
		"asso_sportive":
			var sphere := MeshInstance3D.new()
			var sm := SphereMesh.new()
			sm.radius = 0.24
			sm.height = 0.48
			sphere.mesh = sm
			sphere.material_override = _mat(Color("#f4f4f2"), 0.6)
			sphere.position = Vector3(c.x - 4.3, 0.24, avant + 5.0)
			_ornements.add_child(sphere)
			for i in 3:
				var tache := MeshInstance3D.new()
				var ts := SphereMesh.new()
				ts.radius = 0.08
				ts.height = 0.16
				tache.mesh = ts
				tache.material_override = _mat(Color("#2b2730"), 0.6)
				tache.position = sphere.position + Vector3(0.2 * cos(i * 2.1), 0.12 + 0.06 * i, 0.2 * sin(i * 2.1))
				_ornements.add_child(tache)
			# Petit but : deux poteaux, une barre, un filet sombre.
			var but := Node3D.new()
			but.position = Vector3(c.x - 5.0, 0, avant + 3.6)
			but.rotation.y = PI / 2.0
			_ornements.add_child(but)
			var blanc := _mat(Color("#f4f4f2"), 0.5)
			for cote in [-1.0, 1.0]:
				_cylindre(but, 0.05, 0.05, 1.1, Vector3(cote * 0.8, 0.55, 0), blanc, Vector3.ZERO, 6)
			_cylindre(but, 0.05, 0.05, 1.7, Vector3(0, 1.1, 0), blanc, Vector3(0, 0, PI / 2.0), 6)
			var filet := StandardMaterial3D.new()
			filet.albedo_color = Color(0.15, 0.15, 0.18, 0.35)
			filet.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			_boite(but, Vector3(1.6, 1.05, 0.02), Vector3(0, 0.55, -0.45), filet)
		"club_humour":
			# Deux masques de théâtre sur la façade, de part et d'autre de l'oculus.
			for k in [[-1.7, 1.0, Color("#f2ead6")], [1.7, -1.0, Color("#d8c27a")]]:
				_masque(Vector3(c.x + k[0], 3.55, avant + 0.08), float(k[1]), k[2])
		"cafeteria":
			for cote in [-1.0, 1.0]:
				var t := Vector3(c.x + cote * 4.9, 0, avant + 2.2)
				for d in [-1.0, 1.0]:
					var chaise := Node3D.new()
					chaise.position = t + Vector3(d * 0.75, 0, 0)
					chaise.rotation.y = d * PI / 2.0
					_ornements.add_child(chaise)
					_boite(chaise, Vector3(0.42, 0.05, 0.42), Vector3(0, 0.45, 0), metal)
					_boite(chaise, Vector3(0.42, 0.45, 0.04), Vector3(0, 0.7, -0.2), metal)
					_cylindre(chaise, 0.03, 0.03, 0.45, Vector3(0, 0.22, 0), metal, Vector3.ZERO, 6)
			# Ardoise du menu, sur pied, au bord du parvis.
			var ardoise := Node3D.new()
			ardoise.position = Vector3(c.x + 4.3, 0, avant + 5.3)
			ardoise.rotation.y = deg_to_rad(-20)
			_ornements.add_child(ardoise)
			for sens in [-1.0, 1.0]:
				_boite(ardoise, Vector3(0.6, 0.9, 0.04), Vector3(0, 0.45, sens * 0.12), _mat(Color("#2c3030"), 0.9),
					Vector3(sens * deg_to_rad(12), 0, 0))
		"residence_a", "residence_b":
			# Plaque au-dessus de l'entrée, jardinières aux balcons, vélos garés.
			var plaque := _boite(_ornements, Vector3(2.6, 0.42, 0.06), Vector3(c.x, 2.45, avant + 0.07), _mat(Color("#2f3542"), 0.6))
			plaque.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var texte := Label3D.new()
			texte.text = "RÉSIDENCE " + ("A" if g == "residence_a" else "B")
			if police:
				texte.font = police
			texte.font_size = 40
			texte.pixel_size = 0.0045
			texte.modulate = Color("#f1ead8")
			texte.outline_size = 0
			texte.position = Vector3(c.x, 2.45, avant + 0.11)
			texte.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_ornements.add_child(texte)
			for etage in [1, 2]:
				for i in 3:
					var y: float = 0.75 + etage * 2.1 + 0.18
					_boite(_ornements, Vector3(0.8, 0.22, 0.25), Vector3(c.x - 2.4 + i * 2.4, y, avant + 0.85), _mat(Color("#6a4a36"), 0.9))
					var fl := MeshInstance3D.new()
					var fm := SphereMesh.new()
					fm.radius = 0.22
					fm.height = 0.3
					fl.mesh = fm
					fl.material_override = _mat(Color("#e8a7b6") if (i + etage) % 2 == 0 else Color("#f3efe6"), 0.9)
					fl.position = Vector3(c.x - 2.4 + i * 2.4, y + 0.2, avant + 0.85)
					_ornements.add_child(fl)
			for k in 2:
				_velo(Vector3(c.x + 4.0 + k * 0.55, 0, avant + 4.9), deg_to_rad(90.0), Color("#3f5a4a") if k == 0 else Color("#55565d"))


func _panneau_fleche(p: Vector3) -> void:
	## Panneau fléché de carrefour, sans texte : un repère du décor.
	var bois := _mat(Charte.BOIS.lightened(0.1), 0.8)
	_cylindre(_ornements, 0.06, 0.07, 2.4, p + Vector3(0, 1.2, 0), _mat(Charte.METAL, 0.5), Vector3.ZERO, 6)
	for k in [[2.1, 0.6], [1.75, -0.9], [1.4, 2.2]]:
		var f := Node3D.new()
		f.position = p + Vector3(0, k[0], 0)
		f.rotation.y = k[1]
		_ornements.add_child(f)
		_boite(f, Vector3(0.9, 0.22, 0.05), Vector3(0.45, 0, 0), bois)
		_prisme(f, Vector3(0.24, 0.22, 0.05), Vector3(0.99, 0, 0), bois, Vector3(0, 0, -PI / 2.0))


func _chevalet(p: Vector3, angle: float) -> void:
	var ch := Node3D.new()
	ch.position = p
	ch.rotation.y = angle
	_ornements.add_child(ch)
	var bois := _mat(Charte.BOIS.lightened(0.15), 0.8)
	for k in [[-0.3, 0.12], [0.3, 0.12], [0.0, -0.35]]:
		_cylindre(ch, 0.03, 0.035, 1.75, Vector3(k[0], 0.85, k[1]), bois,
			Vector3(deg_to_rad(-8 if k[1] > 0 else 14), 0, deg_to_rad(-6 * signf(k[0]))), 6)
	_boite(ch, Vector3(0.82, 0.66, 0.04), Vector3(0, 1.25, 0.16), _mat(Color("#f2ece0"), 0.9), Vector3(deg_to_rad(-8), 0, 0))
	# Une esquisse en tons de crayon : aucune couleur de sens.
	_boite(ch, Vector3(0.36, 0.22, 0.01), Vector3(-0.12, 1.32, 0.185), _mat(Color("#6d655c"), 0.9), Vector3(deg_to_rad(-8), 0, 0.3))
	_boite(ch, Vector3(0.2, 0.2, 0.01), Vector3(0.18, 1.14, 0.18), _mat(Color("#a39888"), 0.9), Vector3(deg_to_rad(-8), 0, -0.2))
	_boite(ch, Vector3(0.7, 0.04, 0.08), Vector3(0, 0.9, 0.2), bois)


func _masque(p: Vector3, humeur: float, couleur: Color) -> void:
	## Un masque de théâtre (comédie : humeur 1, tragédie : -1), plaqué en façade.
	var m := Node3D.new()
	m.position = p
	m.rotation.z = 0.18 * humeur
	_ornements.add_child(m)
	var visage := MeshInstance3D.new()
	var vm := SphereMesh.new()
	vm.radius = 0.4
	vm.height = 0.9
	visage.mesh = vm
	visage.scale = Vector3(1.0, 1.0, 0.25)
	visage.material_override = _mat(couleur, 0.5)
	m.add_child(visage)
	var noir := _mat(Color("#2b2730"), 0.6)
	for cote in [-1.0, 1.0]:
		_boite(m, Vector3(0.18, 0.08, 0.04), Vector3(cote * 0.15, 0.12, 0.1), noir, Vector3(0, 0, cote * 0.3 * humeur))
	for k in 3:
		var dx := (k - 1) * 0.11
		var dy := -0.2 + (0.04 if k != 1 else -0.03) * humeur
		_boite(m, Vector3(0.12, 0.05, 0.04), Vector3(dx, dy, 0.1), noir, Vector3(0, 0, (k - 1) * 0.45 * humeur))


func _velo(p: Vector3, angle: float, couleur: Color) -> void:
	var v := Node3D.new()
	v.position = p
	v.rotation.y = angle
	_ornements.add_child(v)
	var noir := _mat(Color("#232327"), 0.7)
	for cote in [-1.0, 1.0]:
		var roue := MeshInstance3D.new()
		var t := TorusMesh.new()
		t.inner_radius = 0.26
		t.outer_radius = 0.31
		t.rings = 16
		t.ring_segments = 4
		roue.mesh = t
		roue.material_override = noir
		roue.rotation = Vector3(0, 0, PI / 2.0)
		roue.position = Vector3(0, 0.31, cote * 0.5)
		v.add_child(roue)
	var cadre := _mat(couleur, 0.5)
	_boite(v, Vector3(0.05, 0.05, 0.85), Vector3(0, 0.55, 0), cadre, Vector3(deg_to_rad(-10), 0, 0))
	_boite(v, Vector3(0.05, 0.4, 0.05), Vector3(0, 0.52, -0.2), cadre)
	_boite(v, Vector3(0.45, 0.04, 0.04), Vector3(0, 0.82, 0.38), noir)
	_boite(v, Vector3(0.16, 0.05, 0.24), Vector3(0, 0.75, -0.22), noir)


func _libre(p: Vector3, marge := 0.6) -> bool:
	## Un élément de décor ne se pose ni sur un bâtiment, ni sur un parvis, ni
	## sur une rue ou une allée : il ne gêne jamais la lecture des étudiants.
	for g in _centres:
		var c: Vector3 = _centres[g]
		if absf(p.x - c.x) < 5.2 + marge and p.z > c.z - PROFONDEUR / 2.0 - marge \
				and p.z < c.z + PROFONDEUR / 2.0 + PARVIS + marge:
			return false
	if _place.grow(marge).has_point(Vector2(p.x, p.z)):
		return false
	for r in _rues:
		if absf(p.z - float(_rues[r])) < LARGEUR_RUE / 2.0 + marge:
			return false
	for x in _allees:
		if absf(p.x - float(x)) < LARGEUR_ALLEE / 2.0 + marge:
			return false
	return true


func _vegetation_et_mobilier(xmin: float, xmax: float, zmin: float, zmax: float) -> void:
	var hasard := RandomNumberGenerator.new()
	hasard.seed = 20261212        # décor fixe : le même à chaque lancement
	var troncs := []
	var houppiers := []
	var sapins := []
	var buissons := []
	var lampadaires := []
	var lanternes := []
	var bancs := []
	var dossiers := []
	var fleurs := []
	# Arbres : derrière les bâtiments et tout autour du campus.
	var candidats := []
	for g in _centres:
		var c: Vector3 = _centres[g]
		for dx in [-4.0, 0.0, 4.0]:
			candidats.append(c + Vector3(dx + hasard.randf_range(-0.6, 0.6), 0,
				-PROFONDEUR / 2.0 - 2.6 + hasard.randf_range(-0.5, 0.5)))
	var x := _place.position.x - 4.0
	while x <= xmax + 6.0:
		candidats.append(Vector3(x, 0, zmin - 4.0 + hasard.randf_range(-1, 1)))
		candidats.append(Vector3(x, 0, zmax + 4.0 + hasard.randf_range(-1, 1)))
		x += 5.5
	var z := zmin - 2.0
	while z <= zmax + 2.0:
		candidats.append(Vector3(_place.position.x - 3.0 + hasard.randf_range(-1, 1), 0, z))
		candidats.append(Vector3(xmax + 6.0 + hasard.randf_range(-1, 1), 0, z))
		z += 5.5
	for p in candidats:
		if not _libre(p, 1.2) or hasard.randf() < 0.45:
			continue   # 17/12 : moins d'arbres, la végétation ne domine plus
		var e := hasard.randf_range(0.85, 1.25)
		if hasard.randf() < 0.4:
			sapins.append(Transform3D(Basis().scaled(Vector3(e, e * 1.1, e)), p + Vector3(0, 1.7 * e, 0)))
			troncs.append(Transform3D(Basis().scaled(Vector3(0.8, 0.5, 0.8) * e), p + Vector3(0, 0.4 * e, 0)))
		else:
			troncs.append(Transform3D(Basis().scaled(Vector3.ONE * e), p + Vector3(0, 0.8 * e, 0)))
			houppiers.append(Transform3D(Basis().rotated(Vector3.UP, hasard.randf() * TAU)
				.scaled(Vector3(e, e * 0.85, e)), p + Vector3(0, 2.3 * e, 0)))
	# Buissons et massifs de fleurs aux angles des bâtiments.
	for g in _centres:
		var c: Vector3 = _centres[g]
		for cote in [-1.0, 1.0]:
			var p: Vector3 = c + Vector3(cote * 5.6, 0, PROFONDEUR / 2.0 - 0.6)
			buissons.append(Transform3D(Basis().scaled(Vector3(1.0, 0.75, 1.0) * hasard.randf_range(0.8, 1.1)), p + Vector3(0, 0.35, 0)))
			fleurs.append(Transform3D(Basis(), c + Vector3(cote * 5.6, 0.04, PROFONDEUR / 2.0 + 2.0)))
	# Lampadaires et bancs le long des rues, côté opposé aux bâtiments.
	for r in _rues:
		var zr: float = float(_rues[r]) + LARGEUR_RUE / 2.0 + 1.0
		var xl := _place.end.x + 1.5
		var i := 0
		while xl <= xmax + 3.0:
			var p := Vector3(xl, 0, zr)
			var pres_allee := false
			for xa in _allees:
				if absf(xl - float(xa)) < 1.8:
					pres_allee = true
			if not pres_allee:
				if i % 2 == 0:
					lampadaires.append(Transform3D(Basis(), p + Vector3(0, 1.6, 0)))
					lanternes.append(Transform3D(Basis(), p + Vector3(0, 3.25, 0)))
				else:
					bancs.append(Transform3D(Basis(), p + Vector3(0, 0.42, 0.2)))
					dossiers.append(Transform3D(Basis(), p + Vector3(0, 0.72, 0.42)))
			xl += 3.5
			i += 1
	var tronc := CylinderMesh.new()
	tronc.top_radius = 0.12; tronc.bottom_radius = 0.17; tronc.height = 1.6; tronc.radial_segments = 8
	var houppier := SphereMesh.new()
	houppier.radius = 1.15; houppier.height = 2.0; houppier.radial_segments = 10; houppier.rings = 6
	var sapin := CylinderMesh.new()
	sapin.top_radius = 0.0; sapin.bottom_radius = 1.0; sapin.height = 2.8; sapin.radial_segments = 9
	var buisson := SphereMesh.new()
	buisson.radius = 0.6; buisson.height = 1.0; buisson.radial_segments = 8; buisson.rings = 5
	var mat_lampadaire := CylinderMesh.new()
	mat_lampadaire.top_radius = 0.05; mat_lampadaire.bottom_radius = 0.07; mat_lampadaire.height = 3.2; mat_lampadaire.radial_segments = 6
	var lanterne := SphereMesh.new()
	lanterne.radius = 0.17; lanterne.height = 0.34; lanterne.radial_segments = 8; lanterne.rings = 4
	var assise := BoxMesh.new()
	assise.size = Vector3(1.6, 0.1, 0.45)
	var dossier := BoxMesh.new()
	dossier.size = Vector3(1.6, 0.45, 0.08)
	var massif := CylinderMesh.new()
	massif.top_radius = 0.9; massif.bottom_radius = 0.95; massif.height = 0.08; massif.radial_segments = 12
	_multi(tronc, _mat(Charte.TRONC, 0.9), troncs)
	_multi(houppier, _mat(Charte.FEUILLAGE, 0.95), houppiers)
	_multi(sapin, _mat(Charte.FEUILLAGE_SOMBRE, 0.95), sapins)
	_multi(buisson, _mat(Charte.FEUILLAGE.lightened(0.1), 0.95), buissons)
	_multi(mat_lampadaire, _mat(Charte.METAL, 0.5), lampadaires)
	_multi(lanterne, _mat(Color("#ffe1a8"), 0.3, 0.8), lanternes, false)
	_multi(assise, _mat(Charte.BOIS, 0.8), bancs)
	_multi(dossier, _mat(Charte.BOIS, 0.8), dossiers)
	_multi(massif, _mat(PELOUSE.darkened(0.08), 0.9), fleurs, false)
	# Mobilier étudiant (P3) : râteliers à vélos aux angles des rues, panneaux
	# fléchés aux carrefours des allées. Décor fixe, sans donnée.
	var poses_arceaux := []
	for r in _rues:
		var zr: float = float(_rues[r]) - LARGEUR_RUE / 2.0 - 0.7
		for k in range(1, _allees.size() - 1):
			var xa: float = float(_allees[k]) + LARGEUR_ALLEE / 2.0 + 0.5
			for i in 3:
				poses_arceaux.append(Transform3D(Basis(Vector3.RIGHT, PI / 2.0).rotated(Vector3.UP, PI / 2.0),
					Vector3(xa + i * 0.45, 0.35, zr)))
	var arceau := TorusMesh.new()
	arceau.inner_radius = 0.3
	arceau.outer_radius = 0.35
	arceau.rings = 12
	arceau.ring_segments = 4
	_multi(arceau, _mat(Color("#9aa0a8"), 0.4), poses_arceaux)
	for r in _rues:
		for k in range(1, _allees.size() - 1, 2):
			_panneau_fleche(Vector3(float(_allees[k]) - LARGEUR_ALLEE / 2.0 - 0.5, 0,
				float(_rues[r]) + LARGEUR_RUE / 2.0 + 0.6))


func _batiment(g: String, c: Vector3) -> void:
	## Un bâtiment par groupe, de forme reconnaissable. Décor statique.
	var accent: Color = HABITS.get(g, Color("#7d6b5a"))
	var vitrage := _mat(Color("#2b3a4a"), 0.1, 0.0)
	var vitrage_chaud := Personnage.matiere(Color("#ffd9a0"), 0.35, 0.1)
	var avant := PROFONDEUR / 2.0
	var largeur := 8.0
	var hauteur := 4.0
	match g:
		"atelier_design":
			largeur = 8.5
			hauteur = 4.4
			_boite(_batiments, Vector3(largeur, hauteur, PROFONDEUR), c + Vector3(0, hauteur / 2, 0), _mat(Color("#9c5a40")))
			_boite(_batiments, Vector3(largeur + 0.2, 0.5, PROFONDEUR + 0.2), c + Vector3(0, 0.25, 0), _mat(Color("#5c4a42")))
			# Toit en sheds : trois dents, verrières tournées vers le nord.
			for i in 3:
				var z := c.z - avant + PROFONDEUR / 6.0 + i * PROFONDEUR / 3.0
				_prisme(_batiments, Vector3(PROFONDEUR / 3.0, 1.3, largeur), Vector3(c.x, hauteur + 0.65, z),
					_mat(Color("#4b4f57"), 0.7), Vector3(0, PI / 2, 0))
			for i in 3:
				_boite(_batiments, Vector3(1.7, 2.4, 0.06), c + Vector3((i - 1) * 2.5, 2.2, avant + 0.03), vitrage_chaud)
		"cafeteria":
			hauteur = 3.2
			_boite(_batiments, Vector3(largeur, hauteur, PROFONDEUR), c + Vector3(0, hauteur / 2, 0), _mat(Color("#e7d6b2")))
			_boite(_batiments, Vector3(largeur + 0.3, 0.35, PROFONDEUR + 0.3), c + Vector3(0, hauteur + 0.17, 0), _mat(Color("#a7907a")))
			_boite(_batiments, Vector3(largeur - 1.6, 1.4, 0.06), c + Vector3(0, 1.5, avant + 0.03), vitrage_chaud)
			# Store rayé au-dessus de la vitrine.
			for i in 8:
				var bande := Color("#5f7282") if i % 2 == 0 else Color("#f3ece0")   # aucune couleur de sens
				_boite(_batiments, Vector3(largeur / 8.0, 0.05, 1.3),
					c + Vector3(-largeur / 2.0 + largeur / 16.0 + i * largeur / 8.0, 2.55, avant + 0.6),
					_mat(bande, 0.8), Vector3(deg_to_rad(18), 0, 0))
			# Terrasse : deux tables et leurs parasols, de part et d'autre du parvis.
			for cote in [-1.0, 1.0]:
				var t := c + Vector3(cote * 4.9, 0, avant + 2.2)
				_cylindre(_batiments, 0.45, 0.45, 0.05, t + Vector3(0, 0.75, 0), _mat(Color("#f3ece0")))
				_cylindre(_batiments, 0.04, 0.04, 2.2, t + Vector3(0, 1.1, 0), _mat(Color("#3a3d44"), 0.5), Vector3.ZERO, 6)
				_cylindre(_batiments, 0.02, 1.2, 0.45, t + Vector3(0, 2.25, 0), _mat(Color("#f1ead8")), Vector3.ZERO, 8)
		"asso_sportive":
			largeur = 9.5
			hauteur = 3.6
			_boite(_batiments, Vector3(largeur, hauteur, PROFONDEUR), c + Vector3(0, hauteur / 2, 0), _mat(Color("#8fa0ae")))
			_boite(_batiments, Vector3(largeur + 0.05, 0.3, PROFONDEUR + 0.05), c + Vector3(0, 2.6, 0), _mat(accent))
			# Toit en berceau : un demi-cylindre couché.
			var toit := _cylindre(_batiments, PROFONDEUR / 2.0, PROFONDEUR / 2.0, largeur + 0.2,
				c + Vector3(0, hauteur, 0), _mat(Color("#c9ced3"), 0.4, 0.0), Vector3(0, 0, PI / 2), 20)
			toit.scale = Vector3(0.55, 1.0, 1.0)
			_boite(_batiments, Vector3(3.2, 2.4, 0.08), c + Vector3(0, 1.2, avant + 0.04), _mat(Color("#d9dde0"), 0.5))
			# Panier de basket sur le côté.
			var panier := c + Vector3(largeur / 2.0 + 1.0, 0, avant + 1.0)
			_cylindre(_batiments, 0.06, 0.08, 3.0, panier + Vector3(0, 1.5, 0), _mat(Color("#3a3d44"), 0.5), Vector3.ZERO, 6)
			_boite(_batiments, Vector3(1.1, 0.75, 0.06), panier + Vector3(0, 3.0, 0.15), _mat(Color("#f3f3f3")))
			var cercle := MeshInstance3D.new()
			var tore := TorusMesh.new()
			tore.inner_radius = 0.2; tore.outer_radius = 0.24
			cercle.mesh = tore
			cercle.position = panier + Vector3(0, 2.75, 0.45)
			cercle.material_override = _mat(Color("#7a3b2e"), 0.6)
			_batiments.add_child(cercle)
		"residence_a", "residence_b":
			hauteur = 6.6 if g == "residence_a" else 7.2
			var facade := Color("#d4b37e") if g == "residence_a" else Color("#7f90a6")
			_boite(_batiments, Vector3(largeur, hauteur, PROFONDEUR), c + Vector3(0, hauteur / 2, 0), _mat(facade))
			for etage in 3:
				for i in 4:
					_boite(_batiments, Vector3(0.85, 1.05, 0.06),
						c + Vector3((i - 1.5) * 1.8, 1.4 + etage * 2.1, avant + 0.03), vitrage_chaud)
				if etage > 0:
					_boite(_batiments, Vector3(largeur - 1.0, 0.1, 0.7), c + Vector3(0, 0.75 + etage * 2.1, avant + 0.35), _mat(Color("#e9e4da")))
					_boite(_batiments, Vector3(largeur - 1.0, 0.5, 0.05), c + Vector3(0, 1.0 + etage * 2.1, avant + 0.68), _mat(accent, 0.6))
			if g == "residence_a":
				_prisme(_batiments, Vector3(PROFONDEUR + 0.5, 1.9, largeur + 0.5), c + Vector3(0, hauteur + 0.95, 0),
					_mat(Color("#8a3d2b"), 0.7), Vector3(0, PI / 2, 0))
			else:
				_boite(_batiments, Vector3(largeur + 0.3, 0.3, PROFONDEUR + 0.3), c + Vector3(0, hauteur + 0.15, 0), _mat(Color("#4d5563")))
				_boite(_batiments, Vector3(2.0, 1.4, 2.0), c + Vector3(-2.2, hauteur + 1.0, -0.8), _mat(Color("#6b7686")))
				for i in 3:
					_boite(_batiments, Vector3(1.2, 0.05, 1.8), c + Vector3(1.0 + i * 1.3, hauteur + 0.6, 0.3),
						_mat(Color("#1f2c4a"), 0.25), Vector3(deg_to_rad(-25), 0, 0))
		"club_humour":
			largeur = 7.5
			hauteur = 4.3
			_boite(_batiments, Vector3(largeur, hauteur, PROFONDEUR), c + Vector3(0, hauteur / 2, 0), _mat(Color("#a8708a")))
			# Fronton triangulaire au-dessus de la façade, comme un petit théâtre.
			_prisme(_batiments, Vector3(largeur + 0.3, 1.6, 0.5), c + Vector3(0, hauteur + 0.8, avant - 0.2), _mat(Color("#7d4a63")))
			_prisme(_batiments, Vector3(PROFONDEUR, 1.6, largeur), c + Vector3(0, hauteur + 0.8, -0.2),
				_mat(Color("#5e3a4c"), 0.7), Vector3(0, PI / 2, 0))
			# Marquise lumineuse et oculus.
			_boite(_batiments, Vector3(largeur - 1.5, 0.4, 0.35), c + Vector3(0, 2.6, avant + 0.2),
				Personnage.matiere(Color("#ffd27a"), 1.1, 0.3))
			_cylindre(_batiments, 0.55, 0.55, 0.08, c + Vector3(0, 3.6, avant + 0.05), vitrage_chaud, Vector3(PI / 2, 0, 0), 20)
		_:
			var palette := [Color("#b9a58c"), Color("#9aa98f"), Color("#a597b3")]
			_boite(_batiments, Vector3(largeur, hauteur, PROFONDEUR), c + Vector3(0, hauteur / 2, 0),
				_mat(palette[_rep.groupes.find(g) % palette.size()]))
			_prisme(_batiments, Vector3(PROFONDEUR + 0.4, 1.5, largeur + 0.4), c + Vector3(0, hauteur + 0.75, 0),
				_mat(Color("#5b4f48"), 0.7), Vector3(0, PI / 2, 0))
	# Porte de la couleur du groupe, et le parvis devant.
	_boite(_batiments, Vector3(1.15, 2.1, 0.08), c + Vector3(0, 1.05, avant + 0.05), _mat(accent.darkened(0.2), 0.6))
	var parvis := _boite(_batiments, Vector3(9.4, 0.05, PARVIS), c + Vector3(0, 0.025, avant + PARVIS / 2.0), _mat(PAVE, 0.9))
	parvis.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_boites[g] = AABB(c + Vector3(-largeur / 2.0, 0, -PROFONDEUR / 2.0), Vector3(largeur, hauteur + 1.5, PROFONDEUR))
	# Nom, effectif et sens du groupe : étiquette 2D dessinée par main.gd au-dessus
	# du toit (etiquettes_ecran), sur fond sombre, jamais coupée par le bandeau.


func _etiquette(texte: String, taille: int, couleur: Color) -> Label3D:
	var l := Label3D.new()
	l.text = texte
	if police:
		l.font = police
	l.font_size = taille
	# Taille fixe à l'écran : lisible en vue d'ensemble comme de près.
	l.fixed_size = true
	l.pixel_size = 0.0003
	l.set_meta("pixel_base", 0.0003)
	l.modulate = Color("#fbfaf7")
	l.outline_size = 14
	l.outline_modulate = Color(couleur, 0.95)
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return l


func _construire_chemins() -> void:
	## Le réseau entre groupes : un sentier de dalles par paire de groupes reliée
	## par des liens faibles, plus large quand ils sont nombreux (le nombre est
	## dans la fiche du bâtiment). Cloisonné : aucun sentier. Visible en vue
	## réseau (L) seulement : tracé droit, il passe sous des bâtiments et ne doit
	## pas se lire comme un chemin du campus.
	for c in _chemins.get_children():
		c.queue_free()
	var pierre := _mat(Color("#e6dcc4"), 0.9)
	for cle in _rep.ponts:
		var g: PackedStringArray = (cle as String).split("|")
		if not (_centres.has(g[0]) and _centres.has(g[1])) or g[0] == g[1]:
			continue
		var a: Vector3 = _centres[g[0]] + Vector3(0, 0, PROFONDEUR / 2.0 + PARVIS * 0.5)
		var b: Vector3 = _centres[g[1]] + Vector3(0, 0, PROFONDEUR / 2.0 + PARVIS * 0.5)
		var n := int(_rep.ponts[cle])
		var s := _boite(_chemins, Vector3(0.25 + 0.12 * n, 0.03, a.distance_to(b)),
			(a + b) / 2.0 + Vector3(0, 0.045, 0), pierre, Vector3(0, atan2(b.x - a.x, b.z - a.z), 0))
		s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


# ------------------------------------------------------------------ caméra


func _placer_camera() -> void:
	_poser(_c_cible, _c_lacet, _c_tangage, _c_distance)
	var h := 2.0 * _c_distance * tan(deg_to_rad(_camera.fov / 2.0))
	_camera.h_offset = _c_decalage.x * h
	_camera.v_offset = _c_decalage.y * h


func _poser(cible: Vector3, lacet: float, tangage: float, distance: float) -> void:
	## Orthographique : la « distance » règle la hauteur du champ (même cadre
	## qu'en perspective à cette distance) ; la caméra recule assez pour ne rien
	## couper. Perspective : la caméra est à cette distance de sa cible.
	var dir := Vector3(sin(lacet) * cos(tangage), sin(tangage), cos(lacet) * cos(tangage))
	if orthographique:
		_camera.size = 2.0 * distance * tan(deg_to_rad(_camera.fov / 2.0))
		_camera.look_at_from_position(cible + dir * maxf(distance, 150.0), cible, Vector3.UP)
	else:
		_camera.look_at_from_position(cible + dir * distance, cible, Vector3.UP)


func basculer_projection() -> void:
	orthographique = not orthographique
	_camera.projection = Camera3D.PROJECTION_ORTHOGONAL if orthographique \
		else Camera3D.PROJECTION_PERSPECTIVE
	_ajuster_etiquettes()
	_placer_camera()
	_reveiller()


func _ajuster_etiquettes() -> void:
	## Même taille à l'écran pour les noms de bâtiments et les prénoms, quelle que
	## soit la projection (voir FACTEUR_ORTHO).
	var f := FACTEUR_ORTHO if orthographique else 1.0
	var liste: Array = []
	if _batiments:
		liste.append_array(_batiments.get_children())
	for id in _perso:
		liste.append(_perso[id].nom)
	for n in liste:
		if n is Label3D and n.has_meta("pixel_base"):
			(n as Label3D).pixel_size = float(n.get_meta("pixel_base")) * f


func _zone_vp() -> Rect2:
	## La zone utile en pixels du viewport (toute la vue si zone_utile est vide).
	var taille := Vector2(_vp.size)
	if zone_utile.size == Vector2.ZERO:
		return Rect2(Vector2.ZERO, taille)
	return Rect2(zone_utile.position * _echelle, zone_utile.size * _echelle).intersection(
		Rect2(Vector2.ZERO, taille))


func _emprise_ecran() -> Rect2:
	## Ce qu'il faut voir, projeté : l'emprise utile du campus, plus la place des
	## étiquettes 2D au-dessus des toits (HAUT_ETIQUETTE pixels logiques).
	var boite := Rect2(_camera.unproject_position(_campus.get_endpoint(0)), Vector2.ZERO)
	for i in 8:
		boite = boite.expand(_camera.unproject_position(_campus.get_endpoint(i)))
	for g in _boites:
		var b: AABB = _boites[g]
		var p := _camera.unproject_position(Vector3(b.get_center().x, b.end.y + 0.4, b.get_center().z))
		boite = boite.expand(p - Vector2(0, HAUT_ETIQUETTE * _echelle))
	return boite


func _cadrer() -> void:
	## Vue d'ensemble : plongée à 40°, orientée à 18°, et le cadre le plus serré
	## qui fait tenir l'emprise utile du campus ET ses étiquettes dans la zone
	## utile, avec une marge ; puis le cadre est recentré sur cette zone par un
	## décalage d'objectif (h_offset, v_offset), sans tourner la caméra.
	if _camera == null or not _camera.is_inside_tree() or _campus.size == Vector3.ZERO:
		return
	_suivi = false
	_cible = _campus.get_center() * Vector3(1, 0, 1)
	_lacet = deg_to_rad(LACET)
	_tangage = deg_to_rad(TANGAGE)
	var zone := _zone_vp()
	var garde := _camera.global_transform
	var garde_taille := _camera.size
	var garde_h := _camera.h_offset
	var garde_v := _camera.v_offset
	_camera.h_offset = 0.0
	_camera.v_offset = 0.0
	var d := 12.0
	var emprise := Rect2()
	while d < 260.0:
		_poser(_cible, _lacet, _tangage, d)
		var derriere := false
		for i in 8:
			if _camera.is_position_behind(_campus.get_endpoint(i)):
				derriere = true
		if not derriere:
			emprise = _emprise_ecran()
			if emprise.size.x <= zone.size.x * 0.96 and emprise.size.y <= zone.size.y * 0.95:
				break
		d += 0.5
	var ecart := zone.get_center() - emprise.get_center()
	_decalage = Vector2(-ecart.x, ecart.y) / maxf(1.0, float(_vp.size.y))
	_camera.global_transform = garde
	_camera.size = garde_taille
	_camera.h_offset = garde_h
	_camera.v_offset = garde_v
	_distance = d
	if _premier_cadrage:
		_premier_cadrage = false
		_c_cible = _cible
		_c_lacet = _lacet
		_c_tangage = _tangage
		_c_distance = _distance
		_c_decalage = _decalage
		_placer_camera()
	_reveiller()


func touche(event: InputEventKey) -> bool:
	## Touches de caméra, transmises par la scène principale quand cette vue
	## est affichée. Renvoie vrai si la touche est prise ici.
	var droite := Vector3(cos(_lacet), 0, -sin(_lacet))
	var avant := Vector3(-sin(_lacet), 0, -cos(_lacet))
	var pas := _distance * 0.08
	match event.physical_keycode:
		KEY_W:
			_cible += avant * pas
		KEY_S:
			_cible -= avant * pas
		KEY_A:
			_cible -= droite * pas
		KEY_D:
			_cible += droite * pas
		KEY_Q:
			_lacet += deg_to_rad(12)
		KEY_E:
			_lacet -= deg_to_rad(12)
		_:
			match event.keycode:
				KEY_PAGEUP:
					_tangage = clampf(_tangage + deg_to_rad(6), deg_to_rad(12), deg_to_rad(85))
				KEY_PAGEDOWN:
					_tangage = clampf(_tangage - deg_to_rad(6), deg_to_rad(12), deg_to_rad(85))
				KEY_PLUS, KEY_EQUAL, KEY_KP_ADD:
					_distance = clampf(_distance * 0.85, 5.0, 220.0)
				KEY_MINUS, KEY_KP_SUBTRACT:
					_distance = clampf(_distance * 1.15, 5.0, 220.0)
				KEY_C:
					_cadrer()
				KEY_O:
					basculer_projection()
				KEY_I:
					tous_les_noms = not tous_les_noms
					_vu.clear()
				KEY_F:
					suivre(not _suivi)
				_:
					return false
	if event.physical_keycode in [KEY_W, KEY_S, KEY_A, KEY_D]:
		_suivi = false
	_reveiller()
	return true


func suivre(oui: bool) -> void:
	## Suivre l'étudiant sélectionné : la caméra garde son angle et le recentre.
	_suivi = oui and _perso.has(selection)
	if _suivi:
		_distance = minf(_distance, 18.0)
	_reveiller()


func etat_camera() -> Dictionary:
	return {"cible": _cible, "lacet": rad_to_deg(_lacet), "tangage": rad_to_deg(_tangage),
		"distance": _distance, "suivi": _suivi, "orthographique": orthographique}


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and interface.is_valid():
		var bi := event as InputEventMouseButton
		if bi.pressed and bi.button_index == MOUSE_BUTTON_LEFT:
			_appui_interface = false
		# Position de l'événement (pas celle du curseur) dans le repère de la scène.
		var ou: Vector2 = get_global_transform() * bi.position
		if (bi.pressed or _appui_interface) and interface.call(bi, ou):
			_appui_interface = bi.pressed and bi.button_index == MOUSE_BUTTON_LEFT
			accept_event()
			return
		if not bi.pressed and bi.button_index == MOUSE_BUTTON_LEFT:
			_appui_interface = false
	if event is InputEventMouseMotion and _appui_interface:
		accept_event()
		return
	if event is InputEventMouseButton:
		var b := event as InputEventMouseButton
		if b.button_index == MOUSE_BUTTON_WHEEL_UP and b.pressed:
			_distance = clampf(_distance * 0.9, 5.0, 220.0)
			_reveiller()
		elif b.button_index == MOUSE_BUTTON_WHEEL_DOWN and b.pressed:
			_distance = clampf(_distance * 1.1, 5.0, 220.0)
			_reveiller()
		elif b.button_index == MOUSE_BUTTON_LEFT:
			if b.pressed:
				_glisse = false
				_depart_clic = b.position
			elif not _glisse:
				_cliquer(b.position)
		accept_event()
	elif event is InputEventMouseMotion:
		var m := event as InputEventMouseMotion
		var r := m.relative / _echelle
		if m.button_mask & MOUSE_BUTTON_MASK_LEFT:
			if m.position.distance_to(_depart_clic) > 4.0 * _echelle:
				_glisse = true
			_lacet -= r.x * 0.006
			_tangage = clampf(_tangage + r.y * 0.005, deg_to_rad(12), deg_to_rad(85))
			_reveiller()
			accept_event()
		elif m.button_mask & (MOUSE_BUTTON_MASK_RIGHT | MOUSE_BUTTON_MASK_MIDDLE):
			var droite := Vector3(cos(_lacet), 0, -sin(_lacet))
			var avant := Vector3(-sin(_lacet), 0, -cos(_lacet))
			var k := _distance * 0.0016
			_cible += (-droite * r.x + avant * r.y) * k
			_suivi = false
			_reveiller()
			accept_event()
		_survoler(m.position)


func _cliquer(p: Vector2) -> void:
	var id := _agent_sous(p)
	if id != "":
		agent_clique.emit(id)
		return
	var g := _batiment_sous(p)
	if g != "":
		batiment_clique.emit(g)
		return
	agent_clique.emit("")
	batiment_clique.emit("")


func _agent_sous(p: Vector2) -> String:
	## L'étudiant le plus proche du pointeur, à l'écran, à moins de 24 pixels.
	var meilleur := ""
	var d_min := 24.0
	for id in _perso:
		if _hors_champ.has(id):
			continue
		var n: Node3D = _perso[id]
		var torse := n.position + Vector3(0, 1.2 * n.scale.y, 0)
		if _camera.is_position_behind(torse):
			continue
		var d := _camera.unproject_position(torse).distance_to(p) / _echelle
		if d < d_min:
			d_min = d
			meilleur = id
	return meilleur


func _batiment_sous(p: Vector2) -> String:
	var origine := _camera.project_ray_origin(p)
	var dir := _camera.project_ray_normal(p)
	var meilleur := ""
	var d_min := INF
	for g in _boites:
		var touche_bat = (_boites[g] as AABB).intersects_ray(origine, dir)
		if touche_bat != null:
			var d := origine.distance_to(touche_bat)
			if d < d_min:
				d_min = d
				meilleur = g
	return meilleur


func _survoler(p: Vector2) -> void:
	var id := _agent_sous(p)
	if id != survol:
		survol = id
		_reveiller()


# ------------------------------------------------------------------ animations


func animer(ev: Dictionary, couleur: Color) -> void:
	## Un événement réel traduit par representation.evenement_visuel.
	if not is_visible_in_tree() or not _places.has(ev.get("de", "")):
		compteurs["vue_cachee"] = int(compteurs.get("vue_cachee", 0)) + 1
		return
	var de: String = ev["de"]
	var vers: String = ev.get("vers", "")
	if ev["type"] == "prive" and _places.has(vers):
		_tracer_lien(de, vers, couleur)
		# Une conversation en cours se prolonge sur place.
		for qui in [de, vers]:
			if _marches.has(qui) and _marches[qui]["vers"] in [de, vers] and not _marches[qui]["retour"]:
				_marches[qui]["pause"] = DUREE_ECHANGE
				_echanges[_marches[qui]["vers"]] = {"avec": qui, "reste": DUREE_ECHANGE + 0.5}
				compteurs["prolongees"] += 1
				_reveiller()
				return
		if not _marches.has(de) and not _marches.has(vers) and not _echanges.has(de):
			var chemin := _trajet(de, vers)
			_marches[de] = {"chemin": chemin, "vers": vers, "t": 0.0,
				"longueur": _longueur(chemin), "pause": DUREE_ECHANGE, "retour": false}
			# Le trait dure le temps de l'aller et de l'échange.
			_liens[-1]["reste"] = _longueur(chemin) / VITESSE_MARCHE * 1.35 + DUREE_ECHANGE
			_liens[-1]["duree"] = _liens[-1]["reste"]
			compteurs["marches"] += 1
			_reveiller()
			return
		if _hors_champ.has(de) and _hors_champ.has(vers):
			compteurs["hors_champ"] += 1
			return
		compteurs["billes"] += 1
		var bille := MeshInstance3D.new()
		var s := SphereMesh.new()
		s.radius = 0.13
		s.height = 0.26
		bille.mesh = s
		bille.material_override = Personnage.matiere(couleur, 3.0, 0.4)
		bille.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_effets.add_child(bille)
		_vols.append({"noeud": bille, "reste": DUREE_VOL, "a": _position(de), "b": _position(vers)})
	elif _hors_champ.has(de):
		compteurs["hors_champ"] += 1
	else:
		compteurs["ondes"] += 1
		var onde := MeshInstance3D.new()
		var t := TorusMesh.new()
		t.inner_radius = 0.9
		t.outer_radius = 1.0
		onde.mesh = t
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(couleur, 0.8)
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.emission_enabled = true
		m.emission = couleur
		m.emission_energy_multiplier = 2.0
		onde.material_override = m
		onde.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		onde.position = _position(de) + Vector3(0, 0.06, 0)
		_effets.add_child(onde)
		_ondes.append({"noeud": onde, "mat": m, "reste": DUREE_ONDE})
	_reveiller()


func _tracer_lien(de: String, vers: String, couleur: Color) -> void:
	## Message privé RÉEL : un arc entre les deux têtes, de la couleur du sens
	## transmis par le message (gris neutre s'il n'en transmet pas : choisi par
	## main.gd), et une bulle « … » au sommet. Disparaît en fondu.
	var bulle := Label3D.new()
	bulle.text = "…"
	if police:
		bulle.font = police
	bulle.font_size = 64
	bulle.fixed_size = true
	bulle.pixel_size = 0.0004 * (FACTEUR_ORTHO if orthographique else 1.0)
	bulle.modulate = Color.WHITE
	bulle.outline_size = 22
	bulle.outline_modulate = couleur.darkened(0.15)
	bulle.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	bulle.no_depth_test = true
	bulle.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_effets.add_child(bulle)
	_liens.append({"de": de, "vers": vers, "couleur": couleur, "reste": DUREE_TRAIT,
		"duree": DUREE_TRAIT, "bulle": bulle})
	compteurs["traits"] += 1


func _dessiner_liens(delta: float) -> void:
	_liens_mesh.clear_surfaces()
	for l in _liens:
		l["reste"] -= delta
	for l in _liens.filter(func(x): return x["reste"] <= 0.0):
		(l["bulle"] as Node).queue_free()
	_liens = _liens.filter(func(x): return x["reste"] > 0.0)
	if _liens.is_empty():
		return
	_liens_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES, _liens_mat)
	var h := Vector3(0, HAUTEUR_TRAIT, 0)
	for l in _liens:
		var a := _position(l["de"]) + h
		var b := _position(l["vers"]) + h
		var d := a.distance_to(b)
		var haut := 0.8 + d * 0.12
		var alpha := clampf(float(l["reste"]) / 0.6, 0.0, 1.0) * clampf((float(l["duree"]) - float(l["reste"])) / 0.25, 0.0, 1.0)
		var c := Color(l["couleur"], 0.9 * alpha)
		var cote := (b - a).cross(Vector3.UP)
		cote = cote.normalized() * 0.09 if cote.length() > 0.01 else Vector3(0.09, 0, 0)
		var n := 16
		var avant := a
		for i in range(1, n + 1):
			var t := float(i) / n
			var p := a.lerp(b, t) + Vector3(0, sin(t * PI) * haut, 0)
			for v in [avant + cote, avant - cote, p + cote, avant - cote, p - cote, p + cote]:
				_liens_mesh.surface_set_color(c)
				_liens_mesh.surface_add_vertex(v)
			avant = p
		var bulle: Label3D = l["bulle"]
		bulle.position = a.lerp(b, 0.5) + Vector3(0, haut + 0.5, 0)
		bulle.modulate.a = alpha
		bulle.outline_modulate.a = alpha
	_liens_mesh.surface_end()


func _animer_decor() -> void:
	## Micro-animations du décor (drapeau, jet de la fontaine) : DÉCORATIVES,
	## sans rapport avec les données ; coupées avec le décor (X) ou seules (Maj+X).
	if not (decor_visible and animations_decor):
		return
	for a in _animes:
		var n: Node3D = a["noeud"]
		match str(a["type"]):
			"drapeau":
				n.rotation = (a["base"] as Vector3) + Vector3(0, sin(_t * 1.6) * 0.16, sin(_t * 2.3) * 0.03)
			"jet":
				n.scale = Vector3(1.0, 1.0 + sin(_t * 5.0) * 0.12, 1.0)


func eclater(id: String) -> void:
	if _perso.has(id) and not _hors_champ.has(id) and is_visible_in_tree():
		_sauts[id] = DUREE_SAUT
		compteurs["sauts"] += 1
		_reveiller()


func vider_animations() -> void:
	for v in _vols:
		(v["noeud"] as Node).queue_free()
	for o in _ondes:
		(o["noeud"] as Node).queue_free()
	_vols.clear()
	_ondes.clear()
	for l in _liens:
		(l["bulle"] as Node).queue_free()
	_liens.clear()
	if _liens_mesh:
		_liens_mesh.clear_surfaces()
	for id in _marches.keys() + _sauts.keys() + _echanges.keys():
		if _perso.has(id):
			(_perso[id] as Node3D).position = _places[id]
			(_perso[id] as Node3D).rotation.y = _regard(id)
	_marches.clear()
	_sauts.clear()
	_echanges.clear()


func _regard(id: String) -> float:
	## Orientation de repos : face à la caméra, à ±16° près, fixe et tirée de
	## l'identifiant (aucune donnée) : la foule paraît moins alignée au cordeau.
	return deg_to_rad(float(Representation.empreinte(id + ":regard") % 33 - 16))


func _position(id: String) -> Vector3:
	if _perso.has(id):
		var n: Node3D = _perso[id]
		return Vector3(n.position.x, 0, n.position.z)
	return _places.get(id, Vector3.ZERO)


func _ecran(v: Vector3) -> Vector2:
	## Un point du monde en coordonnées de la scène principale (pixels logiques).
	return position + _camera.unproject_position(v) / _echelle


func etiquettes_ecran() -> Array:
	## Ancre à l'écran de l'étiquette de chaque bâtiment (au-dessus du toit).
	## Le texte est composé par main.gd depuis l'état ; ici, la seule géométrie.
	var r := []
	if _camera == null or not is_visible_in_tree():
		return r
	for g in _boites:
		var b: AABB = _boites[g]
		var haut := Vector3(b.get_center().x, b.end.y + 0.4, b.get_center().z)
		if not _camera.is_position_behind(haut):
			r.append({"groupe": g, "pos": _ecran(haut)})
	return r


func noms_ecran() -> Array:
	## Prénoms affichés (survol, sélection, ou tous avec I), à suivre la tête.
	var r := []
	if _camera == null or not is_visible_in_tree():
		return r
	for id in _noms:
		if not _perso.has(id) or _hors_champ.has(id):
			continue
		var p: Node3D = _perso[id]
		var tete := p.position + Vector3(0, 2.45 * p.scale.y, 0)
		if not _camera.is_position_behind(tete):
			r.append({"id": id, "nom": p.nom.text, "pos": _ecran(tete)})
	return r


func place_de(id: String) -> Vector3:
	## Place attribuée (pour les tests et la fiche) : pas une position simulée.
	return _places.get(id, Vector3.INF)


func ids_affiches() -> Array:
	return _perso.keys()


func _trajet(de: String, vers: String) -> PackedVector3Array:
	## Par les rues et les allées : sortir du parvis par la rue de sa rangée,
	## prendre l'allée la plus proche, la rue de l'autre rangée, puis le parvis
	## du destinataire. Arrivée juste devant lui, face à face.
	var a: Vector3 = _places[de]
	var b: Vector3 = _places[vers] + Vector3(0, 0, 0.8)
	var ga: String = _rep.groupe_de(de)
	var gb: String = _rep.groupe_de(vers)
	if ga == gb:
		return PackedVector3Array([a, b])
	var za: float = _rues[(_rep.cases[ga] as Vector2i).y]
	var zb: float = _rues[(_rep.cases[gb] as Vector2i).y]
	var chemin := PackedVector3Array([a, Vector3(a.x, 0, za)])
	if absf(za - zb) > 0.1:
		var meilleure := 0.0
		var cout_min := INF
		for x in _allees:
			var cout := absf(a.x - float(x)) + absf(b.x - float(x))
			if cout < cout_min:
				cout_min = cout
				meilleure = x
		chemin.append(Vector3(meilleure, 0, za))
		chemin.append(Vector3(meilleure, 0, zb))
	chemin.append(Vector3(b.x, 0, zb))
	chemin.append(b)
	return chemin


func _longueur(chemin: PackedVector3Array) -> float:
	var l := 0.0
	for i in range(1, chemin.size()):
		l += chemin[i - 1].distance_to(chemin[i])
	return l


func _le_long(chemin: PackedVector3Array, d: float) -> Array:
	for i in range(1, chemin.size()):
		var seg := chemin[i - 1].distance_to(chemin[i])
		if d <= seg or i == chemin.size() - 1:
			var dir := (chemin[i] - chemin[i - 1]).normalized()
			return [chemin[i - 1] + dir * minf(d, seg), dir]
		d -= seg
	return [chemin[-1], Vector3.FORWARD]


func _process(delta: float) -> void:
	_t += delta
	if _a_cadrer and _campus.size != Vector3.ZERO \
			and _vp.size == Vector2i((_taille_affichee * _echelle).round()):
		_a_cadrer = false
		_cadrer()
	# Caméra lissée : elle rejoint la vue demandée sans à-coup.
	if _suivi and _perso.has(selection):
		_cible = _position(selection)
	var k := 1.0 - exp(-8.0 * delta)
	_c_cible = _c_cible.lerp(_cible, k)
	_c_lacet = lerpf(_c_lacet, _lacet, k)
	_c_tangage = lerpf(_c_tangage, _tangage, k)
	_c_distance = lerpf(_c_distance, _distance, k)
	_c_decalage = _c_decalage.lerp(_decalage, k)
	_placer_camera()
	_animer(delta)
	_dessiner_liens(delta)
	_animer_decor()
	if _sale:
		_sale = false
		_colorer()
		_dessiner_traits()
	if selection != "" and _perso.has(selection):
		_anneau_selection.position = _position(selection) + Vector3(0, 0.04, 0)


func _animer(delta: float) -> void:
	for v in _vols:
		v["reste"] -= delta
		var avance: float = 1.0 - float(v["reste"]) / DUREE_VOL
		var a: Vector3 = v["a"] + Vector3(0, 1.5, 0)
		var b: Vector3 = v["b"] + Vector3(0, 1.5, 0)
		(v["noeud"] as Node3D).position = a.lerp(b, avance) + Vector3(0, sin(avance * PI) * 2.0, 0)
	for v in _vols.filter(func(x): return x["reste"] <= 0.0):
		(v["noeud"] as Node).queue_free()
	_vols = _vols.filter(func(x): return x["reste"] > 0.0)
	for o in _ondes:
		o["reste"] -= delta
		var avance: float = 1.0 - float(o["reste"]) / DUREE_ONDE
		var e := 0.4 + avance * 4.0
		(o["noeud"] as Node3D).scale = Vector3(e, 1.0, e)
		var m: StandardMaterial3D = o["mat"]
		m.albedo_color.a = 0.8 * (1.0 - avance)
		m.emission_energy_multiplier = 2.0 * (1.0 - avance)
	for o in _ondes.filter(func(x): return x["reste"] <= 0.0):
		(o["noeud"] as Node).queue_free()
	_ondes = _ondes.filter(func(x): return x["reste"] > 0.0)
	for id in _echanges.keys():
		_echanges[id]["reste"] -= delta
		if _echanges[id]["reste"] <= 0.0:
			_echanges.erase(id)
	for id in _perso:
		var p = _perso[id]
		var base: Vector3
		if _marches.has(id):
			base = _marcher(id, delta)
		else:
			base = _places[id]
			if _echanges.has(id):
				var autre: String = _echanges[id]["avec"]
				var vers := _position(autre) - base
				if vers.length() > 0.05:
					p.rotation.y = atan2(vers.x, vers.z)   # se tourne vers son interlocuteur
				if not _hors_champ.has(id):
					p.echanger(_t)
			elif not _hors_champ.has(id):
				p.rotation.y = lerp_angle(p.rotation.y, _regard(id), 1.0 - exp(-4.0 * delta))
				p.attendre(_t)
		var hauteur := 0.0
		if _sauts.has(id):
			_sauts[id] -= delta
			if _sauts[id] <= 0.0:
				_sauts.erase(id)
			else:
				hauteur = sin((1.0 - float(_sauts[id]) / DUREE_SAUT) * PI) * 0.45
		p.pulser(sin((1.0 - float(_sauts[id]) / DUREE_SAUT) * PI) if _sauts.has(id) else 0.0)
		p.position = base + Vector3(0, hauteur, 0)


func _marcher(id: String, delta: float) -> Vector3:
	## Aller, échange le temps de la conversation, retour. Fin à sa place.
	var m: Dictionary = _marches[id]
	var p = _perso[id]
	var longueur: float = m["longueur"]
	if m["t"] < longueur:
		# Interpolation : départ et arrivée en douceur sur ACCELERATION mètres,
		# allure constante entre les deux. Le trajet reste celui des rues.
		var bord := minf(m["t"], longueur - m["t"])
		var allure := clampf(0.3 + 0.7 * bord / ACCELERATION, 0.3, 1.0)
		m["t"] = minf(longueur, m["t"] + VITESSE_MARCHE * allure * delta)
	elif m["pause"] > 0.0 and not m["retour"]:
		m["pause"] -= delta
		_echanges[m["vers"]] = {"avec": id, "reste": 0.2}
		if m["pause"] <= 0.0:
			m["retour"] = true
			m["t"] = 0.0
			var inverse := PackedVector3Array()
			for i in range(m["chemin"].size() - 1, -1, -1):
				inverse.append(m["chemin"][i])
			m["chemin"] = inverse
	else:
		_marches.erase(id)
		return _places[id]
	var ici: Array = _le_long(m["chemin"], m["t"])
	var dir: Vector3 = ici[1]
	var tourner := 1.0 - exp(-12.0 * delta)   # tourne aux angles, sans pivot sec
	if m["t"] < longueur:
		p.rotation.y = lerp_angle(p.rotation.y, atan2(dir.x, dir.z), tourner)
		p.marcher(m["t"])
	else:
		var vers := _position(m["vers"]) - (ici[0] as Vector3)
		p.rotation.y = lerp_angle(p.rotation.y, atan2(vers.x, vers.z), tourner)
		p.echanger(_t)
	return ici[0]


func _colorer() -> void:
	var etat: Dictionary = _rep.etat if _rep else {}
	var porteurs := {}
	var totaux := {}
	for a in etat.get("agents", []):
		var id: String = a["id"]
		var g: String = a.get("groupe", "?")
		totaux[g] = int(totaux.get(g, 0)) + 1
		if a.get("porte", false):
			porteurs[g] = int(porteurs.get(g, 0)) + 1
		if not _perso.has(id):
			continue
		var c: Color = couleurs.get(a.get("categorie", "aucun_sens"), Color.GRAY)
		var estompe: bool = selection != "" and id != selection \
			and not _rep.voisins.get(selection, {}).has(id)
		var nom_visible: bool = id == survol or id == selection or (tous_les_noms and not estompe)
		var abandon: bool = a.get("abandon") != null and not a.get("porte", false)
		var aspect := [c, a.get("porte", false), a.get("valide", true), estompe, nom_visible, abandon,
			a.get("categorie", "aucun_sens")]
		if _vu.get(id) == aspect or _hors_champ.has(id):
			continue
		_vu[id] = aspect
		var p = _perso[id]
		p.montrer(c, a.get("porte", false), a.get("valide", true), estompe, abandon,
			str(Charte.FORMES.get(a.get("categorie", "aucun_sens"), "losange")))
		p.nom.visible = false      # prénom : étiquette 2D sur fond sombre (noms_ecran)
	_noms = []
	for a in etat.get("agents", []):
		var id: String = a["id"]
		if not _perso.has(id):
			continue
		var estompe: bool = selection != "" and id != selection \
			and not _rep.voisins.get(selection, {}).has(id)
		if id == survol or id == selection or (tous_les_noms and not estompe):
			_noms.append(id)
	_anneau_selection.visible = selection != "" and _perso.has(selection)
	if selection_batiment != "" and _boites.has(selection_batiment):
		var b: AABB = _boites[selection_batiment]
		_cadre_batiment.scale = Vector3(b.size.x + 1.2, 1.0, b.size.z + PARVIS + 1.2)
		_cadre_batiment.position = Vector3(b.get_center().x, 0.0, b.position.z + (b.size.z + PARVIS) / 2.0)
		_cadre_batiment.visible = true
	else:
		_cadre_batiment.visible = false


func _dessiner_traits() -> void:
	## Les regards du jour, ou le réseau (touche L), entre les têtes, depuis les
	## places attribuées.
	_trait_mesh.clear_surfaces()
	if _rep == null:
		return
	var segments := []
	var gris := Color("#64607a")
	if voir_reseau:
		for l in _rep.etat.get("liens", []):
			var lui: bool = selection != "" and (l["a"] == selection or l["b"] == selection)
			var alpha := 0.55 if l["type"] == "fort" else 0.25
			if selection != "":
				alpha = 0.9 if lui else alpha * 0.25
			segments.append([l["a"], l["b"], Color(gris, alpha)])
	else:
		for r in _rep.etat.get("regards", []):
			var porte: bool = r[3]
			var cat: String = _rep.par_id.get(r[1], {}).get("categorie", "")
			var c: Color = couleurs.get(cat, gris) if porte else gris
			var alpha := 0.42 if porte else 0.1
			if selection != "":
				alpha = 0.95 if r[0] == selection else alpha * 0.25
			segments.append([r[0], r[1], Color(c, alpha)])
	var dessines := 0
	var h := Vector3(0, HAUTEUR_TRAIT, 0)
	for s in segments:
		if not (_places.has(s[0]) and _places.has(s[1])):
			continue
		if dessines == 0:
			_trait_mesh.surface_begin(Mesh.PRIMITIVE_LINES, _trait_mat)
		_trait_mesh.surface_set_color(s[2])
		_trait_mesh.surface_add_vertex(_places[s[0]] + h)
		_trait_mesh.surface_set_color(s[2])
		_trait_mesh.surface_add_vertex(_places[s[1]] + h)
		dessines += 1
	if dessines > 0:
		_trait_mesh.surface_end()
