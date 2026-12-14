
{{ config(tags=['ai']) }}

SELECT
    rr.city,
    e.topic,
    e.sentiment_label,
    COUNT(DISTINCT rr.review_id) AS reviews,
    ROUND(AVG(e.sentiment_score), 3) AS avg_sentiment_score,
    ROUND(AVG(rr.rating), 2) AS avg_star_rating,
    COUNT(DISTINCT CASE
        WHEN e.key_issue IS NOT NULL THEN rr.review_id
    END) AS flagged_issues

FROM {{ source('ai', 'review_enriched') }} e

INNER JOIN {{ ref('stg_reviews') }} rr
    ON e.review_id = rr.review_id

GROUP BY
    rr.city,
    e.topic,
    e.sentiment_label
