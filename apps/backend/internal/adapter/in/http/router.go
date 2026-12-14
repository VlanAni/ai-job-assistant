package http

import (
	"log/slog"
	"net/http"

	"github.com/labstack/echo/v4"
	"github.com/labstack/echo/v4/middleware"
)

type Router struct {
	Vacancy *VacancyHandler
	User    *UserHandler
	log     *slog.Logger
}

func NewRouter(vacancy *VacancyHandler, user *UserHandler, log *slog.Logger) *Router {
	return &Router{
		Vacancy: vacancy,
		User:    user,
		log:     log,
	}
}

func (r *Router) InitRoutes() *echo.Echo {
	router := echo.New()
	router.HTTPErrorHandler = HTTPErrorHandler(r.log)

	// TODO: Switch it to the editable list of ips (config)
	router.Use(middleware.CORSWithConfig(middleware.CORSConfig{
		AllowOrigins: []string{"*"},
		AllowMethods: []string{http.MethodGet, http.MethodPut, http.MethodPatch, http.MethodPost, http.MethodDelete, http.MethodOptions},
		AllowHeaders: []string{echo.HeaderOrigin, echo.HeaderContentType, echo.HeaderAccept, echo.HeaderAuthorization, "X-API-Key"},
	}))

	router.Use(middleware.RequestID())
	router.Use(middleware.Recover())
	router.Use(middleware.RequestLogger())

	// --- HEALTH CHECK ---
	router.GET("/health", func(c echo.Context) error {
		return c.JSON(http.StatusOK, map[string]string{"status": "ok"})
	})

	// --- SWAGGER ---
	// TODO: Add swagger
	//router.File("/swagger/doc.json", "api/openapi.yaml")

	//router.GET("/swagger", func(c echo.Context) error {
	//	return c.Redirect(http.StatusMovedPermanently, "/swagger/index.html")
	//})
	//
	//router.GET("/swagger/*", echoSwagger.WrapHandler)

	// --- API V1 ---
	v1 := router.Group("/api/v1")
	{
		// --- USERS ---
		users := v1.Group("/users")
		{
			users.POST("", r.User.Upsert)
			users.GET("/lookup", r.User.Lookup)
			users.GET("/:id", r.User.Get)
			users.PATCH("/:id", r.User.Patch)
			users.GET("/:id/cv", r.User.GetCV)
			users.POST("/:id/cv", r.User.UpsertCV)
			users.DELETE("/:id/cv", r.User.DeleteCV)
			users.GET("/:id/settings", r.User.GetSettings)
			users.PUT("/:id/settings", r.User.UpsertSettings)
		}

		// --- VACANCIES ---
		vacancies := v1.Group("/vacancies")
		{
			vacancies.GET("", r.Vacancy.List)
			vacancies.POST("", r.Vacancy.Create)
			vacancies.POST("/batch", r.Vacancy.Insert)
			vacancies.GET("/:id", r.Vacancy.Get)
		}
	}

	return router
}
