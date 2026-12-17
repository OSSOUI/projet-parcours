extends Node3D
## Un étudiant du campus 3D stylisé : silhouette humaine low-poly construite en
## code (aucun modèle importé), membres articulés, animation procédurale.
##
## Ce que le personnage MONTRE vient de l'état reçu du pont :
##   - le ruban, au bras gauche, de la couleur du sens qu'il lui donne ; franc et
##     lumineux s'il le porte, avec un losange au-dessus de la tête et un disque de
##     la même couleur au sol (refonte du 17/12 : lisible de loin, vu de dessus) ;
##     terne et sans disque sinon : un étudiant qui ne le porte pas reste neutre ;
##   - un anneau gris foncé au sol s'il a RETIRÉ le ruban qu'il portait (champ
##     « abandon » de l'état, tiré de ses décisions reçues par le pont) ;
##   - un cercle rouge au sol si sa dernière réponse était inexploitable (A4) ;
##   - le haut de la couleur de son groupe (nuancée), pour lire les groupes quand
##     des étudiants se croisent.
## Ce qui n'est PAS une donnée : teint, cheveux, taille, nuance (representation.
## apparence, dérivés de l'identifiant) et l'animation d'attente (respiration,
## léger balancement), décorative et déclarée comme telle. La marche et le geste
## d'échange ne sont joués que pour un message privé réel (campus3d_stylise.gd).

const HAUT_TORSE := 1.17
const HAUT_TETE := 1.6
## Agrandissement des étudiants (refonte du 17/12) : ×1,7 par rapport au 12/12,
## pour qu'on les distingue un par un à l'échelle normale de l'interface.
const ECHELLE := 1.7
const Charte := preload("res://theme_ephemere.gd")
const RETIRE := Charte.RETIRE

# Maillages et matériaux partagés par tous les personnages : un maillage par
# forme, un matériau par couleur. Cinquante étudiants ne créent pas cinquante
# copies de chaque ressource.
static var _maillages := {}
static var _matieres := {}

var bras_g: Node3D
var bras_d: Node3D
var jambe_g: Node3D
var jambe_d: Node3D
var torse: MeshInstance3D
var tete: Node3D
var ruban: MeshInstance3D
var marque: MeshInstance3D
var alerte: MeshInstance3D
var halo: MeshInstance3D
var lisere: MeshInstance3D   # liseré sombre autour du disque : il se détache du sol (démo 17/12)
var socle: MeshInstance3D    # ombre de contact sous chaque étudiant, porteur ou non
var retrait: MeshInstance3D
var _forme := "losange"
var nom: Label3D
var corps: Node3D

var phase := 0.0
var _pas := 0.0


static func maillage(cle: String) -> Mesh:
	if _maillages.has(cle):
		return _maillages[cle]
	var m   # non typé : chaque forme a ses propriétés
	match cle:
		"jambe":
			m = CapsuleMesh.new(); m.radius = 0.075; m.height = 0.82; m.radial_segments = 10; m.rings = 4
		"chaussure":
			m = BoxMesh.new(); m.size = Vector3(0.13, 0.08, 0.25)
		"bassin":
			m = CapsuleMesh.new(); m.radius = 0.16; m.height = 0.36; m.radial_segments = 12; m.rings = 4
		"torse":
			m = CapsuleMesh.new(); m.radius = 0.19; m.height = 0.64; m.radial_segments = 14; m.rings = 6
		"bras":
			m = CapsuleMesh.new(); m.radius = 0.058; m.height = 0.56; m.radial_segments = 8; m.rings = 4
		"main":
			m = SphereMesh.new(); m.radius = 0.055; m.height = 0.11; m.radial_segments = 8; m.rings = 4
		"cou":
			m = CylinderMesh.new(); m.top_radius = 0.055; m.bottom_radius = 0.065; m.height = 0.12; m.radial_segments = 8
		"tete":
			m = SphereMesh.new(); m.radius = 0.155; m.height = 0.33; m.radial_segments = 16; m.rings = 8
		"oeil":
			m = SphereMesh.new(); m.radius = 0.022; m.height = 0.044; m.radial_segments = 6; m.rings = 3
		"calotte":
			m = SphereMesh.new(); m.radius = 0.168; m.height = 0.2; m.is_hemisphere = true; m.radial_segments = 16; m.rings = 6
		"meche":
			m = CapsuleMesh.new(); m.radius = 0.11; m.height = 0.46; m.radial_segments = 10; m.rings = 4
		"chignon":
			m = SphereMesh.new(); m.radius = 0.075; m.height = 0.15; m.radial_segments = 8; m.rings = 4
		"boucles":
			m = SphereMesh.new(); m.radius = 0.19; m.height = 0.3; m.radial_segments = 12; m.rings = 6
		"ruban":
			m = TorusMesh.new(); m.inner_radius = 0.062; m.outer_radius = 0.135; m.rings = 14; m.ring_segments = 6
		"losange":
			m = SphereMesh.new(); m.radius = 0.15; m.height = 0.42; m.radial_segments = 4; m.rings = 2
		# Repères des autres sens (Charte.FORMES) : même encombrement que le losange.
		"triangle":
			m = CylinderMesh.new(); m.top_radius = 0.0; m.bottom_radius = 0.2; m.height = 0.34; m.radial_segments = 3; m.rings = 1
		"rond":
			m = SphereMesh.new(); m.radius = 0.15; m.height = 0.3; m.radial_segments = 12; m.rings = 6
		"anneau":
			m = TorusMesh.new(); m.inner_radius = 0.08; m.outer_radius = 0.17; m.rings = 16; m.ring_segments = 6
		"carre":
			m = BoxMesh.new(); m.size = Vector3(0.25, 0.25, 0.25)
		"tiret":
			m = BoxMesh.new(); m.size = Vector3(0.36, 0.1, 0.1)
		"halo":
			m = CylinderMesh.new(); m.top_radius = 0.62; m.bottom_radius = 0.62; m.height = 0.02; m.radial_segments = 32
		"lisere":
			m = TorusMesh.new(); m.inner_radius = 0.6; m.outer_radius = 0.68; m.rings = 32; m.ring_segments = 4
		"socle":
			m = CylinderMesh.new(); m.top_radius = 0.4; m.bottom_radius = 0.4; m.height = 0.01; m.radial_segments = 20
		"sac":
			m = BoxMesh.new(); m.size = Vector3(0.28, 0.34, 0.14)
		"visiere":
			m = BoxMesh.new(); m.size = Vector3(0.22, 0.025, 0.16)
		"echarpe":
			m = TorusMesh.new(); m.inner_radius = 0.06; m.outer_radius = 0.12; m.rings = 12; m.ring_segments = 6
		"bonnet":
			m = SphereMesh.new(); m.radius = 0.17; m.height = 0.22; m.is_hemisphere = true; m.radial_segments = 14; m.rings = 5
		"verre":
			m = TorusMesh.new(); m.inner_radius = 0.028; m.outer_radius = 0.042; m.rings = 10; m.ring_segments = 4
		"retrait":
			m = TorusMesh.new(); m.inner_radius = 0.48; m.outer_radius = 0.6; m.rings = 28; m.ring_segments = 4
		"alerte":
			m = TorusMesh.new(); m.inner_radius = 0.36; m.outer_radius = 0.42; m.rings = 24; m.ring_segments = 4
	_maillages[cle] = m
	return m


static func matiere(c: Color, emission := 0.0, rugosite := 0.75, sans_lumiere := false) -> StandardMaterial3D:
	var cle := "%s|%.2f|%.2f|%s" % [c.to_html(), emission, rugosite, sans_lumiere]
	if _matieres.has(cle):
		return _matieres[cle]
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rugosite
	if emission > 0.0:
		m.emission_enabled = true
		m.emission = c
		m.emission_energy_multiplier = emission
	if sans_lumiere:
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_matieres[cle] = m
	return m


func _piece(parent: Node3D, cle: String, pos: Vector3, mat: Material, ombre := true,
		portee := 0.0) -> MeshInstance3D:
	var p := MeshInstance3D.new()
	p.mesh = maillage(cle)
	p.position = pos
	p.material_override = mat
	if not ombre:
		p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if portee > 0.0:
		p.visibility_range_end = portee   # petits détails : invisibles de loin
	# Il change de couleur et bouge : GI dynamique (voir campus3d.gd).
	p.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC
	parent.add_child(p)
	return p


func construire(app: Dictionary, haut: Color, prenom: String, police: Font) -> void:
	var peau := matiere(app["teint"], 0.0, 0.7)
	var bas := matiere(app["bas"], 0.0, 0.85)
	var vetement := matiere(haut, 0.0, 0.8)
	var cheveux := matiere(app["cheveux"], 0.0, 0.6)
	var sombre := matiere(Color("#2b2730"), 0.0, 0.5)
	phase = app["phase"]
	scale = Vector3.ONE * float(app["taille"]) * ECHELLE
	corps = Node3D.new()
	add_child(corps)
	_piece(corps, "bassin", Vector3(0, 0.9, 0), bas)
	for cote in [-1.0, 1.0]:
		var j := Node3D.new()
		j.position = Vector3(0.09 * cote, 0.9, 0)
		corps.add_child(j)
		_piece(j, "jambe", Vector3(0, -0.43, 0), bas)
		_piece(j, "chaussure", Vector3(0, -0.84, 0.04), sombre, true, 30.0)
		if cote < 0:
			jambe_g = j
		else:
			jambe_d = j
	torse = _piece(corps, "torse", Vector3(0, HAUT_TORSE, 0), vetement)
	torse.scale = Vector3(1.0, 1.0, 0.72)
	for cote in [-1.0, 1.0]:
		var b := Node3D.new()
		b.position = Vector3(0.245 * cote, 1.4, 0)
		b.rotation.z = 0.08 * cote
		corps.add_child(b)
		_piece(b, "bras", Vector3(0, -0.27, 0), vetement)
		_piece(b, "main", Vector3(0, -0.57, 0), peau, false, 30.0)
		if cote < 0:
			bras_g = b
		else:
			bras_d = b
	# Le ruban : au bras gauche, à hauteur du biceps.
	ruban = _piece(bras_g, "ruban", Vector3(0, -0.16, 0), matiere(Color.GRAY), false)
	_piece(corps, "cou", Vector3(0, 1.49, 0), peau, false)
	tete = Node3D.new()
	tete.position = Vector3(0, HAUT_TETE, 0)
	corps.add_child(tete)
	_piece(tete, "tete", Vector3.ZERO, peau)
	for cote in [-1.0, 1.0]:
		_piece(tete, "oeil", Vector3(0.055 * cote, 0.02, 0.138), sombre, false, 22.0)
	match str(app["coiffure"]):
		"longs":
			_piece(tete, "calotte", Vector3(0, 0.02, -0.01), cheveux)
			_piece(tete, "meche", Vector3(0, -0.13, -0.09), cheveux)
		"chignon":
			_piece(tete, "calotte", Vector3(0, 0.02, -0.01), cheveux)
			_piece(tete, "chignon", Vector3(0, 0.13, -0.12), cheveux)
		"boucles":
			var b := _piece(tete, "boucles", Vector3(0, 0.05, -0.02), cheveux)
			b.scale = Vector3(1.0, 0.85, 1.0)
		"rases":
			var r := _piece(tete, "calotte", Vector3(0, 0.0, -0.005), cheveux)
			r.scale = Vector3(0.97, 0.7, 0.97)
		_:
			_piece(tete, "calotte", Vector3(0, 0.03, -0.015), cheveux)
	# Accessoire (dérivé de l'identifiant, décoratif) : distinguer les étudiants.
	var acc := matiere(Charte.ACCESSOIRES[int(app.get("couleur_accessoire", 0)) % Charte.ACCESSOIRES.size()], 0.0, 0.7)
	match str(app.get("accessoire", "aucun")):
		"sac":
			_piece(corps, "sac", Vector3(0, 1.2, -0.2), acc)
		"casquette":
			_piece(tete, "calotte", Vector3(0, 0.05, -0.01), acc)
			_piece(tete, "visiere", Vector3(0, 0.07, 0.15), acc, false, 30.0)
		"echarpe":
			var e := _piece(corps, "echarpe", Vector3(0, 1.47, 0), acc, false)
			e.scale = Vector3(1.0, 0.8, 0.9)
		"bonnet":
			_piece(tete, "bonnet", Vector3(0, 0.06, -0.01), acc)
		"lunettes":
			var sombre_v := matiere(Color("#1d1b22"), 0.0, 0.3)
			for cote in [-1.0, 1.0]:
				var v := _piece(tete, "verre", Vector3(0.055 * cote, 0.02, 0.15), sombre_v, false, 22.0)
				v.rotation.x = PI / 2.0
	marque = _piece(self, "losange", Vector3(0, 2.08, 0), matiere(Color.GRAY), false)
	marque.visible = false
	alerte = _piece(self, "alerte", Vector3(0, 0.02, 0), matiere(Color("#c8553d"), 0.0, 1.0, true), false)
	alerte.visible = false
	# Au-dessus du parvis (dalle de 5 cm) : à 0,015 il était caché dessous.
	socle = _piece(self, "socle", Vector3(0, 0.04, 0), _ombre(), false)
	halo = _piece(self, "halo", Vector3(0, 0.045, 0), matiere(Color.GRAY, 0.0, 1.0, true), false)
	halo.visible = false
	lisere = _piece(self, "lisere", Vector3(0, 0.05, 0), matiere(Charte.ENCRE, 0.0, 1.0, true), false)
	lisere.visible = false
	retrait = _piece(self, "retrait", Vector3(0, 0.05, 0), matiere(RETIRE, 0.0, 1.0, true), false)
	retrait.visible = false
	nom = Label3D.new()
	nom.text = prenom
	if police:
		nom.font = police
	nom.font_size = 30
	nom.pixel_size = 0.00042
	nom.set_meta("pixel_base", 0.00042)
	nom.fixed_size = true      # même taille à l'écran, de près comme de loin
	nom.modulate = Color("#fbfaf7")
	nom.outline_size = 14
	nom.outline_modulate = Color("#24212e")
	nom.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	nom.no_depth_test = true
	nom.position = Vector3(0, 2.45, 0)
	nom.visible = false
	nom.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(nom)


static func _ombre() -> StandardMaterial3D:
	if _matieres.has("ombre"):
		return _matieres["ombre"]
	var m := StandardMaterial3D.new()
	m.albedo_color = Charte.SOCLE
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_matieres["ombre"] = m
	return m


func montrer(couleur_sens: Color, porte: bool, valide: bool, estompe: bool,
		abandon := false, forme := "losange") -> void:
	## Le ruban dit le sens ; franc et lumineux s'il le porte. Le disque au sol
	## reprend la couleur du sens des seuls porteurs ; l'anneau gris foncé marque
	## celui qui a retiré le ruban (donnée de l'état, jamais déduite ici).
	var energie := 0.0
	var c := couleur_sens
	if porte:
		energie = 0.35 if estompe else 1.3
	else:
		c = couleur_sens.lerp(Color("#bdb9c4"), 0.65)
	ruban.material_override = matiere(c, energie, 0.4)
	ruban.scale = Vector3.ONE * (1.25 if porte else 0.8)
	if forme != _forme:
		_forme = forme
		marque.mesh = maillage(forme)   # la forme dit le sens, comme la couleur
	marque.visible = porte and not estompe
	marque.material_override = matiere(couleur_sens, 1.6, 0.3)
	halo.visible = porte
	lisere.visible = porte and not estompe
	halo.material_override = matiere(Color(couleur_sens, 0.35 if estompe else 0.9), 0.0, 1.0, true)
	if halo.material_override.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED:
		halo.material_override.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	retrait.visible = abandon and not porte
	alerte.visible = not valide


func pulser(force: float) -> void:
	## Changement d'état reçu : le disque (ou l'anneau) s'élargit un instant.
	var e := 1.0 + 0.7 * force
	halo.scale = Vector3(e, 1.0, e)
	lisere.scale = Vector3(e, 1.0, e)
	retrait.scale = Vector3(e, 1.0, e)


func attendre(t: float) -> void:
	## Attente sur place : respiration et léger balancement. DÉCORATIVE : elle
	## ne représente aucune interaction (décision du 12/12).
	var u := t + phase
	torse.scale.y = 1.0 + sin(u * 1.6) * 0.018
	bras_g.rotation.x = sin(u * 0.8) * 0.05
	bras_d.rotation.x = sin(u * 0.8 + 1.3) * 0.05
	jambe_g.rotation.x = 0.0
	jambe_d.rotation.x = 0.0
	tete.rotation.y = sin(u * 0.35) * 0.18
	corps.position.y = 0.0
	marque.position.y = 2.08 + sin(u * 2.0) * 0.04
	marque.rotation.y = u * 0.8 if _forme != "anneau" else 0.0


func marcher(distance: float) -> void:
	## Pas synchronisés sur la distance parcourue : les pieds ne glissent pas.
	_pas = distance * 4.2
	var s := sin(_pas)
	jambe_g.rotation.x = s * 0.55
	jambe_d.rotation.x = -s * 0.55
	bras_g.rotation.x = -s * 0.45
	bras_d.rotation.x = s * 0.45
	corps.position.y = absf(cos(_pas)) * 0.045
	tete.rotation.y = 0.0
	torse.scale.y = 1.0


func echanger(t: float) -> void:
	## Pendant un échange privé RÉEL (publication privée ou réplique) : gestes.
	var u := t * 5.0 + phase
	jambe_g.rotation.x = 0.0
	jambe_d.rotation.x = 0.0
	bras_d.rotation.x = -0.75 + sin(u) * 0.3
	bras_g.rotation.x = sin(u * 0.5) * 0.08
	tete.rotation.x = sin(u * 0.7) * 0.06
	corps.position.y = 0.0
