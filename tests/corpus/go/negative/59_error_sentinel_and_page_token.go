package corpus

// EXPECT: 0
// An error sentinel named after what went wrong, and a pagination token.
import (
	"errors"
	"fmt"
	"log"
)

var ErrInvalidPageToken = errors.New("invalid page token")

func list(pageToken string, err error) error {
	log.Print("next page ", pageToken)
	return fmt.Errorf("failed to parse page token: %w: %w", ErrInvalidPageToken, err)
}
