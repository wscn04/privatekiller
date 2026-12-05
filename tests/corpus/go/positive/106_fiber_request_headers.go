package corpus

// EXPECT: 1
// fiber: all request headers.
import (
	"log"

	"github.com/gofiber/fiber/v2"
)

func handler(c *fiber.Ctx) error {
	log.Print("headers ", c.GetReqHeaders())
	return nil
}
