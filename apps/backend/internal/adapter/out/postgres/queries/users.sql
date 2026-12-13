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
    id,
    telegram_id,
    username,
    first_name,
    last_name,
    language,
    created_at,
    updated_at
FROM users
WHERE id = $1;

-- name: GetUserByTelegramID :one
SELECT
    id,
    telegram_id,
    username,
    first_name,
    last_name,
    language,
    created_at,
    updated_at
FROM users
WHERE telegram_id = $1;

-- name: GetUserByUsername :one
SELECT
    id,
    telegram_id,
    username,
    first_name,
    last_name,
    language,
    created_at,
    updated_at
FROM users
WHERE username = $1;

-- name: UpsertCV :exec
INSERT INTO cvs (
    id,
    user_id,
    file_id,
    path,
    created_at,
    updated_at
) VALUES (
    $1, $2, $3, $4, $5, $6
)
ON CONFLICT (user_id) DO UPDATE SET
    file_id    = EXCLUDED.file_id,
    path       = EXCLUDED.path,
    updated_at = EXCLUDED.updated_at;

-- name: DeleteCVByUserID :exec
DELETE FROM cvs
WHERE user_id = $1;
