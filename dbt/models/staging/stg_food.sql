SELECT
    f_id AS food_id,
    item as food_name,
    initcap(veg_or_non_veg) as veg_or_non_veg
FROM {{source('raw', 'food')}}
WHERE f_id IS NOT NULL