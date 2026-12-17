extends SceneTree
## Banc de la démonstration finale (17/12), sur la vraie scène (main.tscn), sans
## pont ni modèle : la scène reçoit des messages au format exact du pont, écrits
## par  .venv/bin/python tests/etat_demo_godot.py <dossier>  depuis un run RÉEL
## (exp_reference_llm_reference_01 rejoué par la classe Campus du pont).
##
##   Godot --path godot -s res://verifier_demo.gd -- <dossier> <images>
##
## Contrôles : bande d'état (mode, appels, incidents, temps réel, N/D), libellés
## des moteurs (3B / 7B / règles), fiche d'inspection, étiquettes du campus dans
## la zone visible et sans chevauchement, plein écran complet (panneau, courbe,
## commandes, bande d'état) et clics routés vers l'interface, inspection en plein
## écran, compteur d'incidents qui ouvre le Journal filtré, détails d'injection
## d'après les champs, marche réelle liée au seul message privé, décor qui se
## coupe sans toucher aux données, indicateurs identiques avant et après.
## Rien n'est écrit hors du dossier d'images.

const DUREE_MAX_MS := 180000

var scene: Node
var echecs := 0
var dossier := ""
var images := ""
var attendu := {}


func _process(_delta: float) -> bool:
	if Time.get_ticks_msec() > DUREE_MAX_MS:
		print("  ECHEC vérification interrompue (erreur de script ou blocage)")
		quit(2)
	return false


func verifier(nom: String, ok: bool, detail = "") -> void:
	print(("  ok    " if ok else "  ECHEC ") + nom + ("" if ok or str(detail) == "" else "  [%s]" % str(detail)))
	if not ok:
		echecs += 1


func lire(nom: String):
	return JSON.parse_string(FileAccess.get_file_as_string(dossier.path_join(nom)))


func pause(secondes: float) -> void:
	await create_timer(secondes).timeout


func image(nom: String) -> void:
	if DisplayServer.get_name() == "headless" or images == "":
		return
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image()
	DirAccess.make_dir_recursive_absolute(images)
	im.save_png(images.path_join(nom))
	print("  image  " + nom)


func clic(p: Vector2, bouton := MOUSE_BUTTON_LEFT) -> void:
	## Un clic de souris tel que le moteur le délivre : à la vue 3D si elle est
	## sous le pointeur (elle couvre la fenêtre en plein écran), sinon à la scène.
	for appui in [true, false]:
		var e := InputEventMouseButton.new()
		e.button_index = bouton
		e.pressed = appui
		e.position = p
		e.global_position = p
		root.push_input(e)
		await process_frame


func photo() -> String:
	return JSON.stringify([scene.etat, scene._textes_indicateurs(scene.etat.get("indicateurs", {})),
		scene._segments_etat()])


func segment(cle: String) -> String:
	for ligne in scene._segments_etat():
		for s in ligne:
			if s[2] == cle:
				return str(s[1])
	return "<absent>"


func etiquettes_ok() -> Array:
	## Chaque étiquette du campus : dans la zone libre (sous l'en-tête et la bande
	## d'état, hors de la colonne de droite) et sans recouvrir une autre.
	var ko := []
	var zone: Rect2 = scene._rect_campus_libre()
	var r: Array = scene.rects_etiquettes
	if r.is_empty():
		ko.append("aucune étiquette")
	for i in r.size():
		if not zone.encloses(r[i]):
			ko.append("hors zone %s" % str(r[i]))
		for j in range(i + 1, r.size()):
			if (r[i] as Rect2).intersects(r[j]):
				ko.append("chevauchement %d/%d" % [i, j])
	return ko


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	dossier = args[0]
	images = args[1] if args.size() > 1 else ""
	attendu = lire("attendu.json")
	scene = load("res://main.tscn").instantiate()
	root.add_child(scene)
	await process_frame
	scene.ws.close()        # pas de pont : la scène reçoit les messages du banc
	scene.connecte = false
	scene.set_process(true)
	await pause(0.3)

	# --- État réel à mi-parcours (fin du jour 10, avant le bilan).
	scene._recevoir(JSON.stringify(lire("etat_mi.json")))
	await pause(2.5)
	print("== bande d'état (mi-parcours)")
	verifier("mode lu dans l'en-tête du run", segment("mode") == attendu["mode"], segment("mode"))
	verifier("appels LLM : N/D avant le bilan, jamais estimés", segment("appels").begins_with("N/D avant le bilan"),
		segment("appels"))
	verifier("incidents : total du flux", segment("incidents").begins_with(str(int(attendu["incidents_mi"]))),
		segment("incidents"))
	verifier("temps réel du run = écart des horodatages", segment("reel") == scene._duree(attendu["duree_mi_s"]),
		segment("reel"))
	verifier("horloge simulée = t_sim_lisible reçu",
		segment("simule") == str(scene.etat["indicateurs"]["t_sim_lisible"]), segment("simule"))
	verifier("rejeu : délais du pont N/D", segment("delais").begins_with("N/D"), segment("delais"))
	verifier("effectif par moteur : 7B, 3B, règles", segment("effectif").contains("LLM 7B")
		and segment("effectif").contains("LLM 3B") and segment("effectif").contains("à règles"), segment("effectif"))
	verifier("moteur sans modèle déclaré : dit N/D", scene._libelle_moteur("llm_inconnu").contains("N/D"))

	print("== fiche d'inspection")
	var llm: Dictionary = scene._agent(attendu["agent_llm"])
	var id_llm: Dictionary = scene._identite_agent(llm)
	verifier("LLM : moteur et modèle de l'en-tête", id_llm["moteur"].contains("LLM")
		and id_llm["moteur"].contains(attendu["modeles"][llm["moteur"]]), id_llm["moteur"])
	verifier("LLM : justification = raison reçue", id_llm["raison"] == scene._lisible(attendu["raison_llm"]),
		id_llm["raison"])
	var rg: Dictionary = scene._agent(attendu["agent_regles"])
	var id_rg: Dictionary = scene._identite_agent(rg)
	verifier("règles : moteur « à règles », règle appliquée", id_rg["moteur"].contains("à règles")
		and id_rg["titre_decision"].contains("règle"), id_rg)
	var muet := llm.duplicate(true)
	muet["raison"] = ""
	verifier("sans justification : dit, jamais inventée",
		scene._identite_agent(muet)["raison"] == "aucune justification fournie par le moteur")
	var sections: Array = scene._lignes_memoire(rg)
	verifier("règles : règle et seuil dans la mémoire", sections.size() > 0
		and str(sections[0]["titre"]) == "agent à règles", sections)

	print("== étiquettes du campus (vue normale)")
	await pause(0.5)
	var ko := etiquettes_ok()
	verifier("étiquettes dans la zone visible, sans chevauchement", ko.is_empty(), ko)
	for r in scene.rects_etiquettes:
		if (r as Rect2).position.y < scene._haut():
			ko.append(r)
	verifier("aucune étiquette sous l'en-tête ni la bande d'état", ko.is_empty(), ko)
	await image("demo_normal.png")

	var avant := photo()
	print("== plein écran (P)")
	scene._basculer_panneaux()
	await pause(1.5)
	verifier("la vue 3D couvre la fenêtre", Rect2(scene.vue3d.position, scene.vue3d.size).is_equal_approx(
		Rect2(0, 0, scene.LARGEUR, scene.HAUTEUR)))
	var fen := Rect2(0, 0, scene.LARGEUR, scene.HAUTEUR)
	var zones := [scene._rect_panneau(), scene._rect_courbe(), scene._rect_commandes()]
	var dans := true
	for z in zones:
		dans = dans and fen.encloses(z) and z.size.x > 100 and z.size.y > 100
	verifier("panneau, courbe et commandes présents et dans la fenêtre", dans, zones)
	verifier("ni chevauchement entre eux", not zones[0].intersects(zones[1]) and not zones[1].intersects(zones[2]))
	verifier("courbe : adoption et accord, axe entier dans le cadre",
		scene._rect_courbe().encloses(scene._trace_courbe().grow_individual(0, 0, 12, 0)))
	ko = etiquettes_ok()
	verifier("étiquettes dans la zone libre du plein écran", ko.is_empty(), ko)
	await image("demo_plein.png")
	# Un clic sur l'onglet Journal, au-dessus de la vue 3D : il revient à l'interface.
	await clic(scene.rects_onglets["journal"].get_center())
	await pause(0.2)
	verifier("plein écran : clic sur un onglet routé vers l'interface", scene.onglet == "journal", scene.onglet)
	# Inspection en plein écran : clic sur un étudiant du campus.
	var vue = scene.vue3d
	var cible: String = attendu["agent_llm"]
	var p: Vector3 = vue._perso[cible].position + Vector3(0, 1.2 * vue._perso[cible].scale.y, 0)
	await clic(vue._ecran(p))
	await pause(0.4)
	verifier("plein écran : clic sur un étudiant, fiche ouverte", scene.selection == cible
		and scene._panneau_occupe(), scene.selection)
	await image("demo_plein_inspection.png")
	scene._choisir("")
	# Compteur d'incidents de la bande d'état : ouvre le Journal filtré.
	scene.journal_incidents = false
	await pause(0.2)
	await clic(scene.rect_incidents.get_center())
	await pause(0.3)
	verifier("compteur d'incidents cliquable : Journal filtré", scene.onglet == "journal"
		and scene.journal_incidents, [scene.onglet, scene.journal_incidents, scene.rect_incidents])
	await image("demo_plein_incidents.png")
	scene.journal_incidents = false
	scene._choisir_onglet("recit")
	scene._basculer_panneaux()
	await pause(1.0)
	verifier("P, clics et inspection ne changent ni l'état ni les indicateurs", photo() == avant)

	print("== décor (X) et micro-animations (Maj+X)")
	var v3 = scene.vue3d
	var decor: Node3D = v3._monde.get_node("Decor")
	verifier("nœud « Decor » séparé, affiché par défaut", decor != null and decor.visible)
	var etudiants_avant: int = v3._perso.size()
	scene._basculer_decor(false)
	await pause(0.3)
	verifier("X masque le nœud Decor", not decor.visible and not v3.decor_visible)
	verifier("décor masqué : étudiants et bâtiments toujours là", v3._perso.size() == etudiants_avant
		and v3._batiments.visible and v3._agents.visible)
	await image("demo_sans_decor.png")
	scene._basculer_decor(true)
	verifier("Maj+X arrête les micro-animations décoratives", not v3.animations_decor)
	scene._basculer_decor(true)
	scene._basculer_decor(false)
	await pause(0.3)
	verifier("X le réaffiche", decor.visible)
	verifier("décor et animations ne changent ni l'état ni les indicateurs", photo() == avant)

	print("== panneau d'injection")
	scene.champ_texte.text = ""
	scene.champ_auteur.text = ""
	verifier("champs vides : details {} (ancien contrat)", scene._details_injection("relais_massif").is_empty())
	scene.champ_texte.text = "  un texte  "
	scene.champ_auteur.text = "Le club"
	verifier("rumeur : texte et signature", scene._details_injection("message") == {"texte": "un texte", "auteur": "Le club"})
	verifier("relais massif : texte seul", scene._details_injection("relais_massif") == {"texte": "un texte"})
	verifier("cloisonnement : aucun paramètre", scene._details_injection("cloisonnement").is_empty())
	scene.champ_texte.text = ""
	scene.champ_auteur.text = ""
	var d: Dictionary = scene._injecter("message", "programme")
	verifier("pont absent : demande notée non envoyée", not d["envoyee"])
	verifier("retour visible : pas envoyée", scene._suivi_injection()["texte"].contains("pas envoyée"),
		scene._suivi_injection())

	print("== marche réelle (message privé)")
	var de: String = attendu["prive_de"]
	var vers: String = rep_id(attendu["prive_vers"])
	await pause(1.0)
	var marches0: int = vue.compteurs["marches"] + vue.compteurs["billes"] + vue.compteurs["prolongees"]
	verifier("sans événement, personne ne marche", vue._marches.is_empty())
	scene._recevoir(JSON.stringify(lire("message_prive.json")))
	await pause(0.3)
	var effets: int = vue.compteurs["marches"] + vue.compteurs["billes"] + vue.compteurs["prolongees"]
	verifier("un message privé réel : un seul effet (marche, bille ou prolongation)", effets == marches0 + 1,
		vue.compteurs)
	if vue._marches.has(de):
		verifier("l'émetteur va vers le destinataire", vue._marches[de]["vers"] == vers, vue._marches[de])
		var chemin: PackedVector3Array = vue._marches[de]["chemin"]
		var rues_ok := true
		for i in range(1, chemin.size() - 1):
			var q: Vector3 = chemin[i]
			var sur_rue := false
			for r in vue._rues:
				sur_rue = sur_rue or absf(q.z - float(vue._rues[r])) < 0.01
			for x in vue._allees:
				sur_rue = sur_rue or absf(q.x - float(x)) < 0.01
			rues_ok = rues_ok and sur_rue
		verifier("trajet par les rues et les allées", rues_ok, chemin)
		await image("demo_marche.png")
		var fin := Time.get_ticks_msec() + 20000
		while vue._marches.has(de) and Time.get_ticks_msec() < fin:
			await process_frame
		await pause(0.6)
		verifier("retour à sa place attribuée", not vue._marches.has(de)
			and vue._perso[de].position.distance_to(vue.place_de(de)) < 0.05)

	print("== fin de run (bilan reçu)")
	scene._recevoir(JSON.stringify(lire("etat_fin.json")))
	await pause(1.0)
	verifier("appels LLM = ceux du bilan", segment("appels").begins_with(str(int(attendu["appels_bilan"]))),
		segment("appels"))
	verifier("latence LLM lue au bilan", segment("latence").begins_with("moy."), segment("latence"))
	verifier("temps réel en fin de run", segment("reel") == scene._duree(attendu["duree_fin_s"]), segment("reel"))
	await image("demo_fin.png")

	print("demo : %s" % ("TOUTES LES VÉRIFICATIONS PASSENT" if echecs == 0 else "%d ÉCHEC(S)" % echecs))
	quit(0 if echecs == 0 else 1)


func rep_id(cle: String) -> String:
	return scene.rep.id_de(cle)
