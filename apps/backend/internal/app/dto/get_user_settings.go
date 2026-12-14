package dto

import "github.com/google/uuid"

type GetUserSettingsInput struct {
	UserID uuid.UUID
}

type GetUserSettingsOutput UserSettingsDTO
