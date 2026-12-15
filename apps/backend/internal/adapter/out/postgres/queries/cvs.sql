-- name: GetCVByUserID :one
SELECT
    id,
    user_id,
    file_id,
    path,
    created_at,
    updated_at
FROM cvs
WHERE user_id = $1;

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
