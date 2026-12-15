package dto

type GetUserCVRequest struct {
	ID string `param:"id"`
}

type GetUserCVResponse CVResponse
