package corpus

// EXPECT: 1
// gin: GetQuery returns the value and whether it was present.
import (
	"log"

	"github.com/gin-gonic/gin"
)

func handler(c *gin.Context) {
	value, _ := c.GetQuery("access_token")
	log.Print("query ", value)
}
