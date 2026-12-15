package dto

type UpsertUserInput struct {
	TelegramID int64
	Username   *string
	FirstName  *string
	LastName   *string
	Language   *string
}

type UpsertUserOutput struct {
	User    UserDTO
	Created bool
}
