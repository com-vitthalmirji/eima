SELECT payout, count(*) AS n,
       CAST(sum(CAST(cents AS DECIMAL(20,2)) - CAST(fee AS DECIMAL(20,2))) AS BIGINT) AS total
FROM events JOIN fees ON payout = id
WHERE eligible = 1 GROUP BY payout
