SELECT n.source, count(*) AS cases, sum(q.breached) AS breaches,
 sum(case when q.status='Closed' then 1 else 0 end) AS closed
FROM queue q JOIN normalized n ON n.record=q.left_id
GROUP BY n.source ORDER BY n.source
