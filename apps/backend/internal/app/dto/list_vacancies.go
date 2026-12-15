package dto

type ListVacanciesInput struct {
	Source   *string
	Company  *string
	Location *string
	Limit    int32
	Offset   int32
}

type ListVacanciesOutput struct {
	Items  []VacancyDTO
	Limit  int32
	Offset int32
}
