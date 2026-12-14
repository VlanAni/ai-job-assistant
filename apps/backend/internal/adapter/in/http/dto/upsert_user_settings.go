package dto

type UpsertUserSettingsRequest struct {
	ID              string   `param:"id"`
	Skills          []string `json:"skills"`
	Grade           *string  `json:"grade"`
	EmploymentTypes []string `json:"employment_types"`
	Location        *string  `json:"location"`
}

type UpsertUserSettingsResponse UserSettingsResponse
