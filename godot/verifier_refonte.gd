extends SceneTree
## Vérification de la refonte visuelle (17/12) sur l'application réelle (main.tscn),
## branchée sur un FAUX PONT local qui rejoue un SCÉNARIO CONTRÔLÉ :
##
##   .venv/bin/python tests/donnees_refonte_godot.py <scenario>
##   Godot --path godot -s res://verifier_refonte.gd -- <scenario> <images>
##
## Le scénario part d'un état réel (exp_reference_llm_reference_01 à la fin de J10)
## puis applique trois événements fabriqués et déclarés comme tels (voir le script
## Python). Le faux pont parle le protocole du vrai (pont.py) : instantané à la
## connexion, un accusé par demande d'injection, puis les messages {"type":
## "evenement", ...} du scénario. Il n'invente rien d'autre.
##
## Contrôles : mise en page (centre 65-70 %, repli T, plein écran P), personnages
## conformes à l'état (halo = porte, anneau = a retiré, couleur = sens), taille des
## étudiants et remplissage du campus à l'écran, chaîne du clic (clic simulé, accusé,
## injection.v1 reliée par commande_id, message envoyé inchangé), demande du
## programme, injection d'un autre client, texte injecté dans le fil, la Criée et
## le Journal, narration de l'injection reçue, bascule 2D/3D sans réinitialisation.
## Rien n'est écrit hors du dossier d'images.

const PORT := 8765
const DUREE_MAX_MS := 180000

var scene: Node
var echecs := 0
var dossier := ""
var scenario := ""
var attendu := {}
var serveur := TCPServer.new()
var pair: WebSocketPeer = null
var base_envoyee := false
var recus := []          # messages reçus de la scène, texte brut
var reponses := {}       # nature -> [message, message...] à renvoyer à une demande


func _process(_delta: float) -> bool:
	if Time.get_ticks_msec() > DUREE_MAX_MS:
		print("  ECHEC vérification interrompue après %d s" % (DUREE_MAX_MS / 1000))
		quit(2)
	_servir()
	return false


func _servir() -> void:
	if serveur.is_connection_available():
		pair = WebSocketPeer.new()
		pair.inbound_buffer_size = 1 << 24
		pair.outbound_buffer_size = 1 << 24
		pair.accept_stream(serveur.take_connection())
		base_envoyee = false
	if pair == null:
		return
	pair.poll()
	if pair.get_ready_state() != WebSocketPeer.STATE_OPEN:
		return
	if not base_envoyee:
		var base: Dictionary = lire("etat_base.json")
		base["type"] = "etat"
		pair.send_text(JSON.stringify(base))
		base_envoyee = true
	while pair.get_available_packet_count() > 0:
		var brut := pair.get_packet().get_string_from_utf8()
		recus.append(brut)
		var m = JSON.parse_string(brut)
		if m is Dictionary and m.get("type", "") == "injection":
			for r in reponses.get(str(m.get("nature", "")), []):
				pair.send_text(JSON.stringify(r))


func envoyer(fichier: String) -> void:
	pair.send_text(FileAccess.get_file_as_string(scenario.path_join(fichier)))


func lire(fichier: String) -> Dictionary:
	return JSON.parse_string(FileAccess.get_file_as_string(scenario.path_join(fichier)))


func verifier(nom: String, ok: bool, detail = "") -> void:
	print(("  ok    " if ok else "  ECHEC ") + nom + ("" if str(detail) == "" else "  [%s]" % str(detail)))
	if not ok:
		echecs += 1


func attendre(condition: Callable, secondes: float) -> bool:
	var fin := Time.get_ticks_msec() + int(secondes * 1000)
	while Time.get_ticks_msec() < fin:
		if condition.call():
			return true
		await process_frame
	return condition.call()


func pause(secondes: float) -> void:
	await attendre(func(): return false, secondes)


func image(nom: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	for i in 8:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(dossier.path_join(nom))
	print("  image  " + nom)


func trace_lignes() -> Array:
	var r := []
	for l in FileAccess.get_file_as_string(dossier.path_join("trace.jsonl")).split("\n"):
		if l.strip_edges() != "":
			r.append(JSON.parse_string(l))
	return r


func ecran(v: Vector3) -> Vector2:
	## Position d'un point 3D en pixels logiques de la fenêtre (1320 x 780).
	var vue = scene.vue3d
	var px: Vector2 = vue._camera.unproject_position(v)
	var k: Vector2 = vue.size / Vector2(vue._vp.size)
	return vue.position + px * k


func mesures_3d() -> Dictionary:
	var vue = scene.vue3d
	var hauteurs := []
	for id in vue._perso:
		var p = vue._perso[id]
		hauteurs.append(ecran(p.global_position).distance_to(ecran(p.tete.global_position)))
	hauteurs.sort()
	var boite := Rect2(ecran(vue._campus.get_endpoint(0)), Vector2.ZERO)
	for i in 8:
		boite = boite.expand(ecran(vue._campus.get_endpoint(i)))
	var cadre := Rect2(vue.position, vue.size)
	var dedans := boite.intersection(cadre)
	return {"pieds_tete_min_px": snappedf(hauteurs[0], 0.1),
		"pieds_tete_mediane_px": snappedf(hauteurs[hauteurs.size() / 2], 0.1),
		"campus_occupe_largeur": snappedf(dedans.size.x / cadre.size.x, 0.01),
		"campus_occupe_hauteur": snappedf(dedans.size.y / cadre.size.y, 0.01)}


func conformes() -> Array:
	## Pour chaque personnage à l'écran : halo = porte, anneau de retrait = a retiré
	## (donnée "abandon" de l'état), couleur du halo = couleur du sens.
	var ko := []
	for a in scene.etat.get("agents", []):
		var id: String = a["id"]
		if not scene.vue3d._perso.has(id) or scene.vue3d._hors_champ.has(id):
			continue
		var p = scene.vue3d._perso[id]
		var porte: bool = a.get("porte", false)
		var retire: bool = a.get("abandon") != null and not porte
		var c: Color = scene.COULEURS.get(a.get("categorie", "aucun_sens"), Color.GRAY)
		var hc: Color = p.halo.material_override.albedo_color
		# Le disque doit dépasser du parvis (dalle de 0,05) pour être vu.
		if p.halo.global_position.y - 0.01 * p.scale.y < 0.05:
			ko.append(id + ":halo_sous_le_parvis")
		if p.halo.visible != porte or p.marque.visible != porte or p.retrait.visible != retire \
				or (porte and not Color(hc.r, hc.g, hc.b).is_equal_approx(Color(c.r, c.g, c.b))):
			ko.append(id)
	return ko


func narration_recue() -> bool:
	for n in scene.narrations:
		if n.get("narration") == "N_controle" and str(n["constats"][0]["texte"]).begins_with("Injection a"):
			return true
	return false


func photo() -> String:
	var agents := []
	for a in scene.etat.get("agents", []):
		agents.append("%s:%s:%s" % [a["id"], a.get("porte", false), a.get("categorie", "")])
	return JSON.stringify([agents, scene.journal.size(), scene.criee.size(), scene.narrations.size(),
		scene.selection, scene.demandes.size()])


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	scenario = a[0]
	dossier = a[1]
	DirAccess.make_dir_recursive_absolute(dossier)
	attendu = lire("attendu.json")
	print("SCÉNARIO CONTRÔLÉ (état réel à J10 + événements fabriqués) : " + scenario)
	var e_inj: Dictionary = lire("etape_injection.json")
	reponses["relais_massif"] = [{"type": "accuse", "nature": "relais_massif", "ok": true,
		"texte": "relais massif demande", "commande_id": attendu["commande"]}]
	reponses["tendance_rivale"] = [{"type": "accuse", "nature": "tendance_rivale", "ok": true,
		"texte": "tendance rivale demandee", "commande_id": "c0ffee00refonte0000000000000003"}]
	verifier("faux pont à l'écoute sur %d" % PORT, serveur.listen(PORT, "*") == OK)
	OS.set_environment("EPHEMERE_TRACE", dossier.path_join("trace.jsonl"))

	scene = load("res://main.tscn").instantiate()
	root.add_child(scene)
	verifier("la scène se connecte et reçoit l'état", await attendre(
		func(): return scene.connecte and scene.etat.get("agents", []).size() > 0, 20.0))
	var n_agents: int = scene.etat["agents"].size()
	verifier("campus 3D construit (%d personnages)" % n_agents, await attendre(
		func(): return scene.vue3d.ids_affiches().size() == n_agents, 10.0))
	await pause(2.0)

	# --- Mise en page.
	var c: Rect2 = scene._rect_centre()
	var part: float = c.size.x / scene.LARGEUR
	verifier("scène centrale entre 65 et 70 %% de la largeur (%.1f %%)" % (part * 100), part >= 0.65 and part <= 0.70)
	verifier("la vue 3D occupe le centre", Rect2(scene.vue3d.position, scene.vue3d.size).is_equal_approx(c))
	verifier("caméra orthographique par défaut", scene.vue3d.orthographique)
	var m := mesures_3d()
	print("MESURE " + JSON.stringify(m))
	verifier("étudiants lisibles : pieds-tête médiane >= 20 px logiques", m["pieds_tete_mediane_px"] >= 20.0, m["pieds_tete_mediane_px"])
	verifier("le campus remplit la vue (>= 85 % en largeur ou en hauteur)",
		m["campus_occupe_largeur"] >= 0.85 or m["campus_occupe_hauteur"] >= 0.85, m)
	var ko := conformes()
	verifier("personnages conformes à l'état (halo, retrait, couleur du sens)", ko.is_empty(), ko)
	var porteurs := 0
	for ag in scene.etat["agents"]:
		porteurs += 1 if ag.get("porte", false) else 0
	print("  état : %d agents, %d porteurs" % [n_agents, porteurs])
	await image("refonte_3d_centre.png")

	# --- Clic sur « Relais massif » : événement fabriqué remis à la scène.
	var bouton: Dictionary = {}
	for b in scene.boutons:
		if b["nature"] == "relais_massif":
			bouton = b
	var clic := InputEventMouseButton.new()
	clic.button_index = MOUSE_BUTTON_LEFT
	clic.pressed = true
	clic.position = (bouton["rect"] as Rect2).get_center()
	scene._unhandled_input(clic)
	verifier("le clic part vers le pont", await attendre(func(): return recus.size() >= 1, 5.0))
	verifier("message envoyé identique à l'ancien contrat",
		recus.size() >= 1 and JSON.parse_string(recus[0]) == {"type": "injection", "nature": "relais_massif", "details": {}},
		recus[0] if recus.size() >= 1 else "")
	var d: Dictionary = scene.demandes[-1] if scene.demandes.size() > 0 else {}
	verifier("clic fabriqué noté « clic_simule », pas « clic_humain »", d.get("type", "") == "clic_simule", d.get("type", ""))
	verifier("accusé relié à la demande par commande_id", await attendre(
		func(): return scene.par_commande.has(attendu["commande"]), 5.0))
	envoyer("etape_injection.json")
	verifier("injection.v1 reçue", await attendre(func(): return scene.etat.get("injections", []).size() > 0 \
		and scene.etat["injections"][-1].get("commande_id") == attendu["commande"], 5.0))
	await pause(0.3)
	var lignes := trace_lignes()
	var chaine := {}
	for l in lignes:
		if l.get("type") in ["clic_simule", "clic_humain", "demande_programme"] and l.get("nature") == "relais_massif":
			chaine["demande"] = l
		elif l.get("type") == "accuse" and l.get("commande_id") == attendu["commande"]:
			chaine["accuse"] = l
		elif l.get("schema") == "injection.v1" and l.get("commande_id") == attendu["commande"]:
			chaine["injection"] = l
	var ref = chaine.get("demande", {}).get("ref")
	verifier("trace : demande -> accusé -> injection.v1, même ref", chaine.size() == 3 and ref != null
		and chaine["accuse"].get("ref") == ref and chaine["injection"].get("ref") == ref
		and chaine["injection"].get("origine") == "clic_souris", chaine)
	verifier("bandeau : texte de l'article et provenance", str(scene.bandeau["texte"]).contains(attendu["texte"])
		and str(scene.bandeau["texte"]).contains("clic simulé (test)"), scene.bandeau["texte"])
	var dans_fil: Array = scene.etat.get("fil", []).filter(func(f): return f.get("injection") != null and f["texte"] == attendu["texte"])
	verifier("article injecté dans le fil, non fusionné, avec sa provenance",
		dans_fil.size() == 1 and dans_fil[0]["injection"].get("commande_id") == attendu["commande"]
		and dans_fil[0]["auteur"] == "Le journal etudiant")
	verifier("article injecté dans la Criée", scene.criee.any(func(x): return x.get("injection", false) and x["texte"] == attendu["texte"]))
	verifier("injection dans le Journal avec son texte", scene.journal.any(func(x): return x["schema"] == "injection.v1" and str(x["texte"]).contains(attendu["texte"])))
	await image("refonte_injection_bandeau.png")
	scene._choisir_onglet("reseau")
	await pause(0.4)
	await image("refonte_fil_article_injecte.png")

	# --- Demande du programme et injection d'un autre client.
	var n_recus := recus.size()
	scene._injecter("tendance_rivale")
	verifier("demande du programme notée « demande_programme »", scene.demandes[-1]["type"] == "demande_programme"
		and await attendre(func(): return recus.size() > n_recus, 5.0))
	envoyer("etape_autre_client.json")
	verifier("injection d'un autre client : « demandée hors de cette scène »", await attendre(
		func(): return str(scene.bandeau["texte"]).contains("hors de cette scène"), 5.0), scene.bandeau["texte"])

	# --- Retrait du ruban (décision fabriquée) : anneau de retrait, plus de halo.
	envoyer("etape_decision.json")
	var retire: String = attendu["retire"]
	verifier("l'étudiant qui retire le ruban perd le halo et prend l'anneau", await attendre(
		func(): return scene.vue3d._perso[retire].retrait.visible and not scene.vue3d._perso[retire].halo.visible, 5.0))
	ko = conformes()
	verifier("personnages conformes à l'état après les événements", ko.is_empty(), ko)

	# --- Narration de l'injection.
	pair.send_text(FileAccess.get_file_as_string(scenario.path_join("narration.json")))
	verifier("narration de l'injection reçue", await attendre(narration_recue, 5.0))
	scene._choisir_onglet("recit")
	await pause(0.4)
	await image("refonte_recit_injection.png")

	# --- Repli du panneau (T), mode démonstration (P), 2D/3D.
	var avant := photo()
	var t := InputEventKey.new()
	t.keycode = KEY_T
	t.pressed = true
	scene._unhandled_input(t)
	await pause(1.0)
	verifier("T : panneau replié, la vue 3D s'élargit à toute la largeur utile",
		scene.panneau_replie and is_equal_approx(scene.vue3d.size.x, scene.LARGEUR - 2.0 * scene.MARGE))
	await image("refonte_panneau_replie.png")
	scene._unhandled_input(t)
	await pause(0.5)
	var p := InputEventKey.new()
	p.keycode = KEY_P
	p.pressed = true
	scene._unhandled_input(p)
	await pause(1.2)
	verifier("P : le campus occupe toute la fenêtre", Rect2(scene.vue3d.position, scene.vue3d.size).is_equal_approx(
		Rect2(0, 0, scene.LARGEUR, scene.HAUTEUR)))
	print("MESURE plein écran " + JSON.stringify(mesures_3d()))
	await image("refonte_demonstration.png")
	scene._unhandled_input(p)
	await pause(0.5)
	scene._basculer_vue()
	await pause(0.6)
	await image("refonte_2d.png")
	scene._basculer_vue()
	await pause(0.6)
	verifier("T, P, 2D/3D ne changent ni l'état ni le Journal ni la Criée", photo() == avant)
	scene.vue3d.basculer_projection()
	await pause(1.0)
	await image("refonte_3d_perspective.png")
	scene.vue3d.basculer_projection()

	print("refonte : %s" % ("TOUTES LES VÉRIFICATIONS PASSENT" if echecs == 0 else "%d ÉCHEC(S)" % echecs))
	quit(0 if echecs == 0 else 1)
