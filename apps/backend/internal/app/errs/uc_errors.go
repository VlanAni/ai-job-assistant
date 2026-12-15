package errs

import (
	"errors"
)

/*
================ Invalidation & Conflicts ================
*/
var (
	ErrInvalidInput = errors.New("invalid input")
)

/*
================ Postgres failures ================
*/
var (
	ErrCreateMenuCategoryDB = errors.New("failed to create menu category using db")
	ErrGetMenuCategoryDB    = errors.New("failed to get menu category using db")
	ErrUpdateMenuCategoryDB = errors.New("failed to update menu category using db")
	ErrListMenuCategoriesDB = errors.New("failed to get a list of categories using db")

	ErrCreateVacancyDB       = errors.New("failed to create vacancy using db")
	ErrCreateManyVacanciesDB = errors.New("failed to create many vacancies using db")
	ErrGetVacancyDB          = errors.New("failed to get vacancy using db")
	ErrListVacanciesDB       = errors.New("failed to get a list of vacancies using db")

	ErrCreateOrderDB        = errors.New("failed to create order using db")
	ErrGetOrderDB           = errors.New("failed to get order using db")
	ErrUpdateOrderDB        = errors.New("failed to update order using db")
	ErrListOrdersByStatusDB = errors.New("failed to get a list of orders by status using db")

	ErrCreateOrderStatusHistoryDB = errors.New("failed to create order status history using db")

	ErrVacancyNotFound             = errors.New("vacancy not found")
	ErrRestaurantNotFound          = errors.New("restaurant not found")
	ErrGetRestaurantByApiKeyHashDB = errors.New("failed to get restaurant by api key hash using db")
	ErrCreateRestaurantDB          = errors.New("failed to create restaurant using db")
	ErrGenerateAPIKey              = errors.New("failed to generate api key")

	ErrVacancyAlreadyExists = errors.New("vacancy with given external id already exists")

	ErrUserNotFound          = errors.New("user not found")
	ErrUsernameAlreadyExists = errors.New("user with given username already exists")

	ErrGetUserDB    = errors.New("failed to get user using db")
	ErrUpdateUserDB = errors.New("failed to update user using db")
	ErrUpsertUserDB = errors.New("failed to upsert user using db")

	ErrCVNotFound = errors.New("cv not found")

	ErrGetCVDB    = errors.New("failed to get cv using db")
	ErrUpsertCVDB = errors.New("failed to upsert cv using db")
	ErrDeleteCVDB = errors.New("failed to delete cv using db")

	ErrUserSettingsNotFound = errors.New("user settings not found")

	ErrGetUserSettingsDB    = errors.New("failed to get user settings using db")
	ErrUpsertUserSettingsDB = errors.New("failed to upsert user settings using db")
)
