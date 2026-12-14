package dto

type LookupUserRequest struct {
	TelegramID *int64  `query:"telegram_id"`
	Username   *string `query:"username"`
}

type LookupUserResponse UserResponse
