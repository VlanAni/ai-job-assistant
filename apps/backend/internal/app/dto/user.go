package dto

import (
	"time"

	"github.com/google/uuid"
)

type UserDTO struct {
	ID         uuid.UUID
	TelegramID int64
	Username   *string
	FirstName  *string
	LastName   *string
	Language   string
	CreatedAt  time.Time
	UpdatedAt  time.Time
}
