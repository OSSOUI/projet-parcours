-- E1 / E2 : courbe d'adoption moyenne par jour et dispersion entre runs (memes graines)
SELECT i.jour,
  ROUND(AVG(CASE WHEN r.serie = 'exp_complet_baseline' THEN i.taux_adoption END), 3) AS regles_moy,
  ROUND(MIN(CASE WHEN r.serie = 'exp_complet_baseline' THEN i.taux_adoption END), 3) AS regles_min,
  ROUND(MAX(CASE WHEN r.serie = 'exp_complet_baseline' THEN i.taux_adoption END), 3) AS regles_max,
  ROUND(AVG(CASE WHEN r.serie = 'exp_complet_llm_synchrone' THEN i.taux_adoption END), 3) AS llm_moy,
  ROUND(MIN(CASE WHEN r.serie = 'exp_complet_llm_synchrone' THEN i.taux_adoption END), 3) AS llm_min,
  ROUND(MAX(CASE WHEN r.serie = 'exp_complet_llm_synchrone' THEN i.taux_adoption END), 3) AS llm_max,
  ROUND(AVG(CASE WHEN r.serie = 'exp_reference_llm_reference' THEN i.taux_adoption END), 3) AS reference_moy
FROM indicateurs i JOIN runs r USING (run)
WHERE r.serie IN ('exp_complet_baseline', 'exp_complet_llm_synchrone', 'exp_reference_llm_reference')
GROUP BY i.jour ORDER BY i.jour;
