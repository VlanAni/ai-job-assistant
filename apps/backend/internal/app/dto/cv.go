package dto

import (
	"time"

	"github.com/google/uuid"
)

type CVDTO struct {
	ID        uuid.UUID
	UserID    uuid.UUID
	FileID    string
	Path      string
	CreatedAt time.Time
	UpdatedAt time.Time
}
