SELECT payout, count(*) AS n, sum(cents) AS total
FROM events WHERE eligible = 1 GROUP BY payout
