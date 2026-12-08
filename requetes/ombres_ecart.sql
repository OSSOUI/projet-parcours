-- B4 / A2 : part des decisions LLM dont l'ombre ne donne pas le meme sens, par masque et par run
SELECT o.run, o.masque, COUNT(*) AS paires,
       SUM(o.categorie <> o.reel_categorie) AS sens_different,
       ROUND(1.0 * SUM(o.categorie <> o.reel_categorie) / COUNT(*), 3) AS part,
       SUM(COALESCE(o.porte, -1) <> COALESCE(o.reel_porte, -1)) AS port_different
FROM ombres o WHERE o.valide = 1 AND o.reel_valide = 1
GROUP BY o.run, o.masque ORDER BY o.run, o.masque;
