package dto

import "github.com/google/uuid"

type UpsertUserCVInput struct {
	UserID uuid.UUID
	FileID string
	Path   string
}

type UpsertUserCVOutput CVDTO
