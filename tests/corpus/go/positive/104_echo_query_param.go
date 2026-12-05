package corpus

// EXPECT: 1
// echo: one query parameter, named by the literal.
import (
	"log"

	"github.com/labstack/echo/v4"
)

func handler(c echo.Context) error {
	log.Print("token ", c.QueryParam("token"))
	return nil
}
