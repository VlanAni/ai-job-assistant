package dto

import "github.com/google/uuid"

type UpsertUserSettingsInput struct {
	UserID          uuid.UUID
	Skills          []string
	Grade           *string
	EmploymentTypes []string
	Location        *string
}

type UpsertUserSettingsOutput UserSettingsDTO
