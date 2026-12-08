-- C6 : controles et violations de coherence temporelle, par serie
SELECT serie, COUNT(*) AS runs, SUM(c6_controles) AS controles, SUM(c6_violations) AS violations
FROM runs WHERE c6_controles IS NOT NULL AND c6_controles > 0
GROUP BY serie ORDER BY serie;
