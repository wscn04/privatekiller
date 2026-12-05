package corpus

// EXPECT: 1
// Shape from an IAM service: the ID token's data is logged. `id` before the sensitive word does
// not make it an identifier.
import "log/slog"

func consent(logger *slog.Logger, idTokenData map[string]any) {
	logger.Debug("OAuthConsentAccept", "idTokenData", idTokenData)
}
