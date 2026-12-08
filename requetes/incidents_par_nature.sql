-- A4 : incidents par nature et par serie, rapportes aux decisions LLM
WITH dec AS (
  SELECT r.serie, COUNT(*) AS decisions_llm
  FROM decisions d JOIN runs r USING (run)
  WHERE d.moteur LIKE 'llm%' GROUP BY r.serie)
SELECT r.serie, i.nature, COUNT(*) AS incidents, dec.decisions_llm,
       ROUND(100.0 * COUNT(*) / dec.decisions_llm, 2) AS pour_100_decisions
FROM incidents i JOIN runs r USING (run) JOIN dec USING (serie)
WHERE r.serie LIKE 'exp_%' OR r.serie LIKE 'explo_%'
GROUP BY r.serie, i.nature ORDER BY r.serie, incidents DESC;
