package dto

type GetUserSettingsRequest struct {
	ID string `param:"id"`
}

type GetUserSettingsResponse UserSettingsResponse
