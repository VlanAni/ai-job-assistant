package dto

type PatchUserRequest struct {
	ID        string  `param:"id"`
	Username  *string `json:"username"`
	FirstName *string `json:"first_name"`
	LastName  *string `json:"last_name"`
	Language  *string `json:"language"`
}

type PatchUserResponse UserResponse
