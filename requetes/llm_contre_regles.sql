-- E1 : memes graines (100 a 104), regles seules contre population hybride LLM
WITH par_run AS (
  SELECT r.serie, r.run, r.graine, r.agents_llm,
         MAX(i.taux_adoption) AS pic,
         (SELECT i2.jour FROM indicateurs i2 WHERE i2.run = r.run
          ORDER BY i2.taux_adoption DESC, i2.jour LIMIT 1) AS jour_pic,
         (SELECT i3.taux_adoption FROM indicateurs i3 WHERE i3.run = r.run
          ORDER BY i3.releve DESC LIMIT 1) AS adoption_finale,
         (SELECT i4.sens_dominant FROM indicateurs i4 WHERE i4.run = r.run
          ORDER BY i4.releve DESC LIMIT 1) AS sens_final
  FROM runs r JOIN indicateurs i USING (run)
  WHERE r.serie IN ('exp_complet_baseline', 'exp_complet_llm_synchrone',
                    'exp_reference_llm_reference')
  GROUP BY r.run)
SELECT serie, COUNT(*) AS runs, MAX(agents_llm) AS agents_llm,
       ROUND(AVG(pic), 3) AS pic_moyen, ROUND(MIN(pic), 3) AS pic_min, ROUND(MAX(pic), 3) AS pic_max,
       ROUND(AVG(jour_pic), 1) AS jour_pic_moyen,
       ROUND(AVG(adoption_finale), 3) AS finale_moyenne,
       ROUND(MIN(adoption_finale), 3) AS finale_min, ROUND(MAX(adoption_finale), 3) AS finale_max,
       GROUP_CONCAT(sens_final, ' ') AS sens_dominant_final
FROM par_run GROUP BY serie ORDER BY serie;
