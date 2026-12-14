package dto

import "github.com/google/uuid"

type GetUserInput struct {
	ID uuid.UUID
}

type GetUserOutput UserDTO
