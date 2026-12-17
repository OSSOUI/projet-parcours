"""LLM simule pour les tests de la V2 (lots 2 a 4) : aucun appel reseau.

La reponse ne depend que de (graine, cle d'appel) : deux runs avec la meme
graine recoivent les memes reponses, quel que soit l'ordre des appels. La
latence rapportee peut varier d'un run a l'autre (latence="aleatoire") : c'est
ce qui permet de verifier que le temps simule V2 n'en depend pas (lot 3).
"""
import hashlib
import json
import random

from ephemere.contrat import SENS

CATEGORIES = sorted(SENS)
SENS_LIBRES = ["un fil entre amis", "un petit signe de l'atelier", "rien de special",
               "une blague qui dure", "un souvenir de la semaine", "juste une couleur"]


class ClientSimule:
    temperature = 0.9

    def __init__(self, graine=0, latence="fixe", p_porte=0.5, adresser=False):
        self.graine = graine
        # adresser (lot 6) : une fois sur deux, un message a une personne du groupe
        # (prise dans la consigne), pour creer des souvenirs d'echanges. Faux par
        # defaut : les reponses des tests existants ne changent pas.
        self.adresser = adresser
        self.latence = latence
        self.p_porte = p_porte
        self.derniere_mesure = {}
        self.dernier_brut = None
        self.consignes = []          # (cle, systeme, consigne), pour les tests
        self.appels = 0
        self._hasard_latence = random.Random()   # volontairement NON graine

    def _h(self, cle, sel):
        return int(hashlib.sha256(f"{self.graine}:{cle}:{sel}".encode()).hexdigest()[:8], 16)

    def json(self, systeme, consigne, taille="llm_grand", essais=3, schema=None, cle=None,
             max_tokens=None):
        self.appels += 1
        self.consignes.append((cle, systeme, consigne))
        if self.latence == "aleatoire":
            lat = round(self._hasard_latence.uniform(0.5, 60.0), 3)
        else:
            lat = 2.0
        self.derniere_mesure = {"taille": taille, "modele": f"simule-{taille}",
                                "latence_s": lat, "attente_s": 0.0, "essais": 1,
                                "tokens_entree": len(consigne) // 4, "tokens_sortie": 40,
                                "graine": self._h(cle, "g")}
        porte = (self._h(cle, "porte") % 1000) / 1000 < self.p_porte
        reponse = {"porte": porte,
                   "categorie": CATEGORIES[self._h(cle, "cat") % len(CATEGORIES)],
                   "sens": "a voir",
                   "raison": "je verrai bien demain",
                   "publication": "", "destinataire": ""}
        marque = "Dans ton groupe il y a : "
        if self.adresser and marque in consigne and self._h(cle, "adresse") % 2 == 0:
            noms = consigne.split(marque, 1)[1].split(".", 1)[0].split(", ")
            reponse["destinataire"] = noms[self._h(cle, "qui") % len(noms)]
            reponse["publication"] = "on en parle demain ?"
        if "sens_libre" in consigne:
            # V2 : description libre ; categorie parfois "autre", parfois omise.
            reponse["sens_libre"] = SENS_LIBRES[self._h(cle, "libre") % len(SENS_LIBRES)]
            choix = CATEGORIES + ["autre", None]
            cat = choix[self._h(cle, "cat") % len(choix)]
            if cat is None:
                del reponse["categorie"]
            else:
                reponse["categorie"] = cat
        self.dernier_brut = json.dumps(reponse, ensure_ascii=False)
        return dict(reponse)

    def empreintes(self):
        return {"llm_grand": None, "llm_petit": None}

    def bilan(self):
        return {"appels": self.appels, "tokens_entree": 0, "tokens_sortie": 0,
                "temps_llm_s": 0.0, "temps_attente_s": 0.0, "erreurs": 0,
                "fournisseur": "simule", "par_taille": {}}
