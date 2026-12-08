-- B3 / E2 : adoption au pic, socle contre temoin cloisonne (30 graines communes, regles)
WITH pic AS (
  SELECT r.serie, r.run, r.graine, MAX(i.taux_adoption) AS pic
  FROM runs r JOIN indicateurs i USING (run)
  WHERE r.serie IN ('exp_socle_baseline', 'exp_socle_temoin_cloisonne')
  GROUP BY r.run),
rang AS (
  SELECT serie, pic, ROW_NUMBER() OVER (PARTITION BY serie ORDER BY pic) AS k,
         COUNT(*) OVER (PARTITION BY serie) AS n
  FROM pic)
SELECT serie, MAX(n) AS runs,
       ROUND(AVG(CASE WHEN k IN ((n + 1) / 2, (n + 2) / 2) THEN pic END), 3) AS mediane_pic,
       ROUND(MIN(pic), 3) AS min_pic, ROUND(MAX(pic), 3) AS max_pic,
       ROUND(AVG(pic), 3) AS moyenne_pic
FROM rang GROUP BY serie ORDER BY serie;
