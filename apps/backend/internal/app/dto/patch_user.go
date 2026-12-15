package dto

import "github.com/google/uuid"

type PatchUserInput struct {
	ID        uuid.UUID
	Username  *string
	FirstName *string
	LastName  *string
	Language  *string
}

type PatchUserOutput UserDTO
