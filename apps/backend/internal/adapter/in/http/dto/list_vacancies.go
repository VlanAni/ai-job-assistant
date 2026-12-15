package dto

type ListVacanciesRequest struct {
	Source   *string `query:"source"`
	Company  *string `query:"company"`
	Location *string `query:"location"`
	Limit    int32   `query:"limit"`
	Offset   int32   `query:"offset"`
}

type ListVacanciesResponse struct {
	Items  []VacancyResponse `json:"items"`
	Limit  int32             `json:"limit"`
	Offset int32             `json:"offset"`
}
