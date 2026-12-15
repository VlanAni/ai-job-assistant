package dto

type UpsertUserRequest struct {
	TelegramID int64   `json:"telegram_id"`
	Username   *string `json:"username"`
	FirstName  *string `json:"first_name"`
	LastName   *string `json:"last_name"`
	Language   *string `json:"language"`
}

type UpsertUserResponse UserResponse
