package corpus

// EXPECT: 1
// A zerolog.Logger value under another name.
import "github.com/rs/zerolog"

func login(zl zerolog.Logger, value string) {
	zl.Info().Str("password", value).Send()
}
