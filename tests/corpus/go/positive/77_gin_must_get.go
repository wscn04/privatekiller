package corpus

// EXPECT: 1
// gin's MustGet reads a request-scoped value by name.
import (
	"log"

	"github.com/gin-gonic/gin"
)

func handler(c *gin.Context) {
	log.Print(c.MustGet("access_token"))
}
