package corpus

// EXPECT: 0
// zerolog with an identifier field only.
import "github.com/rs/zerolog/log"

func paid(orderID string) {
	log.Info().Str("order_id", orderID).Msg("paid")
}
