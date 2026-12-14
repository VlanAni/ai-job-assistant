package dto

type UpsertUserCVRequest struct {
	ID     string `param:"id"`
	FileID string `json:"cv_file_id"`
	Path   string `json:"cv_path"`
}

type UpsertUserCVResponse CVResponse
