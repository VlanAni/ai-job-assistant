-- name: CreateVacancy :exec
INSERT INTO vacancies (
    id,
    external_id,
    source,
    title,
    company,
    salary_text,
    salary_from,
    salary_to,
    currency,
    grade,
    employment_types,
    location_text,
    country,
    city,
    description,
    url,
    published_at,
    parsed_at
) VALUES (
    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
    $11, $12, $13, $14, $15, $16, $17, $18
);

-- name: CreateManyVacancies :batchone
INSERT INTO vacancies (
    id,
    external_id,
    source,
    title,
    company,
    salary_text,
    salary_from,
    salary_to,
    currency,
    grade,
    employment_types,
    location_text,
    country,
    city,
    description,
    url,
    published_at,
    parsed_at
) VALUES (
    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
    $11, $12, $13, $14, $15, $16, $17, $18
)
ON CONFLICT (source, external_id) DO NOTHING
RETURNING id;

-- name: GetVacancy :one
SELECT
    id,
    external_id,
    source,
    title,
    company,
    salary_text,
    salary_from,
    salary_to,
    currency,
    grade,
    employment_types,
    location_text,
    country,
    city,
    description,
    url,
    published_at,
    parsed_at
FROM vacancies
WHERE id = $1;

-- name: ListVacancies :many
SELECT
    id,
    external_id,
    source,
    title,
    company,
    salary_text,
    salary_from,
    salary_to,
    currency,
    grade,
    employment_types,
    location_text,
    country,
    city,
    description,
    url,
    published_at,
    parsed_at,
    COUNT(*) OVER() AS total_count
FROM vacancies
WHERE (sqlc.narg(source)::text IS NULL OR source = sqlc.narg(source))
  AND (sqlc.narg(company)::text IS NULL OR company ILIKE '%' || sqlc.narg(company) || '%')
  AND (
      sqlc.narg(location)::text IS NULL
      OR location_text ILIKE '%' || sqlc.narg(location) || '%'
      OR country ILIKE '%' || sqlc.narg(location) || '%'
      OR city ILIKE '%' || sqlc.narg(location) || '%'
  )
ORDER BY published_at DESC
LIMIT sqlc.arg(row_limit) OFFSET sqlc.arg(row_offset);