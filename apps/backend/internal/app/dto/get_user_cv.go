package dto

import "github.com/google/uuid"

type GetUserCVInput struct {
	UserID uuid.UUID
}

type GetUserCVOutput CVDTO
