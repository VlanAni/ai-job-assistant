package dto

type LookupUserInput struct {
	TelegramID *int64
	Username   *string
}

type LookupUserOutput UserDTO
