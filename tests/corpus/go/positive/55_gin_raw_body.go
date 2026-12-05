package corpus

// EXPECT: 1
// gin's GetRawData returns the raw request body.
import (
	"log"

	"github.com/gin-gonic/gin"
)

func handle(c *gin.Context) {
	body, _ := c.GetRawData()
	log.Printf("body=%s", body)
}
