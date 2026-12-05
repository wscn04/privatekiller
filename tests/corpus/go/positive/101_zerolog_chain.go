package corpus

// EXPECT: 1
// zerolog: fields are chained on the event, the message ends it.
import "github.com/rs/zerolog/log"

func login(value string) {
	log.Info().Str("token", value).Msg("login")
}
