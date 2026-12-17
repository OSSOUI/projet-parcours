extends SceneTree
## Banc de test des indicateurs de l'en-tête (B2), dans le vrai moteur et avec la
## vraie scène. Aucun pont, aucun modèle.
##
##   python3 tests/test_emergence_flux.py --etat <dossier>
##   Godot --headless --path godot -s res://verifier_indicateurs.gd -- <dossier>
##
## Les instantanés sont ceux qu'envoie le pont pour exp_reference_llm_reference_01,
## à mi-parcours (ΔA provisoire) et à la fin (ΔA validé) ; le test Python a vérifié
## qu'ils égalent emergence.analyser. Ici : la scène affiche ces valeurs-là, sous
## leur propre nom, sans les confondre avec l'adoption ni avec le sens le plus fréquent.

var echecs := 0
var dessins := 0


func verifier(nom: String, ok: bool, detail = "") -> void:
	print(("  ok    " if ok else "  ECHEC ") + nom + ("" if ok or str(detail) == "" else "  [%s]" % str(detail)))
	if not ok:
		echecs += 1


func _process(_delta: float) -> bool:
	if Time.get_ticks_msec() > 60000:
		print("  ECHEC vérification interrompue (erreur de script ou blocage)")
		quit(2)
	return false


func pct(x) -> String:
	return "%d %%" % roundi(float(x) * 100)


func pts(x) -> String:
	return "%+d pts" % roundi(float(x) * 100)


func lire(chemin: String) -> Dictionary:
	var lu = JSON.parse_string(FileAccess.get_file_as_string(chemin))
	return lu if typeof(lu) == TYPE_DICTIONARY else {}


func dessiner(scene: Node, etat: Dictionary) -> void:
	scene._recevoir(JSON.stringify(etat))
	scene.queue_redraw()
	await process_frame
	await process_frame


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var scene: Node = load("res://main.tscn").instantiate()
	root.add_child(scene)
	await process_frame
	scene.ws.close()
	scene.draw.connect(func(): dessins += 1)

	if args.size() > 0:
		print("1. Instantanés réels du pont (exp_reference_llm_reference_01)")
		for cas in [["etat_milieu.json", "provisoire"], ["etat_fin.json", "valide"]]:
			var etat := lire(args[0].path_join(cas[0]))
			verifier("%s lu" % cas[0], not etat.is_empty())
			if etat.is_empty():
				continue
			var avant := dessins
			await dessiner(scene, etat)
			verifier("%s : en-tête dessiné" % cas[0], dessins > avant)
			var ind: Dictionary = scene.etat["indicateurs"]
			var em: Dictionary = ind["emergence"]
			var l: Dictionary = em["lectures"]["six_sens"]
			var t: Dictionary = scene._textes_indicateurs(ind)
			verifier("%s : statut %s" % [cas[0], cas[1]], t["statut"] == cas[1], t["statut"])
			verifier("%s : adoption = taux_adoption du campus (%s)" % [cas[0], t["adoption"]],
				t["adoption"] == "adoption " + pct(ind["taux_adoption"]))
			verifier("%s : accord exprimé = accord des agents LLM (%s)" % [cas[0], t["accord"]],
				t["accord"] == "accord exprimé " + pct(l["accord_exprime"]))
			verifier("%s : périmètre dit (%s)" % [cas[0], t["perimetre"]],
				t["perimetre"] == "accord : %d agents LLM sur %d expriment un sens" % [
					int(em["perimetre"]["expriment_un_sens"]), int(em["perimetre"]["agents_llm"])])
			if cas[1] == "provisoire":
				verifier("ΔA provisoire et A0 du pont (%s)" % t["delta"],
					t["delta"] == "ΔA provisoire %s (A0 %s), seuil au bilan" % [pts(l["delta_a"]), pct(l["a0"])])
			else:
				var f: Dictionary = em["final"]["seuil_persistance"]["six_sens"]
				verifier("ΔA validé, seuil et verdict du bilan (%s)" % t["delta"],
					t["delta"] == "ΔA validé %s, seuil %d pts : %s" % [pts(f["delta_a"]),
						roundi(float(f["seuil"]) * 100), "émergent" if f["emergent"] else "non émergent"])
			verifier("%s : le sens le plus fréquent garde son nom et son périmètre" % cas[0],
				t["plus_frequent"].begins_with("sens le plus fréquent : ")
				and t["plus_frequent"].ends_with("%s du campus (« aucun sens » compris)" % pct(ind["part_sens_dominant"])))
			verifier("%s : « sens dominant » n'est plus affiché comme indicateur" % cas[0],
				not ("sens dominant" in str(t.values())))
			var hist: Array = scene.etat["historique"]
			verifier("%s : la courbe reçoit l'accord exprimé de chaque relevé" % cas[0],
				hist.size() > 0 and hist[hist.size() - 1].get("accord_exprime") == l["accord_exprime"])

	print("2. Cas où ΔA ne se calcule pas")
	var base := {"t_sim": 1440, "t_sim_lisible": "J02 00:00", "taux_adoption": 0.3,
		"sens_dominant": "aucun_sens", "part_sens_dominant": 0.55, "evenements_vus": 10}
	var nc := base.duplicate(true)
	nc["emergence"] = {"statut": "non_calculable", "raison": "aucun agent LLM : l'accord exprimé n'est défini que pour eux",
		"lecture_principale": "six_sens", "perimetre": {"agents_llm": 0, "expriment_un_sens": 0},
		"lectures": {"six_sens": {"accord_exprime": null}}}
	var t2: Dictionary = scene._textes_indicateurs(nc)
	verifier("non calculable : la raison est affichée, l'accord dit non défini",
		t2["delta"].begins_with("ΔA non calculable : aucun agent LLM") and t2["accord"] == "accord exprimé : non défini", t2)
	var vieux := base.duplicate(true)
	t2 = scene._textes_indicateurs(vieux)
	verifier("pont sans le bloc emergence : dit « non transmis », rien d'inventé",
		t2["delta"] == "ΔA : non transmis par le pont" and t2["accord"] == "accord exprimé : non défini", t2)
	var attente := base.duplicate(true)
	attente["emergence"] = {"statut": "provisoire", "lecture_principale": "six_sens",
		"perimetre": {"agents_llm": 10, "expriment_un_sens": 2},
		"lectures": {"six_sens": {"accord_exprime": null, "delta_a": null, "a0": 0.4}}}
	t2 = scene._textes_indicateurs(attente)
	verifier("provisoire sans 3 relevés définis : le dit",
		t2["delta"] == "ΔA provisoire : moins de 3 relevés définis", t2)
	var avant := dessins
	await dessiner(scene, {"type": "etat", "run": "banc_b2", "modele_social": "v1", "jours": 4,
		"agents": [], "historique": [], "fil": [], "liens": [], "injections": [], "regards": [],
		"sens_groupes": [], "contre_tendances": [], "indicateurs": nc, "narrations": []})
	verifier("en-tête dessiné pour un cas non calculable", dessins > avant)
	var long := "ΔA non calculable : classe absente du point zéro : figure_populaire/llm_petit, ironique/llm_grand"
	var court: String = scene._tronquer(long, 13, 300.0)
	verifier("libellé trop long tronqué à sa place (%s)" % court,
		court.ends_with("…") and scene._largeur(court, 13) <= 300.0)
	var ligne: String = scene._resume({"schema": "indicateurs.v1", "taux_adoption": 0.3,
		"sens_dominant": "aucun_sens", "part_sens_dominant": 0.55})
	verifier("journal : « sens le plus fréquent », plus « sens dominant »",
		"sens le plus fréquent" in ligne and not ("sens dominant" in ligne), ligne)

	print("Toutes les verifications passent." if echecs == 0 else "%d echec(s)" % echecs)
	quit(0 if echecs == 0 else 1)
