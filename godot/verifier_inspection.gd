extends SceneTree
## Banc de test de l'inspection d'un étudiant (D2) et du compte des rejets (F4),
## dans le vrai moteur et avec la vraie scène. Aucun pont, aucun modèle.
##
##   Godot --headless --path godot -s res://verifier_inspection.gd
##   Godot --headless --path godot -s res://verifier_inspection.gd -- <instantane.json>
##
## Sans argument : un état construit ici, au format du pont. Avec un instantané
## écrit par  python3 tests/test_inspection_fidele.py --etat <fichier>  : l'état
## réel d'un run, et pour CHAQUE agent LLM le panneau doit montrer exactement les
## lignes de mémoire injectée envoyées par le pont.

var echecs := 0
var dessins := 0   # signaux draw reçus : le panneau a vraiment été dessiné


func verifier(nom: String, ok: bool, detail = "") -> void:
	print(("  ok    " if ok else "  ECHEC ") + nom + ("" if ok or str(detail) == "" else "  [%s]" % str(detail)))
	if not ok:
		echecs += 1


func _process(_delta: float) -> bool:
	if Time.get_ticks_msec() > 60000:
		print("  ECHEC vérification interrompue (erreur de script ou blocage)")
		quit(2)
	return false


func etat_banc() -> Dictionary:
	var llm := {"id": "lea", "nom": "Lea", "profil": "suiveur", "groupe": "atelier_creatif",
		"moteur": "llm_petit", "porte": true, "categorie": "tendance", "sens": "x",
		"raison": "elle le porte", "memoire": [{"t_sim_lisible": "J02 08:00", "fait": "il porte le ruban"}],
		"valide": true, "seuil": null, "regle": null,
		"memoire_injectee": {"t_decision": 4320, "t_sim_lisible": "J04 00:00", "nb": 2,
			"complet": true, "raisons_introuvables": [],
			"lignes": ["- J02 08:00 : j'ai decide de porter le ruban (MARQUE_RAISON_INJECTEE)",
				"- J03 10:00 : Tom m'a dit : \"MARQUE_ECHANGE\""]}}
	var trou := llm.duplicate(true)
	trou["id"] = "ines"
	trou["nom"] = "Ines"
	trou["memoire_injectee"]["complet"] = false
	trou["memoire_injectee"]["raisons_introuvables"] = ["J02 08:00"]
	var regles := {"id": "tom", "nom": "Tom", "profil": "pionnier", "groupe": "atelier_creatif",
		"moteur": "regles", "porte": false, "categorie": "ringard", "sens": "x",
		"raison": "regle a seuil, adoption percue 60%", "valide": true,
		"memoire": [{"t_sim_lisible": "J03 00:00", "fait": "il ne le porte pas"}],
		"seuil": 0.412, "regle": "porte tant que l'adoption perçue reste sous 41% ; MARQUE_REGLE",
		"memoire_injectee": null}
	var ancien := llm.duplicate(true)
	ancien["id"] = "max"
	ancien["nom"] = "Max"
	ancien["memoire_injectee"] = null
	return {"type": "etat", "run": "banc_inspection", "modele_social": "v1", "jours": 4,
		"agents": [llm, trou, regles, ancien], "historique": [], "fil": [], "liens": [],
		"injections": [], "regards": [], "sens_groupes": [], "contre_tendances": [],
		"indicateurs": {"t_sim": 4320, "t_sim_lisible": "J04 00:00", "taux_adoption": 0.5,
			"sens_dominant": "tendance", "part_sens_dominant": 0.5, "evenements_vus": 120,
			"evenements_rejetes": 3, "rejets_par_raison": {"champ absent": 3}},
		"narrations": []}


func dessiner(scene: Node, id: String) -> void:
	scene.selection = id
	scene.queue_redraw()
	await process_frame
	await process_frame


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var scene: Node = load("res://main.tscn").instantiate()
	root.add_child(scene)
	await process_frame
	scene.ws.close()   # pas de pont : on parle à la scène directement
	scene.draw.connect(func(): dessins += 1)

	print("1. Sections du panneau, état au format du pont")
	scene._recevoir(JSON.stringify(etat_banc()))
	var s: Array = scene._lignes_memoire(scene._agent("lea"))
	verifier("agent LLM : titre « mémoire injectée » daté de sa décision",
		s.size() == 1 and s[0]["titre"] == "mémoire injectée (décision du J04 00:00)", s)
	verifier("agent LLM : les lignes du prompt, telles quelles, dans l'ordre",
		s[0]["lignes"] == scene._agent("lea")["memoire_injectee"]["lignes"])
	verifier("agent LLM : la raison injectée est affichée, pas la mémoire reconstruite",
		"MARQUE_RAISON_INJECTEE" in str(s[0]["lignes"]) and not ("il porte le ruban" in str(s)))
	s = scene._lignes_memoire(scene._agent("ines"))
	verifier("raison introuvable : signalée en alerte, jamais inventée",
		s.size() == 2 and s[1].get("alerte", false) and "J02 08:00" in str(s[1]["lignes"]), s)
	s = scene._lignes_memoire(scene._agent("tom"))
	verifier("agent à règles : sa règle et son seuil",
		s[0]["titre"] == "agent à règles" and "MARQUE_REGLE" in str(s[0]["lignes"][0])
		and s[0]["lignes"][1] == "seuil personnel : 41 %", s)
	verifier("agent à règles : décisions récentes dites reconstruites",
		s.size() == 2 and "reconstruites" in s[1]["titre"] and "il ne le porte pas" in str(s[1]["lignes"]))
	s = scene._lignes_memoire(scene._agent("max"))
	verifier("agent LLM sans perception reçue : mémoire dite reconstruite",
		s.size() == 1 and s[0]["titre"] == "mémoire (reconstruite depuis le journal)", s)
	var v2 := {"termes": {}, "memoire": [{"t_sim_lisible": "J02 00:00", "fait": "met le ruban"}]}
	s = scene._lignes_memoire(v2)
	verifier("modèle v2 : section « mémoire » inchangée",
		s.size() == 1 and s[0]["titre"] == "mémoire" and s[0]["lignes"] == ["J02 00:00  met le ruban"], s)
	var avant := dessins
	for id in ["lea", "ines", "tom", "max"]:
		await dessiner(scene, id)
	verifier("le panneau est dessiné pour les quatre cas (%d dessins)" % (dessins - avant),
		dessins - avant >= 4)
	verifier("les rejets du pont arrivent dans l'état de la scène",
		int(scene.etat["indicateurs"]["evenements_rejetes"]) == 3)

	if args.size() > 0:
		print("\n2. Instantané réel d'un run (écrit par le test Python)")
		var texte := FileAccess.get_file_as_string(args[0])
		verifier("instantané lu", texte != "", args[0])
		scene._recevoir(texte)
		var llm := 0
		var identiques := 0
		var regles := 0
		for a in scene.etat["agents"]:
			var sec: Array = scene._lignes_memoire(a)
			if typeof(a.get("memoire_injectee")) == TYPE_DICTIONARY:
				llm += 1
				if sec[0]["lignes"] == a["memoire_injectee"]["lignes"] \
						and str(sec[0]["titre"]).begins_with("mémoire injectée"):
					identiques += 1
			elif str(a.get("moteur", "")) == "regles":
				if sec[0]["titre"] == "agent à règles" and a.get("regle") != null \
						and str(sec[0]["lignes"][0]) == str(a["regle"]):
					regles += 1
			await dessiner(scene, str(a["id"]))
		verifier("chaque agent LLM : le panneau montre les lignes injectées (%d/%d)" % [identiques, llm],
			llm > 0 and identiques == llm)
		verifier("chaque agent à règles : sa règle (%d)" % regles, regles > 0)

	print("Toutes les verifications passent." if echecs == 0 else "%d echec(s)" % echecs)
	quit(0 if echecs == 0 else 1)
