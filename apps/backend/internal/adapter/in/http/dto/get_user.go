package dto

type GetUserRequest struct {
	ID string `param:"id"`
}

type GetUserResponse UserResponse
