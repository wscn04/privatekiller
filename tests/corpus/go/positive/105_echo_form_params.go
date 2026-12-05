package corpus

// EXPECT: 1
// echo: every form parameter.
import (
	"log"

	"github.com/labstack/echo/v4"
)

func handler(c echo.Context) error {
	params, _ := c.FormParams()
	log.Print("form ", params)
	return nil
}
