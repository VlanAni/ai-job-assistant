-- name: UpsertUser :one
INSERT INTO users (
    id,
    telegram_id,
    username,
    first_name,
    last_name,
    language,
    created_at,
    updated_at
) VALUES (
    $1, $2, $3, $4,
    $5, $6, $7, $8
)
ON CONFLICT (telegram_id) DO UPDATE SET
    username   = EXCLUDED.username,
    first_name = EXCLUDED.first_name,
    last_name  = EXCLUDED.last_name,
    language   = EXCLUDED.language,
    updated_at = EXCLUDED.updated_at
RETURNING
    id,
    telegram_id,
    username,
    first_name,
    last_name,
    language,
    created_at,
    updated_at,
    (xmax = 0)::boolean AS inserted;

-- name: UpdateUser :exec
UPDATE users
SET
    username = $2,
    first_name = $3,
    last_name = $4,
    language = $5,
    updated_at = $6
WHERE id = $1;

-- name: GetUserByID :one
SELECT
    u.id,
    u.telegram_id,
    u.username,
    u.first_name,
    u.last_name,
    u.language,
    u.created_at,
    u.updated_at,
    c.id AS cv_id,
    c.file_id AS cv_file_id,
    c.path AS cv_path,
    c.created_at AS cv_created_at,
    c.updated_at AS cv_updated_at
FROM users u
LEFT JOIN cvs c ON c.user_id = u.id
WHERE u.id = $1;

-- name: GetUserByTelegramID :one
SELECT
    u.id,
    u.telegram_id,
    u.username,
    u.first_name,
    u.last_name,
    u.language,
    u.created_at,
    u.updated_at,
    c.id AS cv_id,
    c.file_id AS cv_file_id,
    c.path AS cv_path,
    c.created_at AS cv_created_at,
    c.updated_at AS cv_updated_at
FROM users u
LEFT JOIN cvs c ON c.user_id = u.id
WHERE u.telegram_id = $1;

-- name: GetUserByUsername :one
SELECT
    u.id,
    u.telegram_id,
    u.username,
    u.first_name,
    u.last_name,
    u.language,
    u.created_at,
    u.updated_at,
    c.id AS cv_id,
    c.file_id AS cv_file_id,
    c.path AS cv_path,
    c.created_at AS cv_created_at,
    c.updated_at AS cv_updated_at
FROM users u
LEFT JOIN cvs c ON c.user_id = u.id
WHERE LOWER(u.username) = LOWER($1);
