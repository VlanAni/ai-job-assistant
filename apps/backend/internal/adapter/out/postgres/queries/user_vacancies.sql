-- name: SaveMatchResults :batchone
INSERT INTO user_vacancies (
    id,
    user_id,
    vacancy_id,
    match_score,
    ai_summary,
    created_at,
    updated_at
) VALUES (
    $1, $2, $3, $4, $5, $6, $7
)
ON CONFLICT (user_id, vacancy_id) DO UPDATE SET
    match_score = EXCLUDED.match_score,
    ai_summary  = EXCLUDED.ai_summary,
    updated_at  = EXCLUDED.updated_at
RETURNING id;

-- name: ListPendingMatchingTasks :many
SELECT
    u.id AS user_id,
    v.id AS vacancy_id,
    s.id AS settings_id,
    s.skills,
    s.grade AS settings_grade,
    s.employment_types AS settings_employment_types,
    s.location AS settings_location,
    s.updated_at AS settings_updated_at,
    c.path AS cv_path,
    v.external_id,
    v.source,
    v.title,
    v.company,
    v.salary_text,
    v.salary_from,
    v.salary_to,
    v.currency,
    v.grade,
    v.employment_types,
    v.location_text,
    v.country,
    v.city,
    v.description,
    v.url,
    v.published_at,
    v.parsed_at
FROM users u
JOIN user_settings s ON s.user_id = u.id
CROSS JOIN vacancies v
LEFT JOIN cvs c ON c.user_id = u.id
WHERE NOT EXISTS (
    SELECT 1
    FROM user_vacancies uv
    WHERE uv.user_id = u.id
      AND uv.vacancy_id = v.id
      AND uv.match_score IS NOT NULL
)
ORDER BY v.published_at DESC
LIMIT $1;

-- name: ListUserRecommendations :many
SELECT
    uv.id,
    uv.user_id,
    uv.vacancy_id,
    uv.match_score,
    uv.ai_summary,
    uv.cover_letter,
    uv.is_seen,
    uv.is_favorite,
    uv.created_at,
    uv.updated_at,
    v.external_id,
    v.source,
    v.title,
    v.company,
    v.salary_text,
    v.salary_from,
    v.salary_to,
    v.currency,
    v.grade,
    v.employment_types,
    v.location_text,
    v.country,
    v.city,
    v.description,
    v.url,
    v.published_at,
    v.parsed_at,
    COUNT(*) OVER() AS total_count
FROM user_vacancies uv
JOIN vacancies v ON v.id = uv.vacancy_id
WHERE uv.user_id = $1
  AND uv.match_score IS NOT NULL
  AND (sqlc.narg(min_score)::int IS NULL OR uv.match_score >= sqlc.narg(min_score))
  AND (sqlc.narg(is_seen)::bool IS NULL OR uv.is_seen = sqlc.narg(is_seen))
  AND (sqlc.narg(is_favorite)::bool IS NULL OR uv.is_favorite = sqlc.narg(is_favorite))
ORDER BY uv.match_score DESC, uv.created_at DESC
LIMIT sqlc.arg(row_limit) OFFSET sqlc.arg(row_offset);

-- name: GetUserRecommendation :one
SELECT
    uv.id,
    uv.user_id,
    uv.vacancy_id,
    uv.match_score,
    uv.ai_summary,
    uv.cover_letter,
    uv.is_seen,
    uv.is_favorite,
    uv.created_at,
    uv.updated_at,
    v.external_id,
    v.source,
    v.title,
    v.company,
    v.salary_text,
    v.salary_from,
    v.salary_to,
    v.currency,
    v.grade,
    v.employment_types,
    v.location_text,
    v.country,
    v.city,
    v.description,
    v.url,
    v.published_at,
    v.parsed_at
FROM user_vacancies uv
JOIN vacancies v ON v.id = uv.vacancy_id
WHERE uv.user_id = $1
  AND uv.vacancy_id = $2;

-- name: UpdateUserVacancyFlags :one
UPDATE user_vacancies
SET
    is_seen = COALESCE(sqlc.narg(is_seen), is_seen),
    is_favorite = COALESCE(sqlc.narg(is_favorite), is_favorite),
    updated_at = now()
WHERE user_id = $1
  AND vacancy_id = $2
RETURNING
    id,
    user_id,
    vacancy_id,
    match_score,
    ai_summary,
    cover_letter,
    is_seen,
    is_favorite,
    created_at,
    updated_at;

-- name: UpdateUserVacancyCoverLetter :one
UPDATE user_vacancies
SET
    cover_letter = $3,
    updated_at = now()
WHERE user_id = $1
  AND vacancy_id = $2
RETURNING
    id,
    user_id,
    vacancy_id,
    match_score,
    ai_summary,
    cover_letter,
    is_seen,
    is_favorite,
    created_at,
    updated_at;
