WITH baseline AS (
 SELECT day,gmv,avg(gmv) OVER prior AS prior_mean,stddev_samp(gmv) OVER prior AS prior_sd,
        count(*) OVER prior AS prior_samples
 FROM analytics.daily_operations
 WINDOW prior AS (PARTITION BY extract(isodow FROM day) ORDER BY day ROWS BETWEEN 8 PRECEDING AND 1 PRECEDING)
), scored AS (
 SELECT *, (gmv-prior_mean)/nullif(prior_sd,0) AS z_score FROM baseline WHERE prior_samples=8
)
SELECT day,gmv,prior_mean,z_score,prior_samples FROM scored WHERE abs(z_score)>3 ORDER BY day;
