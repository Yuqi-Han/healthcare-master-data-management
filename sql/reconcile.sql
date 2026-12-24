SELECT c.source, COUNT(*) AS records, COUNT(DISTINCT c.mpi) AS distinct_masters,
 SUM(CASE WHEN g.size > 1 THEN 1 ELSE 0 END) AS linked,
 SUM(CASE WHEN g.mpi IS NULL THEN 1 ELSE 0 END) AS orphaned
FROM crosswalk c LEFT JOIN golden g ON c.mpi=g.mpi
GROUP BY c.source ORDER BY c.source
