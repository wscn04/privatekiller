package corpus

// EXPECT: 0
// echo: a harmless query parameter.
import (
	"log"

	"github.com/labstack/echo/v4"
)

func handler(c echo.Context) error {
	log.Print("page ", c.QueryParam("page"))
	return nil
}
