-- C8 : comportement selon la taille de population (regles v1, montrable en direct par Kafka, 5 graines)
WITH par_run AS (
  SELECT r.serie, r.nb_agents, r.run, MAX(i.taux_adoption) AS pic,
         (SELECT i2.jour FROM indicateurs i2 WHERE i2.run = r.run
          ORDER BY i2.taux_adoption DESC, i2.jour LIMIT 1) AS jour_pic,
         (SELECT i3.taux_adoption FROM indicateurs i3 WHERE i3.run = r.run
          ORDER BY i3.releve DESC LIMIT 1) AS finale,
         (SELECT MAX(i4.part_sens_dominant) FROM indicateurs i4 WHERE i4.run = r.run AND i4.jour > 0) AS accord_max
  FROM runs r JOIN indicateurs i USING (run)
  WHERE r.serie LIKE 'c8_v1_n%'
  GROUP BY r.run)
SELECT nb_agents, COUNT(*) AS runs,
       ROUND(AVG(pic), 3) AS pic_moyen, ROUND(MIN(pic), 3) AS pic_min, ROUND(MAX(pic), 3) AS pic_max,
       ROUND(AVG(jour_pic), 1) AS jour_pic_moyen, MIN(jour_pic) AS jour_pic_min, MAX(jour_pic) AS jour_pic_max,
       ROUND(AVG(finale), 3) AS finale_moyenne, ROUND(MIN(finale), 3) AS finale_min,
       ROUND(MAX(finale), 3) AS finale_max
FROM par_run GROUP BY nb_agents ORDER BY nb_agents;
