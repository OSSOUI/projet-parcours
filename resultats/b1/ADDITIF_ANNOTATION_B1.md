# Additif : annotation B1 faite par Claude, et non par l'étudiante

Daté du 25 novembre 2026. Cet additif est écrit **avant** l'exécution de `analyse_b1.py --annotation`. Il ne modifie pas [PROTOCOLE_B1.md](../PROTOCOLE_B1.md), dont l'empreinte reste `b1fb4ac3…`.

## Écart au protocole

L'annexe B prévoit une annotation **humaine**, faite par l'étudiante. À la demande de l'étudiante, les 29 décisions décisives ont été annotées par **Claude**, le modèle Opus 5.5, assistant de code du projet.

V2 et la borne basse reposent donc sur une **annotation par un modèle**, et non sur une annotation humaine. Le verdict qui en découle est qualifié de cette façon partout où il est cité.

- Fichier annoté : `resultats/b1/annotation_b1_claude.csv`, SHA-256 `312c3d4a4bf215f6de0e962009a2ad98f7c1ed6be961ece13998745d41c34151`. La colonne garde le nom `classe_humaine`, exigé par le script gelé, mais son contenu vient de Claude.
- Le modèle vide `annotation_b1_a_remplir.csv` est laissé intact, avec l'empreinte `6e90c417…`. Il reste disponible pour une annotation humaine ultérieure.

## Ce que Claude avait vu avant d'annoter

- Le texte des 29 lignes.
- La répartition automatique **agrégée** des adoptions et des abandons (section 5 de B1_RESULTATS.md : 6, 15, 1, 0 et 3, 4). Il n'avait vu **aucune** classe automatique par ligne.
- Les seuils de V2 (au plus un tiers) et de la borne basse (au moins 14).

## Convention de lecture appliquée, en plus de l'annexe B

- « suivre », « rejoindre » ou « se joindre à » la tendance, la vague ou le mouvement : affirme l'adoption du geste, donc le port. À l'inverse, « ne pas suivre la tendance » ou « la vague » affirme le non-port.
- « rester dans le courant », « dans la courbe » : jugé trop vague pour désigner le geste. Sans autre indice, c'est un doute, donc `ambigue`.
- Une attitude (ironie, refus, opposition) n'est pas un geste. Si `sens`, `raison` ou `publication` dit explicitement « je porte » ou « je ne porte pas le ruban », c'est cette phrase qui fixe la classe.

## Annotation indépendante (mise à jour du 25 novembre 2026)

L'étudiante a lu et confirmé les classes de Claude. Son annotation **ne peut donc plus être indépendante**.

Une annotation à l'aveugle doit être faite par **une autre personne** (par exemple Yannick) :
- sur `annotation_b1_a_remplir.csv`, qui est intact ;
- avec l'annexe B pour seule consigne ;
- sans ouvrir `annotation_b1_claude.csv` ni B1_RESULTATS.md.

Ensuite, on rapporte l'accord observé et le kappa de Cohen entre cette annotation et celle de Claude, et on recalcule le verdict sur l'annotation humaine indépendante.

## Relecture par l'étudiante (25 novembre 2026)

Le 25 novembre 2026, l'étudiante a relu les 29 classes de Claude et les a toutes confirmées, sans annotation indépendante préalable. Le verdict repose donc sur une annotation par un modèle, relue par l'étudiante. Une annotation indépendante (par exemple par Yannick, à l'aveugle) reste possible avec `annotation_b1_a_remplir.csv`, qui est intact.
