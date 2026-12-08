-- E4 : cout moyen d'un run par serie (appels, tokens, duree, energie)
SELECT serie, COUNT(*) AS runs, MAX(agents_llm) AS agents_llm,
       ROUND(AVG(appels), 0) AS appels, ROUND(AVG(tokens_entree), 0) AS tokens_entree,
       ROUND(AVG(tokens_sortie), 0) AS tokens_sortie,
       ROUND(AVG(duree_run_s) / 60.0, 1) AS duree_min,
       ROUND(MIN(duree_run_s) / 60.0, 1) AS duree_min_min, ROUND(MAX(duree_run_s) / 60.0, 1) AS duree_min_max,
       ROUND(AVG(kwh) * 1000, 2) AS wh, ROUND(AVG(co2_kg) * 1000, 2) AS g_co2,
       ROUND(AVG(incidents), 1) AS incidents
FROM runs
WHERE serie LIKE 'exp_%' AND appels IS NOT NULL
GROUP BY serie ORDER BY appels DESC, serie;
