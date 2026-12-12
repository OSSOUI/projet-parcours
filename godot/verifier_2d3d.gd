extends SceneTree
## Vérification de la double représentation 2D / 3D sur l'application réelle
## (main.tscn) branchée sur un pont qui rejoue une COPIE de run.
##
##   python3 tests/pont_rejeu_isole.py runs/<run>.jsonl <dossier_tmp> 0.01 &
##   Godot --path godot -s res://verifier_2d3d.gd -- <images> <dossier_tmp>/runs/<run>.jsonl <jour> <secondes>
##
## Les douze contrôles de la mission (§11), dans l'ordre :
##   1-2 la scène tourne en 2D et en 3D ;  3 mêmes identifiants dans les trois rendus ;
##   4 même état du monde (groupe, rang) ;  5 basculer ne réinitialise rien ;
##   6 le Journal reçoit les événements du run, dans l'ordre ;  7 La Criée garde les
##   publications publiques ;  8 la narratrice (si le run en a) ;  9 chaque effet 3D
##   vient d'un événement, et aucun sans ;  10 les statistiques ne dépendent pas du
##   rendu ;  11 le rejeu redonne le même état et les mêmes places ;  12 mesures.
## Rien n'est écrit hors du dossier d'images.

var scene: Node
var echecs := 0
var dossier := ""
var evenements := []


const DUREE_MAX_MS := 240000


func _process(_delta: float) -> bool:
	## Garde-fou : une erreur de script dans une coroutine l'arrête sans quitter.
	if Time.get_ticks_msec() > DUREE_MAX_MS:
		print("  ECHEC vérification interrompue après %d s (erreur de script ou blocage)" % (DUREE_MAX_MS / 1000))
		quit(2)
	return false


func verifier(nom: String, ok: bool, detail = "") -> void:
	print(("  ok    " if ok else "  ECHEC ") + nom + ("" if ok or str(detail) == "" else "  [%s]" % str(detail)))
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


func mesurer(nom: String, secondes: float) -> Dictionary:
	await pause(1.5)
	var t0 := Time.get_ticks_usec()
	var avant := t0
	var pire := 0.0
	var n := 0
	while Time.get_ticks_usec() - t0 < int(secondes * 1e6):
		await process_frame
		var m := Time.get_ticks_usec()
		pire = maxf(pire, (m - avant) / 1000.0)
		avant = m
		n += 1
	var duree := (Time.get_ticks_usec() - t0) / 1e6
	var r := {"mode": nom, "img_s": snappedf(n / duree, 0.1), "pire_ms": snappedf(pire, 0.1),
		"appels_dessin": int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)),
		"primitives": int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)),
		"memoire_mo": snappedf(Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576.0, 0.1),
		"video_mo": snappedf(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0, 0.1),
		"noeuds": int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))}
	print("MESURE " + JSON.stringify(r))
	return r


func vus() -> int:
	return int(scene.etat.get("indicateurs", {}).get("evenements_vus", 0))


func photo() -> Dictionary:
	## Ce que la scène montre et garde, indépendamment du rendu.
	var agents := []
	for a in scene.etat.get("agents", []):
		agents.append("%s:%s:%s:%s" % [a["id"], a.get("groupe", ""), a.get("porte", false), a.get("categorie", "")])
	return {"jour": scene._jour(), "vus": vus(), "agents": ",".join(PackedStringArray(agents)),
		"indicateurs": JSON.stringify(scene.etat.get("indicateurs", {})), "selection": scene.selection,
		"journal": scene.journal.size(), "criee": scene.criee.size(), "narrations": scene.narrations.size(),
		"onglet": scene.onglet}


func instances_3d() -> Array:
	var r := []
	for id in scene.vue3d.ids_affiches():
		r.append(scene.vue3d._perso[id].get_instance_id())
	return r


func tries(a: Array) -> Array:
	var b := a.duplicate()
	b.sort()
	return b


func aller_a(jour: int) -> void:
	scene._envoyer({"type": "rejeu", "action": "aller_a", "jour": jour})
	await attendre(func(): return scene._jour() == jour, 20.0)
	await pause(0.8)


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	dossier = a[0]
	var chemin_run: String = a[1]
	var jour := int(a[2])
	var secondes := float(a[3])
	DirAccess.make_dir_recursive_absolute(dossier)
	for l in FileAccess.get_file_as_string(chemin_run).split("\n"):
		if l.strip_edges() != "":
			evenements.append(JSON.parse_string(l))
	var narr_attendues := 0
	var chemin_n := chemin_run.trim_suffix(".jsonl") + ".narration.jsonl"
	if FileAccess.file_exists(chemin_n):
		narr_attendues = FileAccess.get_file_as_string(chemin_n).count("\"narration.v1\"")
	print("run %s : %d événements, %d narrations enregistrées" % [chemin_run.get_file(), evenements.size(), narr_attendues])

	scene = load("res://main.tscn").instantiate()
	root.add_child(scene)
	verifier("1-2. l'application démarre et se connecte au pont",
		await attendre(func(): return scene.connecte and scene.etat.has("rejeu"), 30.0))
	scene._envoyer({"type": "rejeu", "action": "pause"})
	await attendre(func(): return scene.etat.get("rejeu", {}).get("pause", false), 10.0)
	await aller_a(jour)
	var n_agents: int = scene.etat.get("agents", []).size()
	verifier("1-2. campus 3D stylisé construit (%d personnages pour %d agents)" % [scene.vue3d.ids_affiches().size(), n_agents],
		await attendre(func(): return scene.vue3d.ids_affiches().size() == n_agents and n_agents > 0, 10.0))
	await pause(1.5)
	await image("3d_stylise_vue_ensemble.png")
	scene.voir_reseau = true
	await pause(0.5)
	await image("3d_stylise_reseau.png")
	scene.voir_reseau = false
	await pause(0.3)

	# 3. Mêmes identifiants : état, plan 2D, campus 3D, 3D d'origine.
	var ids := tries(scene.rep.par_id.keys())
	verifier("3. mêmes identifiants : état = plan 2D = campus 3D = 3D d'origine (%d)" % ids.size(),
		tries(scene.positions.keys()) == ids and tries(scene.vue3d.ids_affiches()) == ids
		and tries(scene.vue3d_secours._noeuds.keys()) == ids)

	# 4. Même état du monde : chaque étudiant est devant le bâtiment de SON groupe,
	# dans le même ordre, dans les deux rendus.
	var ko_2d := []
	var ko_3d := []
	for id in ids:
		var g: String = scene.rep.groupe_de(id)
		if not (scene.zones[g] as Rect2).has_point(scene.positions[id]):
			ko_2d.append(id)
		var p: Vector3 = scene.vue3d.place_de(id)
		var proche := ""
		var d_min := INF
		for autre in scene.vue3d._centres:
			var d: float = Vector2(p.x, p.z).distance_to(Vector2(scene.vue3d._centres[autre].x, scene.vue3d._centres[autre].z))
			if d < d_min:
				d_min = d
				proche = autre
		if proche != g:
			ko_3d.append(id)
	verifier("4. chaque étudiant est dans la zone de son groupe en 2D", ko_2d.is_empty(), ko_2d)
	verifier("4. chaque étudiant est devant le bâtiment de son groupe en 3D", ko_3d.is_empty(), ko_3d)
	var ordre_ok := true
	for g in scene.rep.groupes:
		var membres: Array = scene.rep.par_groupe[g]
		for k in range(1, membres.size()):
			var p0: Vector2 = scene.positions[membres[k - 1]["id"]]
			var p1: Vector2 = scene.positions[membres[k]["id"]]
			var q0: Vector3 = scene.vue3d.place_de(membres[k - 1]["id"])
			var q1: Vector3 = scene.vue3d.place_de(membres[k]["id"])
			var avant_2d := p0.y < p1.y - 0.5 or (absf(p0.y - p1.y) <= 0.5 and p0.x < p1.x)
			var avant_3d := q0.z < q1.z - 0.1 or (absf(q0.z - q1.z) <= 0.1 and q0.x < q1.x)
			if not (avant_2d and avant_3d):
				ordre_ok = false
	verifier("4. même ordre dans chaque groupe (rang de l'état) en 2D et en 3D", ordre_ok)

	# Sélection et suivi, bâtiment, plein écran : captures.
	var choisi: String = ids[0]
	scene._choisir(choisi)
	await pause(0.1)             # main._process transmet la sélection à la vue 3D
	scene.vue3d.suivre(true)
	await pause(2.5)
	await image("3d_stylise_agent_suivi.png")
	verifier("6. sélection 3D = fiche du même agent (%s)" % choisi, scene.selection == choisi
		and scene.vue3d.selection == choisi and scene.vue3d.etat_camera()["suivi"])
	scene.vue3d.suivre(false)
	scene.vue3d._cadrer()
	scene._choisir("")
	var bat: String = scene.rep.groupes[0]
	scene._choisir_batiment(bat)
	await pause(1.0)
	await image("3d_stylise_batiment.png")
	verifier("6. fiche du bâtiment %s : effectif et porteurs tirés de l'état" % bat,
		scene.rep.batiment(bat)["effectif"] == (scene.rep.par_groupe[bat] as Array).size())
	scene._choisir_batiment("")
	scene._basculer_panneaux()
	await pause(1.5)
	await image("3d_stylise_plein_ecran.png")
	verifier("panneaux repliés : le campus 3D occupe la fenêtre", scene.panneaux_replies
		and scene.vue3d.size.x / scene.vue3d._echelle > 1200.0)
	scene._basculer_panneaux()
	await pause(1.0)

	# 5. Basculer ne réinitialise rien et ne reconstruit pas les personnages.
	scene._choisir(choisi)
	scene._choisir_onglet("journal")
	var avant := photo()
	var inst := instances_3d()
	var etat_avant = scene.etat
	for i in 4:
		scene._basculer_vue()
		await pause(0.3)
	scene._basculer_secours()
	await pause(0.6)
	await image("3d_origine_secours.png")
	scene._basculer_secours()
	await pause(0.3)
	var apres := photo()
	verifier("5. V ×4 et Maj+V ×2 : jour, agents, indicateurs, sélection, Journal, Criée, récit, onglet inchangés",
		avant == apres, [avant, apres])
	verifier("5. même état (le même objet) et mêmes personnages 3D (aucune reconstruction)",
		is_same(etat_avant, scene.etat) and instances_3d() == inst)
	scene._basculer_vue()
	await pause(0.6)
	await image("2d_plan.png")
	scene._choisir("")
	await image("2d_journal.png")
	scene._choisir_onglet("criee")
	await image("2d_criee.png")
	scene._choisir_onglet("recit")
	scene._basculer_vue()

	# 6-10. Lecture du rejeu en changeant de mode en cours de route.
	await pause(0.5)
	var vus0 := vus()
	var j0: int = scene.journal.size()
	var c0: Dictionary = scene.vue3d.compteurs.duplicate()
	var n0: int = scene.narrations.size()
	await pause(2.0)
	verifier("9. en pause : aucune animation sans événement", scene.vue3d.compteurs == c0
		and scene.vue3d._marches.is_empty() and scene.vue3d._vols.is_empty())
	scene._basculer_lecture()
	await pause(secondes)
	scene._basculer_vue()        # en 2D pendant la lecture
	await pause(secondes * 0.6)
	scene._basculer_vue()        # retour en 3D
	await pause(secondes * 0.6)
	scene._basculer_lecture()
	await attendre(func(): return scene.etat.get("rejeu", {}).get("pause", false), 10.0)
	await pause(1.0)
	var vus1 := vus()
	var tranche: Array = evenements.slice(vus0, vus1)
	# Le Journal garde au plus JOURNAL_MAX lignes : on compare ce qu'il retient
	# (la fin de la tranche), ligne à ligne, et on vérifie le plafond.
	var retenu := mini(tranche.size(), scene.JOURNAL_MAX)
	var j_debut: int = scene.journal.size() - retenu
	var t_debut := tranche.size() - retenu
	var schemas_journal := []
	for e in scene.journal.slice(j_debut):
		schemas_journal.append(e["schema"])
	var schemas_run := []
	for e in tranche.slice(t_debut):
		schemas_run.append(e.get("schema", ""))
	var plafond_ok: bool = scene.journal.size() <= scene.JOURNAL_MAX
	if j0 + tranche.size() <= scene.JOURNAL_MAX:
		plafond_ok = plafond_ok and scene.journal.size() == j0 + tranche.size()
	verifier("6. Journal : les %d événements reçus pendant la lecture, dans l'ordre du run (%d retenus, plafond %d)"
		% [tranche.size(), retenu, scene.JOURNAL_MAX],
		tranche.size() > 0 and schemas_journal == schemas_run and plafond_ok,
		[schemas_journal.size(), schemas_run.size(), scene.journal.size()])
	var seq_ok := true
	for i in retenu:
		var s = tranche[t_debut + i].get("seq")
		if s != null and scene.journal[j_debut + i]["seq"] != s:
			seq_ok = false
	verifier("6. Journal : chaque ligne porte le run#seq de l'événement", seq_ok)
	var publics := []
	for e in tranche:
		if str(e.get("schema", "")).begins_with("publication") and e.get("portee", "campus") != "personne":
			publics.append(str(e.get("texte", "")))
	var textes_criee := []
	for m in scene.criee:
		textes_criee.append(str(m["texte"]))
	var manquants := publics.filter(func(t): return not textes_criee.has(t))
	verifier("7. La Criée : les %d publications publiques de la lecture y sont (aucun message privé)" % publics.size(),
		manquants.is_empty(), manquants.slice(0, 3))
	if narr_attendues > 0:
		var t_max := 0
		for n in scene.narrations:
			t_max = maxi(t_max, int(n.get("t_sim", 0)))
		verifier("8. narratrice : %d → %d narrations, aucune après l'instant affiché" % [n0, scene.narrations.size()],
			scene.narrations.size() >= n0 and t_max <= int(scene.etat.get("indicateurs", {}).get("t_sim", 0)))
	else:
		print("  --    8. ce run n'a pas de narrations : contrôle fait sur un run v1")
	var visuels := 0
	for e in tranche:
		var ev: Dictionary = scene.rep.evenement_visuel(e)
		if ev.get("type", "") in ["prive", "public"]:
			visuels += 1
	var c1: Dictionary = scene.vue3d.compteurs
	var effets := 0
	for k in ["marches", "billes", "ondes", "prolongees", "hors_champ", "vue_cachee"]:
		effets += int(c1.get(k, 0)) - int(c0.get(k, 0))
	verifier("9. campus 3D : %d événements visibles, %d traités (marche %d, bille %d, onde %d, prolongée %d, hors champ %d, vue cachée %d)"
		% [visuels, effets, c1["marches"] - c0["marches"], c1["billes"] - c0["billes"], c1["ondes"] - c0["ondes"],
		c1["prolongees"] - c0["prolongees"], c1["hors_champ"] - c0["hors_champ"],
		int(c1.get("vue_cachee", 0)) - int(c0.get("vue_cachee", 0))], visuels == effets and visuels > 0)
	# Le pont recalcule l'adoption en direct (campus.indicateurs, exigence B2) :
	# part des agents qui portent le ruban. Le relevé indicateurs.v1 du run est
	# un instantané périodique, donné ici pour information seulement.
	var dernier := {}
	for e in evenements.slice(0, vus1):
		if e.get("schema", "") == "indicateurs.v1":
			dernier = e
	var porteurs := 0
	for ag in scene.etat["agents"]:
		if ag.get("porte", false):
			porteurs += 1
	var part := float(porteurs) / maxf(1.0, float(scene.etat["agents"].size()))
	var affiche := float(scene.etat["indicateurs"].get("taux_adoption", -2))
	var porteurs_3d := 0
	for id in scene.vue3d.ids_affiches():
		if scene.vue3d._perso[id].marque.visible:   # ce qui est dessiné
			porteurs_3d += 1
	scene._basculer_vue()
	await pause(0.2)
	var affiche_2d := float(scene.etat["indicateurs"].get("taux_adoption", -2))
	scene._basculer_vue()
	await pause(0.2)
	verifier("10. adoption affichée %.2f = porteurs / agents (%d/%d) = rubans du campus 3D (%d), en 2D comme en 3D (dernier relevé périodique du run : %.2f)"
		% [affiche, porteurs, scene.etat["agents"].size(), porteurs_3d, float(dernier.get("taux_adoption", -1))],
		absf(affiche - part) < 1e-9 and porteurs_3d == porteurs and affiche_2d == affiche)

	# 11. Rejeu : revenir au même jour redonne le même état et les mêmes places.
	await aller_a(jour)
	var etat_j = photo()["agents"]
	var places := {}
	for id in ids:
		places[id] = scene.vue3d.place_de(id)
	await aller_a(jour - 1)
	await aller_a(jour)
	var meme_places := true
	for id in ids:
		if scene.vue3d.place_de(id) != places[id]:
			meme_places = false
	verifier("11. rejeu J%d → J%d → J%d : même état des agents, mêmes places 3D" % [jour, jour - 1, jour],
		photo()["agents"] == etat_j and meme_places)

	# 12. Mesures.
	scene._choisir("")
	var t0 := Time.get_ticks_usec()
	scene.vue3d._sig_plan = ""
	scene.vue3d.mettre_a_jour(scene.rep)
	print("MESURE {\"mode\":\"construction_campus_3d\",\"ms\":%.1f}" % ((Time.get_ticks_usec() - t0) / 1000.0))
	await mesurer("3D_stylise_haute", secondes)
	scene.vue3d.regler_qualite(false)
	await mesurer("3D_stylise_legere", secondes)
	scene.vue3d.regler_qualite(true)
	scene._basculer_panneaux()
	await mesurer("3D_stylise_plein_ecran", secondes)
	scene._basculer_panneaux()
	scene._basculer_secours()
	await mesurer("3D_origine", secondes)
	scene._basculer_secours()
	scene._basculer_vue()
	await mesurer("2D", secondes)
	print("Toutes les verifications passent." if echecs == 0 else "%d echec(s)" % echecs)
	quit(1 if echecs else 0)
