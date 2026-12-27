WITH requested(a, b) AS (VALUES ('FIRST_DIGEST', 'SECOND_DIGEST')),
visits AS (
  SELECT digest, received_at, freshness, address_tag, operator_tag, observation, canvas
  FROM redemptions JOIN evidence USING (receipt)
    JOIN quality USING (receipt) JOIN consents USING (receipt)
  WHERE revision = 'study-v1' AND digest IN (SELECT a FROM requested UNION ALL SELECT b FROM requested)
),
pair AS (
  SELECT r.received_at - l.received_at AS elapsed_s, r.freshness AS marker,
    CASE WHEN l.address_tag IS NULL OR r.address_tag IS NULL THEN 'unverified'
         WHEN l.address_tag = r.address_tag THEN 'same' ELSE 'diff' END AS edge,
    CASE WHEN l.operator_tag IS NULL OR r.operator_tag IS NULL THEN 'unverified'
         WHEN l.operator_tag = r.operator_tag THEN 'same' ELSE 'diff' END AS net,
    l.observation AS first_obs, r.observation AS next_obs, l.canvas AND r.canvas AS both_opted_in
  FROM requested JOIN visits l ON l.digest = a JOIN visits r ON r.digest = b
  WHERE a <> b AND r.received_at >= l.received_at
),
comparison AS (
  SELECT elapsed_s, marker, edge, net, x.key AS idx,
    CASE WHEN x.key = 4 AND NOT both_opted_in THEN 'unpaired'
         WHEN json_extract(x.value, '$.status') IS NOT 'available'
           OR json_extract(y.value, '$.status') IS NOT 'available'
           OR json_extract(x.value, '$.token') IS NULL
           OR json_extract(y.value, '$.token') IS NULL THEN 'unpaired'
         WHEN json_extract(x.value, '$.token') = json_extract(y.value, '$.token') THEN 'same'
         ELSE 'diff' END AS result
  FROM pair JOIN json_each(first_obs, '$.groups') x
    JOIN json_each(next_obs, '$.groups') y ON y.key = x.key
)
SELECT elapsed_s, marker, edge, net,
  MAX(result) FILTER (WHERE idx = 0) AS environment,
  MAX(result) FILTER (WHERE idx = 1) AS display,
  MAX(result) FILTER (WHERE idx = 2) AS hardware,
  MAX(result) FILTER (WHERE idx = 3) AS region,
  MAX(result) FILTER (WHERE idx = 4) AS drawing
FROM comparison GROUP BY elapsed_s, marker, edge, net HAVING COUNT(*) = 5;
