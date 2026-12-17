"""Controle final avant `experiences_phase4.py --simuler` (gel Q1/Q2 + additifs A1, S, A3).

Lecture seule. Code 0 seulement si TOUT est conforme :
  empreintes (gel, additifs, manifestes), plan de experiences_phase4, graines,
  absence de runs/p4_exp et des sorties, fichiers geles sans modification Git,
  HEAD present sur une branche distante.

    python3 verifier_gel_q1q2.py
"""
import hashlib
import os
import subprocess
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

GEL = {  # GEL_Q1_Q2.md, simuler.py remplace par l'additif S
    "experiences_phase4.py": "33dc80bb22f19754c0a27d02098bb24e98f479073670ac0d91dd26e3b41a0c6f",
    "analyse_phase4.py": "6a2e09001dbf66a6b80d55c61aaac4084bde94a29abce6e9e8519f9de6959f18",
    "phenomenes.py": "25d7480dd40a0b38949bc04a3d9118f4b9f24ff7f03aad830556465bbaffd21d",
    "reseaux.py": "ba026d4fc734e53beb6a8d369b45e0300212e299c685992c0425310dc8b628a1",
    "graphe_social.py": "01b024a0770e7cf9af2243e9eb6f69a70ab4b181ad5b9d8c71ffd717d5e4fd1d",
    "statistiques.py": "059c67b0bad26d16a4b49ab94ed1bade6a6fbb7193e54c607951c9f5ea501e27",
    "interactions_sociales.py": "3e98ba1c5048223e25e7a5de24e92378dbb50037676fa6771a30e406136f235c",
    "simuler.py": "a3b83b6a25e806a01945d087945002717ea0a65ef8477b15bc46999b3f174955",
    "ephemere/monde_v2.py": "c741a332a9f3f73f03148ce59bbd770cf0c9fef45bb1bb395ff9a9915d49bc6d",
    "ephemere/regles_v2.py": "f677b892a0789b132b3e123beb97438bbb30c2aeb3c7cb8c439e7276da1b52ba",
    "ephemere/boucle_v2.py": "5b0ccd2b045967c5699d2cca8740914a0acf9e3b474060bb2aa4abd47f70a845",
    "ephemere/population_v2.py": "9ba3ad19393bbece821b5d482222dd54ed79f8d150d9650e8af34aba9aff05ab",
    "ephemere/reseau.py": "1470cbfdd70ec8d855e5173720b3b03b5539730f57c82c5c27ddbc809cd194ed",
    "config/tessaline_v2.json": "f432854047a356b368fb238d4275772db4d428868d9fc91a48b05c87f9474810",
    "documentation/phase4/PROTOCOLE_EXPERIMENTAL.md": "2e6d504eaa55deb432286455876e0a06c0ce2bd780cfbd09e8fc972df0eb8c8e",
    "resultats/phase4/calibrage_aa_final.json": "adbbc862eab82f6bcd4812ab3c82959b248c9ca653d9934718119ca164c9fb40",
}
ADDITIFS = {
    "profondeur_contenus.py": "7162aab2c7293d9b4315280b4329d7142194f795d0a5fa86a4d24afcc39ab7e2",
    "tests/test_profondeur_contenus.py": "91862b815264764c5327494c3bc957b9c5927076b4c7f801af372042f92d1da5",
    "resultats/phase4/additif_a1_aa.json": "d7b6cfe8ca29659818679d1b6be2130fbb5e98e8e8f501176ad9466f44b9d58b",
    "tests/croisement_indicateurs_q1q2.py": "cecf4bf304e7f1637e82cc3e1ae032ec17b609774649441bfc1fcea691033a86",
    "intervalles_a3.py": "70dc06ed3fbe5137ac08fd155fc6bf10e4ca8bf1d227e0427ddca0ceae0847e6",
    "tests/test_intervalles_a3.py": "ab0c1181144d0bae446404cab42ed86bad697ba85188e783d3931000722a6c83",
}
MANIFESTES = {
    "resultats/phase4/GEL_Q1_Q2.md": "0ed4d25940bcfa10d273910b7876eedeebf4b532d65f81bbd0d5d8c0742bb530",
    "resultats/phase4/GEL_Q1_Q2_ADDITIF_A1.md": "a5129d0c2fd926a7f7bc47e26e19a7680854a04c8c1aa5326b719bdd80414a67",
    "resultats/phase4/GEL_Q1_Q2_ADDITIF_S.md": "45a5c39101ba5af7b598815c8c9f71dd3c20c3203c16babfb6e4513416ab87bb",
    "resultats/phase4/GEL_Q1_Q2_ADDITIF_A3.md": "d6fb1a3323d24683ae8284f27287cc62c93b04c02234ca141460c409bf614154",
}
SORTIES = ["runs/p4_exp", "resultats/phase4/q1.json", "resultats/phase4/q2.json",
           "resultats/phase4/q2_additif_a1.json", "resultats/phase4/q1_intervalles_a3.json",
           "resultats/phase4/q2_intervalles_a3.json",
           "resultats/phase4/q2_additif_a1_intervalles_a3.json"]


def sha(chemin):
    with open(os.path.join(RACINE, chemin), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def git(*args):
    return subprocess.run(["git", "-C", RACINE, *args], capture_output=True, text=True).stdout.strip()


def controler():
    ecarts = []
    for groupe in (GEL, ADDITIFS, MANIFESTES):
        for f, attendu in groupe.items():
            if not os.path.exists(os.path.join(RACINE, f)):
                ecarts.append(f"absent : {f}")
            elif sha(f) != attendu:
                ecarts.append(f"empreinte differente : {f}")
    import experiences_phase4 as X
    if X.GRAINES != list(range(300, 330)) or (X.AGENTS, X.JOURS) != (50, 25):
        ecarts.append("plan : graines, agents ou jours differents du gel")
    if X.CONDITIONS != {"temoin": [], "cloisonne": ["--cloisonne"],
                        "public_coupe": ["--canal-public-coupe"]}:
        ecarts.append("plan : conditions differentes du gel")
    if (X.ANALYSE["permutations"], X.ANALYSE["graine"], X.ANALYSE["alpha"]) != (9999, 0, 0.05):
        ecarts.append("plan : parametres d'analyse differents du gel")
    for s in SORTIES:
        if os.path.exists(os.path.join(RACINE, s)):
            ecarts.append(f"existe deja : {s}")
    suivis = list(GEL) + list(ADDITIFS) + list(MANIFESTES)
    sales = git("status", "--porcelain", "--", *suivis)
    if sales:
        ecarts.append("fichiers du gel non commites ou modifies :\n" + sales)
    head = git("rev-parse", "HEAD")
    if not git("branch", "-r", "--contains", head):
        ecarts.append(f"HEAD {head[:7]} absent de toute branche distante (non pousse)")
    return ecarts, head


if __name__ == "__main__":
    ecarts, head = controler()
    print(f"HEAD {head} ; Python {sys.version.split()[0]}")
    for e in ecarts:
        print("  ECART", e)
    print("CONFORME : lancement autorise" if not ecarts else f"{len(ecarts)} ecart(s) : NE PAS LANCER")
    sys.exit(1 if ecarts else 0)
